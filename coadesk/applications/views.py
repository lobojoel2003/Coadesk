from __future__ import annotations

from datetime import UTC, datetime, timedelta

import segno
from django.conf import settings
from django.contrib import messages
from django.core.paginator import Paginator
from django.db.models import Prefetch, Q
from django.http import Http404, HttpResponse, HttpResponseForbidden
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils import timezone
from django.utils.crypto import constant_time_compare
from django.utils.http import url_has_allowed_host_and_scheme
from django.utils.safestring import mark_safe
from django.views.decorators.http import require_GET, require_POST

from coadesk.archive.similar import similar_decisions
from coadesk.core.models import Commission
from coadesk.core.permissions import commission_required, is_staff_member, staff_required
from coadesk.guidelines.constants import Action, Elevation, Review
from coadesk.guidelines.matching import match_guidelines
from coadesk.guidelines.models import GuidelineFigure, MinorWorkRule, WorkType
from coadesk.guidelines.triage import triage
from coadesk.guidelines.work import ProposedWork
from coadesk.meetings.models import AgendaItem
from coadesk.properties.models import Property

from . import services
from .forms import (
    AddCitationForm,
    AdministrativeApprovalForm,
    ApplicationForm,
    CitationFindingForm,
    InspectionForm,
    PhotoForm,
    ReportForm,
    ScheduleForm,
    TrackOverrideForm,
    WorkItemFormSet,
)
from .models import Application, Decision, GuidelineCitation, Inspection
from .reports import generate_staff_report


def _base_url(request) -> str:
    return settings.COADESK_BASE_URL or request.build_absolute_uri("/").rstrip("/")


def _application_queryset():
    return Application.objects.select_related(
        "property", "property__district", "assigned_to"
    ).prefetch_related("items__work_type", "photos")


# ---------------------------------------------------------------------------
# Public intake
# ---------------------------------------------------------------------------
def apply(request):
    initial = {}
    selected = None
    slug = request.GET.get("property")
    if slug:
        selected = Property.objects.filter(slug=slug).first()
        if selected:
            initial["property"] = selected.pk

    if request.method == "POST":
        form = ApplicationForm(request.POST)
        formset = WorkItemFormSet(request.POST, prefix="items")
        photo_form = PhotoForm(request.POST, request.FILES)
        if form.is_valid() and formset.is_valid() and photo_form.is_valid():
            application = form.save(commit=False)
            if request.user.is_authenticated and request.user.is_staff:
                application.source = Application.Source.STAFF
            items = [f.save(commit=False) for f in formset.forms if f.cleaned_data]
            submission = services.submit_application(
                application,
                items,
                photo_form.cleaned_data["photos"],
                base_url=_base_url(request),
            )
            messages.success(
                request,
                f"Application {submission.application.number} received. Bookmark this page to follow it.",
            )
            return redirect(submission.application.get_tracking_url())
        selected = form.cleaned_data.get("property") if hasattr(form, "cleaned_data") else None
    else:
        form = ApplicationForm(initial=initial)
        formset = WorkItemFormSet(prefix="items")
        photo_form = PhotoForm()

    return render(
        request,
        "applications/apply.html",
        {
            "form": form,
            "formset": formset,
            "photo_form": photo_form,
            "selected_property": selected,
            "work_types": WorkType.objects.all(),
        },
    )


def _proposed_from_post(data) -> list[ProposedWork]:
    try:
        total = min(int(data.get("items-TOTAL_FORMS", 0)), 10)
    except ValueError:
        total = 0
    types = {str(wt.pk): wt for wt in WorkType.objects.all()}
    works = []
    for i in range(total):
        prefix = f"items-{i}-"
        work_type = types.get(data.get(prefix + "work_type", ""))
        if not work_type:
            continue
        action = data.get(prefix + "action", "")
        elevation = data.get(prefix + "elevation", "")
        works.append(
            ProposedWork(
                work_type=work_type,
                action=action if action in Action.values else Action.REPAIR,
                elevation=elevation if elevation in Elevation.values else Elevation.FRONT,
                existing_material=data.get(prefix + "existing_material", "")[:200],
                proposed_material=data.get(prefix + "proposed_material", "")[:200],
                in_kind=data.get(prefix + "in_kind") in {"on", "true", "1"},
                visible_from_street=data.get(prefix + "visible_from_street") in {"on", "true", "1"},
                description=data.get(prefix + "description", "")[:2000],
            )
        )
    return works


@require_POST
def preview(request):
    """Live guidance while an owner fills in the form. Nothing is saved."""
    works = _proposed_from_post(request.POST)
    summary = request.POST.get("project_summary", "")[:2000]
    prop = Property.objects.filter(pk=request.POST.get("property") or 0).first()
    result = triage(works, prop.status if prop else None) if works else None
    matches = match_guidelines(works, summary, limit=6) if (works or summary.strip()) else []
    precedents = (
        similar_decisions(works, property_id=prop.pk if prop else None, text=summary, limit=3)
        if works
        else []
    )
    return render(
        request,
        "applications/_preview.html",
        {"triage": result, "matches": matches, "precedents": precedents, "property": prop, "works": works},
    )


def track(request, token):
    application = get_object_or_404(
        _application_queryset().prefetch_related("agenda_items__meeting"), token=token
    )
    decision = Decision.objects.filter(application=application).first()
    upcoming_item = (
        application.agenda_items.filter(outcome=AgendaItem.Outcome.PENDING)
        .select_related("meeting")
        .order_by("meeting__starts_at")
        .first()
    )
    return render(
        request,
        "applications/track.html",
        {
            "application": application,
            "decision": decision,
            "upcoming_item": upcoming_item,
            "citations": application.citations.select_related("section"),
            "timeline": _timeline(application, decision),
        },
    )


def _timeline(application, decision):
    steps = [
        {"label": "Submitted", "done": True, "date": timezone.localdate(application.submitted_at)},
        {
            "label": "Staff review",
            "done": application.status != Application.Status.SUBMITTED,
            "date": None,
        },
    ]
    if application.review_track == Review.FULL:
        item = application.agenda_items.select_related("meeting").order_by("-meeting__starts_at").first()
        steps.append(
            {
                "label": "Commission hearing",
                "done": bool(decision) or application.status == Application.Status.SCHEDULED,
                "date": timezone.localdate(item.meeting.starts_at) if item else None,
            }
        )
    steps.append(
        {
            "label": "Decision" if not decision else decision.get_outcome_display(),
            "done": bool(decision),
            "date": decision.decided_on if decision else None,
        }
    )
    if decision and decision.is_approval:
        inspection = decision.inspections.order_by("due_on").first()
        steps.append(
            {
                "label": "Follow-up inspection",
                "done": bool(inspection and not inspection.is_open),
                "date": inspection.due_on if inspection else None,
            }
        )
    return steps


def _qr_svg(url: str) -> str:
    qr = segno.make(url, error="m")
    return qr.svg_inline(scale=3, dark="#1d2a2c", light=None, border=0)


def _render_certificate(request, application):
    decision = getattr(application, "decision", None)
    if decision is None:
        raise Http404("No decision has been recorded for this application.")
    verify_url = f"{_base_url(request)}{decision.get_verify_url()}" if decision.certificate_number else ""
    return render(
        request,
        "applications/certificate.html",
        {
            "application": application,
            "decision": decision,
            "citations": application.citations.select_related("section").exclude(
                finding=GuidelineCitation.Finding.NOT_APPLICABLE
            ),
            "inspection": decision.inspections.order_by("due_on").first(),
            "verify_url": verify_url,
            "qr_svg": mark_safe(_qr_svg(verify_url)) if verify_url else "",
        },
    )


def track_certificate(request, token):
    application = get_object_or_404(_application_queryset(), token=token)
    return _render_certificate(request, application)


def verify(request, certificate_number=None):
    number = (certificate_number or request.GET.get("n", "")).strip().upper()
    decision = None
    if number:
        decision = (
            Decision.objects.select_related("application__property")
            .prefetch_related("application__items__work_type")
            .filter(certificate_number=number)
            .first()
        )
    return render(request, "applications/verify.html", {"number": number, "decision": decision})


# ---------------------------------------------------------------------------
# Staff workspace
# ---------------------------------------------------------------------------
@commission_required
def application_list(request):
    applications = _application_queryset()
    status = request.GET.get("status", "open")
    track_filter = request.GET.get("track", "")
    q = request.GET.get("q", "").strip()
    if status == "open":
        applications = applications.filter(status__in=Application.OPEN_STATUSES)
    elif status in Application.Status.values:
        applications = applications.filter(status=status)
    if track_filter in Review.values:
        applications = applications.filter(review_track=track_filter)
    if q:
        applications = applications.filter(
            Q(number__icontains=q)
            | Q(property__address__icontains=q)
            | Q(applicant_name__icontains=q)
            | Q(project_summary__icontains=q)
        )
    page = Paginator(applications, 25).get_page(request.GET.get("page"))
    return render(
        request,
        "applications/list.html",
        {
            "page": page,
            "status": status,
            "track": track_filter,
            "q": q,
            "statuses": Application.Status.choices,
            "tracks": Review.choices,
        },
    )


@commission_required
def application_detail(request, number):
    application = get_object_or_404(_application_queryset(), number=number)
    citations = application.citations.select_related("section", "section__chapter").prefetch_related(
        Prefetch("section__figures", queryset=GuidelineFigure.objects.order_by("order", "pk"))
    )
    report = getattr(application, "report", None)
    decision = Decision.objects.filter(application=application).first()
    agenda_items = application.agenda_items.select_related("meeting").order_by("-meeting__starts_at")
    precedents = similar_decisions(
        application.proposed_work,
        property_id=application.property_id,
        text=application.project_summary,
        exclude_application_id=application.pk,
    )
    rules = {r.code: r for r in MinorWorkRule.objects.all()}
    return render(
        request,
        "applications/detail.html",
        {
            "application": application,
            "citations": citations,
            "report": report,
            "decision": decision,
            "agenda_items": agenda_items,
            "precedents": precedents,
            "rules": rules,
            "override_form": TrackOverrideForm(initial={"review_track": application.review_track}),
            "citation_form": AddCitationForm(),
            "approval_form": AdministrativeApprovalForm(
                initial={"conditions": report.suggested_conditions if report else ""}
            ),
            "schedule_form": ScheduleForm(),
            "finding_choices": GuidelineCitation.Finding.choices,
            "inspections": decision.inspections.all() if decision else [],
        },
    )


def _staff_action(view):
    """POST-only staff action that reports workflow errors as messages."""

    @staff_required
    @require_POST
    def wrapped(request, number, *args, **kwargs):
        application = get_object_or_404(Application, number=number)
        try:
            response = view(request, application, *args, **kwargs)
        except services.WorkflowError as exc:
            messages.error(request, str(exc))
            response = None
        return response or redirect(application.get_absolute_url())

    wrapped.__name__ = view.__name__
    return wrapped


@_staff_action
def start_review(request, application):
    services.start_review(application, request.user)
    messages.success(request, f"You are reviewing {application.number}.")


@_staff_action
def override_track(request, application):
    form = TrackOverrideForm(request.POST)
    if not form.is_valid():
        messages.error(request, "Choose a track and give a reason.")
        return None
    application.review_track = form.cleaned_data["review_track"]
    application.track_overridden = True
    application.track_override_reason = form.cleaned_data["reason"]
    application.save(
        update_fields=["review_track", "track_overridden", "track_override_reason", "updated_at"]
    )
    generate_staff_report(application, keep_edits=True)
    messages.success(request, f"Review track set to {application.get_review_track_display().lower()}.")


@_staff_action
def clear_override(request, application):
    application.track_overridden = False
    application.track_override_reason = ""
    application.save(update_fields=["track_overridden", "track_override_reason", "updated_at"])
    services.run_triage(application)
    messages.success(request, "Review track restored to the automatic result.")


@_staff_action
def refresh_analysis(request, application):
    services.run_triage(application)
    services.refresh_citations(application, use_llm=True)
    report = generate_staff_report(application, keep_edits=True)
    if report.is_edited:
        messages.info(
            request, "Guidelines refreshed. Your edited report was kept; regenerate it to start over."
        )
    else:
        messages.success(request, "Triage, guidelines and staff report refreshed.")


@_staff_action
def regenerate_report(request, application):
    generate_staff_report(application)
    messages.success(request, "Staff report redrafted from the current citations.")


@staff_required
def edit_report(request, number):
    application = get_object_or_404(Application, number=number)
    report = getattr(application, "report", None) or generate_staff_report(application)
    form = ReportForm(request.POST or None, instance=report)
    if request.method == "POST" and form.is_valid():
        report = form.save(commit=False)
        report.is_edited = True
        report.updated_by = request.user
        report.save()
        messages.success(request, "Staff report saved.")
        return redirect(application.get_absolute_url() + "#report")
    return render(request, "applications/report_edit.html", {"application": application, "form": form})


@commission_required
def report_print(request, number):
    application = get_object_or_404(_application_queryset(), number=number)
    report = getattr(application, "report", None) or generate_staff_report(application)
    return render(
        request,
        "applications/report_print.html",
        {"application": application, "report": report},
    )


@_staff_action
def add_citation(request, application):
    form = AddCitationForm(request.POST)
    if form.is_valid():
        section = form.cleaned_data["section"]
        citation, created = GuidelineCitation.objects.get_or_create(
            application=application,
            section=section,
            defaults={
                "source": GuidelineCitation.Source.STAFF,
                "note": form.cleaned_data["note"],
                "score": 0,
            },
        )
        if not created:
            citation.source = GuidelineCitation.Source.STAFF
            citation.save(update_fields=["source"])
        messages.success(request, f"Cited {section.citation}.")
    return redirect(application.get_absolute_url() + "#guidelines")


@_staff_action
def update_citation(request, application, pk):
    citation = get_object_or_404(GuidelineCitation, pk=pk, application=application)
    form = CitationFindingForm(request.POST, instance=citation)
    if form.is_valid():
        citation = form.save(commit=False)
        citation.source = GuidelineCitation.Source.STAFF
        citation.save()
        messages.success(request, f"Finding for {citation.section.number} saved.")
    return redirect(application.get_absolute_url() + "#guidelines")


@_staff_action
def remove_citation(request, application, pk):
    citation = get_object_or_404(GuidelineCitation, pk=pk, application=application)
    citation.delete()
    messages.success(request, f"Removed {citation.section.number} from the citations.")
    return redirect(application.get_absolute_url() + "#guidelines")


@_staff_action
def approve(request, application):
    form = AdministrativeApprovalForm(request.POST)
    if not form.is_valid():
        messages.error(request, "Check the approval form.")
        return None
    decision = services.approve_administratively(
        application,
        request.user,
        conditions=form.cleaned_data["conditions"],
        findings=form.cleaned_data["findings"],
        base_url=_base_url(request),
    )
    if decision.certificate_number:
        messages.success(request, f"Approved. Certificate {decision.certificate_number} issued.")
    else:
        messages.success(request, "Recorded: no certificate required.")


@_staff_action
def schedule(request, application):
    form = ScheduleForm(request.POST)
    if not form.is_valid():
        messages.error(request, "Choose an upcoming meeting. Create one under Meetings first.")
        return None
    item = services.schedule_for_meeting(application, form.cleaned_data["meeting"])
    messages.success(request, f"Placed on the agenda for the {item.meeting}.")


@_staff_action
def withdraw(request, application):
    services.withdraw(application)
    messages.success(request, f"Application {application.number} withdrawn.")


@commission_required
def staff_certificate(request, number):
    application = get_object_or_404(_application_queryset(), number=number)
    return _render_certificate(request, application)


# ---------------------------------------------------------------------------
# Inspections
# ---------------------------------------------------------------------------
@commission_required
def inspection_list(request):
    show = request.GET.get("show", "open")
    inspections = Inspection.objects.select_related("decision__application__property")
    if show == "open":
        inspections = inspections.filter(status=Inspection.Status.SCHEDULED)
    elif show in Inspection.Status.values:
        inspections = inspections.filter(status=show)
    return render(
        request,
        "applications/inspections.html",
        {
            "inspections": inspections.order_by("due_on")[:200],
            "show": show,
            "statuses": Inspection.Status.choices,
            "today": timezone.localdate(),
            "calendar_url": (
                f"{_base_url(request)}{reverse('applications:inspections_ics')}?token={settings.COADESK_CALENDAR_TOKEN}"
                if settings.COADESK_CALENDAR_TOKEN and is_staff_member(request.user)
                else ""
            ),
        },
    )


@staff_required
@require_POST
def inspection_update(request, pk):
    inspection = get_object_or_404(Inspection.objects.select_related("decision__application"), pk=pk)
    form = InspectionForm(request.POST, instance=inspection)
    if form.is_valid():
        form.save()
        messages.success(request, f"Inspection for {inspection.decision.application.number} updated.")
    else:
        messages.error(request, "Check the inspection details.")
    target = request.POST.get("next", "")
    if not url_has_allowed_host_and_scheme(target, allowed_hosts={request.get_host()}):
        target = reverse("applications:inspections")
    return redirect(target)


def _ics_escape(text: str) -> str:
    return text.replace("\\", "\\\\").replace(";", "\\;").replace(",", "\\,").replace("\n", "\\n")


@require_GET
def inspections_ics(request):
    token = settings.COADESK_CALENDAR_TOKEN
    if not token or not constant_time_compare(request.GET.get("token", ""), token):
        return HttpResponseForbidden("Calendar feed token missing or wrong.")
    commission = Commission.load()
    stamp = datetime.now(tz=UTC).strftime("%Y%m%dT%H%M%SZ")
    lines = [
        "BEGIN:VCALENDAR",
        "VERSION:2.0",
        "PRODID:-//Coadesk//Inspections//EN",
        f"X-WR-CALNAME:{_ics_escape(commission.name)} inspections",
    ]
    inspections = Inspection.objects.filter(status=Inspection.Status.SCHEDULED).select_related(
        "decision__application__property"
    )
    for inspection in inspections:
        application = inspection.decision.application
        start = inspection.due_on
        lines += [
            "BEGIN:VEVENT",
            f"UID:inspection-{inspection.pk}@coadesk",
            f"DTSTAMP:{stamp}",
            f"DTSTART;VALUE=DATE:{start:%Y%m%d}",
            f"DTEND;VALUE=DATE:{start + timedelta(days=1):%Y%m%d}",
            f"SUMMARY:{_ics_escape(f'Inspect {application.property.address} ({inspection.decision.certificate_number})')}",
            f"DESCRIPTION:{_ics_escape(application.work_label)}",
            "END:VEVENT",
        ]
    lines.append("END:VCALENDAR")
    response = HttpResponse("\r\n".join(lines) + "\r\n", content_type="text/calendar; charset=utf-8")
    response["Content-Disposition"] = 'inline; filename="inspections.ics"'
    return response
