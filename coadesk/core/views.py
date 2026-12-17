from __future__ import annotations

from datetime import timedelta
from statistics import median

from django.db import connection
from django.db.models import Count, Exists, OuterRef
from django.http import JsonResponse
from django.shortcuts import render
from django.utils import timezone
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_GET

from coadesk.applications.models import Application, Decision, Inspection
from coadesk.archive.models import ArchiveRecord
from coadesk.guidelines.constants import Review
from coadesk.guidelines.models import GuidelineSection
from coadesk.meetings.models import AgendaItem, Meeting
from coadesk.properties.models import District, Property

from .build_info import get_build_info
from .permissions import commission_required


def home(request):
    upcoming = (
        Meeting.objects.filter(status=Meeting.Status.SCHEDULED, starts_at__gte=timezone.now())
        .order_by("starts_at")
        .first()
    )
    context = {
        "recent_decisions": ArchiveRecord.objects.select_related("property")[:5],
        "upcoming_meeting": upcoming,
        "district": District.objects.first(),
        "stats": {
            "properties": Property.objects.count(),
            "sections": GuidelineSection.objects.count(),
            "decisions": ArchiveRecord.objects.count(),
        },
    }
    return render(request, "core/home.html", context)


def _median_days(decisions) -> int | None:
    values = [max((d.decided_on - timezone.localdate(d.application.submitted_at)).days, 0) for d in decisions]
    return round(median(values)) if values else None


@commission_required
def dashboard(request):
    today = timezone.localdate()
    year_start = today.replace(month=1, day=1)
    open_apps = Application.objects.filter(status__in=Application.OPEN_STATUSES).select_related("property")
    pending_agenda = AgendaItem.objects.filter(application=OuterRef("pk"), outcome=AgendaItem.Outcome.PENDING)

    needs_triage = open_apps.filter(status=Application.Status.SUBMITTED)
    admin_ready = open_apps.filter(
        status__in=[Application.Status.SUBMITTED, Application.Status.IN_REVIEW],
        review_track__in=[Review.ADMINISTRATIVE, Review.NONE],
    )
    needs_scheduling = (
        open_apps.filter(review_track=Review.FULL)
        .exclude(status=Application.Status.SCHEDULED)
        .annotate(on_agenda=Exists(pending_agenda))
        .filter(on_agenda=False)
    )
    upcoming_meetings = (
        Meeting.objects.filter(status=Meeting.Status.SCHEDULED, starts_at__gte=timezone.now())
        .annotate(n_items=Count("items"))
        .order_by("starts_at")[:3]
    )
    inspections = Inspection.objects.filter(status=Inspection.Status.SCHEDULED).select_related(
        "decision__application__property"
    )
    due_soon = inspections.filter(due_on__lte=today + timedelta(days=30)).order_by("due_on")[:8]

    year_decisions = Decision.objects.filter(decided_on__gte=year_start)
    recent = Decision.objects.filter(decided_on__gte=today - timedelta(days=365)).select_related(
        "application"
    )
    context = {
        "needs_triage": needs_triage[:8],
        "admin_ready": admin_ready[:8],
        "needs_scheduling": needs_scheduling[:8],
        "upcoming_meetings": upcoming_meetings,
        "due_soon": due_soon,
        "counts": {
            "open": open_apps.count(),
            "needs_triage": needs_triage.count(),
            "admin_ready": admin_ready.count(),
            "scheduled": open_apps.filter(status=Application.Status.SCHEDULED).count(),
            "approved_ytd": year_decisions.filter(outcome__in=Decision.APPROVALS).count(),
            "denied_ytd": year_decisions.filter(outcome=Decision.Outcome.DENIED).count(),
            "overdue": inspections.filter(due_on__lt=today).count(),
            "due_30": inspections.filter(due_on__lte=today + timedelta(days=30)).count(),
        },
        "median_admin": _median_days(recent.filter(kind=Decision.Kind.ADMINISTRATIVE)),
        "median_commission": _median_days(recent.filter(kind=Decision.Kind.COMMISSION)),
        "recent_activity": Application.objects.select_related("property").order_by("-updated_at")[:6],
        "year": today.year,
        "track_mix": dict(
            open_apps.values_list("review_track").annotate(n=Count("pk")).values_list("review_track", "n")
        ),
    }
    return render(request, "core/dashboard.html", context)


@never_cache
@require_GET
def healthz(request):
    info = get_build_info().as_dict()
    try:
        with connection.cursor() as cursor:
            cursor.execute("SELECT 1")
        database = "ok"
        status = 200
    except Exception:  # pragma: no cover - only when the database is down
        database = "unavailable"
        status = 503
    return JsonResponse(
        {"status": "ok" if status == 200 else "degraded", "database": database, **info},
        status=status,
    )
