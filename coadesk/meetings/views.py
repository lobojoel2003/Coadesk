from __future__ import annotations

from django.conf import settings
from django.contrib import messages
from django.http import Http404
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views.decorators.http import require_POST

from coadesk.applications.services import WorkflowError
from coadesk.core.permissions import commission_required, staff_required

from .forms import AgendaOutcomeForm, MeetingForm, MinutesForm
from .models import AgendaItem, Meeting
from .services import generate_minutes, record_item_outcome


def _items(meeting):
    return meeting.items.select_related(
        "application__property", "application__report", "application__decision"
    ).prefetch_related("application__items__work_type")


@commission_required
def meeting_list(request):
    now = timezone.now()
    return render(
        request,
        "meetings/list.html",
        {
            "upcoming": Meeting.objects.filter(starts_at__gte=now).order_by("starts_at"),
            "past": Meeting.objects.filter(starts_at__lt=now).order_by("-starts_at")[:24],
        },
    )


@staff_required
def meeting_create(request):
    initial = {"location": "", "status": Meeting.Status.SCHEDULED}
    last = Meeting.objects.order_by("-starts_at").first()
    if last:
        initial["location"] = last.location
        initial["members_present"] = last.members_present
    form = MeetingForm(request.POST or None, initial=initial)
    if request.method == "POST" and form.is_valid():
        meeting = form.save()
        messages.success(request, f"{meeting} created.")
        return redirect(meeting.get_absolute_url())
    return render(request, "meetings/form.html", {"form": form, "meeting": None})


@staff_required
def meeting_edit(request, pk):
    meeting = get_object_or_404(Meeting, pk=pk)
    form = MeetingForm(request.POST or None, instance=meeting)
    if request.method == "POST" and form.is_valid():
        form.save()
        messages.success(request, "Meeting details saved.")
        return redirect(meeting.get_absolute_url())
    return render(request, "meetings/form.html", {"form": form, "meeting": meeting})


@commission_required
def meeting_detail(request, pk):
    meeting = get_object_or_404(Meeting, pk=pk)
    items = list(_items(meeting))
    for item in items:
        report = getattr(item.application, "report", None)
        initial = {"votes_for": len(meeting.present_list) or 0, "outcome": ""}
        if report and report.suggested_conditions:
            initial["conditions"] = report.suggested_conditions
        item.outcome_form = AgendaOutcomeForm(prefix=f"item{item.pk}", instance=item, initial=initial)
    return render(
        request,
        "meetings/detail.html",
        {"meeting": meeting, "items": items, "minutes_form": MinutesForm(instance=meeting)},
    )


@staff_required
@require_POST
def record_outcome(request, pk, item_pk):
    meeting = get_object_or_404(Meeting, pk=pk)
    item = get_object_or_404(AgendaItem, pk=item_pk, meeting=meeting)
    form = AgendaOutcomeForm(request.POST, prefix=f"item{item.pk}", instance=item)
    if not form.is_valid():
        for field, errors in form.errors.items():
            messages.error(request, f"{field.replace('_', ' ').capitalize()}: {' '.join(errors)}")
        return redirect(meeting.get_absolute_url() + f"#item-{item.pk}")
    data = form.cleaned_data
    # Validation copies the posted values onto the instance; read a fresh copy
    # so the service sees the item's stored state.
    item = AgendaItem.objects.select_related("application", "meeting").get(pk=item.pk)
    try:
        record_item_outcome(
            item,
            outcome=data["outcome"],
            motion=data["motion"],
            moved_by=data["moved_by"],
            seconded_by=data["seconded_by"],
            votes_for=data["votes_for"] or 0,
            votes_against=data["votes_against"] or 0,
            abstentions=data["abstentions"] or 0,
            conditions=data["conditions"],
            discussion=data["discussion"],
            user=request.user,
            base_url=settings.COADESK_BASE_URL or request.build_absolute_uri("/").rstrip("/"),
        )
    except WorkflowError as exc:
        messages.error(request, str(exc))
    else:
        messages.success(
            request, f"Recorded: {item.application.number} {item.get_outcome_display().lower()}."
        )
    return redirect(meeting.get_absolute_url() + f"#item-{item.pk}")


@staff_required
@require_POST
def draft_minutes(request, pk):
    meeting = get_object_or_404(Meeting, pk=pk)
    meeting.minutes = generate_minutes(meeting)
    meeting.minutes_generated_at = timezone.now()
    meeting.save(update_fields=["minutes", "minutes_generated_at"])
    messages.success(request, "Minutes drafted from the agenda and votes. Review and edit before approval.")
    return redirect(meeting.get_absolute_url() + "#minutes")


@staff_required
@require_POST
def save_minutes(request, pk):
    meeting = get_object_or_404(Meeting, pk=pk)
    form = MinutesForm(request.POST, instance=meeting)
    if form.is_valid():
        form.save()
        messages.success(request, "Minutes saved.")
    return redirect(meeting.get_absolute_url() + "#minutes")


@staff_required
@require_POST
def remove_item(request, pk, item_pk):
    meeting = get_object_or_404(Meeting, pk=pk)
    item = get_object_or_404(AgendaItem, pk=item_pk, meeting=meeting)
    if item.is_decided:
        messages.error(request, "This item already has an outcome.")
    else:
        application = item.application
        item.delete()
        if application.status == application.Status.SCHEDULED:
            application.status = application.Status.IN_REVIEW
            application.save(update_fields=["status", "updated_at"])
        messages.success(request, f"Removed {application.number} from the agenda.")
    return redirect(meeting.get_absolute_url())


# ---------------------------------------------------------------------------
# Public pages: agendas for upcoming meetings, approved minutes for past ones
# ---------------------------------------------------------------------------
def public_list(request):
    now = timezone.now()
    return render(
        request,
        "meetings/public_list.html",
        {
            "upcoming": Meeting.objects.filter(starts_at__gte=now, status=Meeting.Status.SCHEDULED).order_by(
                "starts_at"
            ),
            "past": Meeting.objects.filter(starts_at__lt=now)
            .exclude(status=Meeting.Status.CANCELLED)
            .order_by("-starts_at")[:24],
        },
    )


def public_detail(request, pk):
    meeting = get_object_or_404(Meeting, pk=pk)
    if meeting.status == Meeting.Status.CANCELLED:
        raise Http404
    return render(
        request,
        "meetings/public_detail.html",
        {"meeting": meeting, "items": _items(meeting)},
    )
