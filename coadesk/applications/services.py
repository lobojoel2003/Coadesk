"""The review workflow, kept out of views so it is easy to test and reuse."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, timedelta

from django.db import transaction
from django.utils import timezone

from coadesk.archive.models import ArchiveRecord
from coadesk.core import notifications
from coadesk.core.models import Commission, Sequence
from coadesk.guidelines.constants import Review
from coadesk.guidelines.matching import match_guidelines
from coadesk.guidelines.triage import triage

from .models import (
    Application,
    ApplicationPhoto,
    Decision,
    GuidelineCitation,
    Inspection,
    WorkItem,
)
from .reports import generate_staff_report


class WorkflowError(Exception):
    """An action that does not fit the application's current state."""


# ---------------------------------------------------------------------------
# Analysis
# ---------------------------------------------------------------------------
def run_triage(application: Application, *, save: bool = True):
    result = triage(application.proposed_work, application.property.status)
    if not application.track_overridden:
        application.review_track = result.track
    application.track_reasons = result.as_list()
    if save:
        application.save(update_fields=["review_track", "track_reasons", "updated_at"])
    return result


def refresh_citations(application: Application, *, use_llm: bool = True) -> list[GuidelineCitation]:
    """Re-match guidelines. Staff-added citations and staff findings survive."""
    matches = match_guidelines(application.proposed_work, application.project_summary, use_llm=use_llm)
    existing = {c.section_id: c for c in application.citations.all()}
    keep_ids = set()
    for match in matches:
        citation = existing.get(match.section.pk)
        if citation is None:
            citation = GuidelineCitation(application=application, section=match.section)
        citation.score = round(match.score, 3)
        citation.reasons = match.reasons
        if citation.source != GuidelineCitation.Source.STAFF:
            citation.source = match.primary_source
        citation.save()
        keep_ids.add(match.section.pk)
    for section_id, citation in existing.items():
        if section_id not in keep_ids and citation.source != GuidelineCitation.Source.STAFF:
            citation.delete()
    return list(application.citations.select_related("section"))


def analyse(application: Application, *, use_llm: bool = True) -> None:
    run_triage(application)
    refresh_citations(application, use_llm=use_llm)
    generate_staff_report(application)


# ---------------------------------------------------------------------------
# Intake
# ---------------------------------------------------------------------------
@dataclass
class Submission:
    application: Application
    tracking_url: str


@transaction.atomic
def submit_application(
    application: Application,
    items: list[WorkItem],
    photos: list,
    *,
    captions: list[str] | None = None,
    base_url: str | None = None,
    notify: bool = True,
) -> Submission:
    """Save a new application with its work items and photos, then analyse it."""
    if not items:
        raise WorkflowError("An application needs at least one work item.")
    application.save()
    for order, item in enumerate(items):
        item.application = application
        item.order = order
        item.save()
    captions = captions or []
    for index, upload in enumerate(photos):
        caption = captions[index] if index < len(captions) else ""
        ApplicationPhoto.objects.create(application=application, image=upload, caption=caption)
    analyse(application)

    tracking_url = notifications.absolute_url(application.get_tracking_url(), base_url)
    if notify:
        staff_url = notifications.absolute_url(application.get_absolute_url(), base_url)
        commission = Commission.load()

        def _send():
            notifications.send(
                "application_received",
                [application.applicant_email],
                {"application": application, "tracking_url": tracking_url},
            )
            notifications.send(
                "staff_new_application",
                [commission.email],
                {"application": application, "staff_url": staff_url},
            )

        transaction.on_commit(_send)
    return Submission(application, tracking_url)


# ---------------------------------------------------------------------------
# Decisions
# ---------------------------------------------------------------------------
def _certificate_number(decided_on: date) -> str:
    return f"COA-{decided_on.year}-{Sequence.next_value(f'certificate-{decided_on.year}'):03d}"


def _inspection_due(application: Application, decided_on: date, commission: Commission) -> date:
    if application.expected_completion and application.expected_completion > decided_on:
        return application.expected_completion + timedelta(days=14)
    return decided_on + timedelta(days=commission.inspection_days)


ARCHIVE_OUTCOME = {
    Decision.Outcome.APPROVED: ArchiveRecord.Outcome.APPROVED,
    Decision.Outcome.APPROVED_WITH_CONDITIONS: ArchiveRecord.Outcome.APPROVED_WITH_CONDITIONS,
    Decision.Outcome.DENIED: ArchiveRecord.Outcome.DENIED,
    Decision.Outcome.NOT_REQUIRED: ArchiveRecord.Outcome.NOT_REQUIRED,
}


def sync_archive_record(decision: Decision) -> ArchiveRecord:
    application = decision.application
    summary_parts = [application.project_summary.strip()]
    summary_parts += [
        f"{item.label.capitalize()}: {item.description.strip()}" for item in application.items.all()
    ]
    record, _ = ArchiveRecord.objects.update_or_create(
        application=application,
        defaults={
            "decided_on": decision.decided_on,
            "address": application.property.address,
            "property": application.property,
            "summary": " ".join(p for p in summary_parts if p),
            "outcome": ARCHIVE_OUTCOME[decision.outcome],
            "conditions": decision.conditions,
            "certificate_number": decision.certificate_number or "",
            "review_kind": decision.kind,
            "source": ArchiveRecord.Source.COADESK,
            "source_reference": application.number,
        },
    )
    record.work_types.set({item.work_type_id for item in application.items.all()})
    return record


@transaction.atomic
def record_decision(
    application: Application,
    *,
    outcome: str,
    kind: str,
    decided_on: date | None = None,
    user=None,
    meeting=None,
    motion: str = "",
    moved_by: str = "",
    seconded_by: str = "",
    votes_for: int = 0,
    votes_against: int = 0,
    abstentions: int = 0,
    findings: str = "",
    conditions: str = "",
    base_url: str | None = None,
    notify: bool = True,
) -> Decision:
    if not application.is_open:
        raise WorkflowError(f"Application {application.number} is already closed.")
    if Decision.objects.filter(application=application).exists():
        raise WorkflowError(f"Application {application.number} already has a decision.")
    if outcome == Decision.Outcome.APPROVED_WITH_CONDITIONS and not conditions.strip():
        raise WorkflowError("Approval with conditions needs at least one condition.")
    if outcome == Decision.Outcome.APPROVED:
        conditions = ""

    commission = Commission.load()
    decided_on = decided_on or timezone.localdate()
    decision = Decision(
        application=application,
        kind=kind,
        outcome=outcome,
        decided_on=decided_on,
        decided_by=user if user and user.is_authenticated else None,
        meeting=meeting,
        motion=motion,
        moved_by=moved_by,
        seconded_by=seconded_by,
        votes_for=votes_for,
        votes_against=votes_against,
        abstentions=abstentions,
        findings=findings,
        conditions=conditions.strip(),
    )
    if decision.is_approval:
        decision.certificate_number = _certificate_number(decided_on)
        decision.expires_on = decided_on + timedelta(days=commission.certificate_valid_days)
    decision.save()

    application.status = {
        Decision.Outcome.APPROVED: Application.Status.APPROVED,
        Decision.Outcome.APPROVED_WITH_CONDITIONS: Application.Status.APPROVED,
        Decision.Outcome.DENIED: Application.Status.DENIED,
        Decision.Outcome.NOT_REQUIRED: Application.Status.NOT_REQUIRED,
    }[Decision.Outcome(outcome)]
    application.save(update_fields=["status", "updated_at"])

    if decision.is_approval:
        Inspection.objects.create(
            decision=decision, due_on=_inspection_due(application, decided_on, commission)
        )
    sync_archive_record(decision)

    if notify:
        url = notifications.absolute_url(application.get_tracking_url(), base_url)
        transaction.on_commit(
            lambda: notifications.send(
                "decision",
                [application.applicant_email],
                {"application": application, "decision": decision, "tracking_url": url},
            )
        )
    return decision


def approve_administratively(
    application: Application,
    user,
    *,
    conditions: str = "",
    findings: str = "",
    base_url: str | None = None,
    notify: bool = True,
) -> Decision:
    if application.review_track == Review.FULL:
        raise WorkflowError("This application needs a commission vote, not administrative approval.")
    if application.review_track == Review.NONE:
        outcome = Decision.Outcome.NOT_REQUIRED
    elif conditions.strip():
        outcome = Decision.Outcome.APPROVED_WITH_CONDITIONS
    else:
        outcome = Decision.Outcome.APPROVED
    return record_decision(
        application,
        outcome=outcome,
        kind=Decision.Kind.ADMINISTRATIVE,
        user=user,
        findings=findings,
        conditions=conditions,
        base_url=base_url,
        notify=notify,
    )


def schedule_for_meeting(application: Application, meeting):
    from coadesk.meetings.models import AgendaItem

    if not application.is_open:
        raise WorkflowError(f"Application {application.number} is already closed.")
    if not meeting.is_upcoming:
        raise WorkflowError("Choose a meeting that has not happened yet.")
    item, created = AgendaItem.objects.get_or_create(
        meeting=meeting,
        application=application,
        defaults={"order": meeting.items.count() + 1},
    )
    if not created and item.outcome == AgendaItem.Outcome.CONTINUED:
        item.outcome = AgendaItem.Outcome.PENDING
        item.save(update_fields=["outcome"])
    application.status = Application.Status.SCHEDULED
    application.save(update_fields=["status", "updated_at"])
    return item


def withdraw(application: Application) -> None:
    if not application.is_open:
        raise WorkflowError(f"Application {application.number} is already closed.")
    application.status = Application.Status.WITHDRAWN
    application.save(update_fields=["status", "updated_at"])
    application.agenda_items.filter(outcome="pending").update(outcome="withdrawn")


def start_review(application: Application, user) -> None:
    if application.status == Application.Status.SUBMITTED:
        application.status = Application.Status.IN_REVIEW
        if user and user.is_authenticated and not application.assigned_to_id:
            application.assigned_to = user
        application.save(update_fields=["status", "assigned_to", "updated_at"])


# ---------------------------------------------------------------------------
# Inspections
# ---------------------------------------------------------------------------
def inspections_needing_reminder(today: date | None = None):
    today = today or timezone.localdate()
    commission = Commission.load()
    horizon = today + timedelta(days=commission.reminder_lead_days)
    return (
        Inspection.objects.filter(
            status=Inspection.Status.SCHEDULED, due_on__lte=horizon, reminder_sent_at__isnull=True
        )
        .select_related("decision__application__property")
        .order_by("due_on")
    )


def send_inspection_reminders(today: date | None = None, base_url: str | None = None) -> int:
    commission = Commission.load()
    sent = 0
    for inspection in inspections_needing_reminder(today):
        application = inspection.decision.application
        context = {
            "inspection": inspection,
            "application": application,
            "decision": inspection.decision,
            "staff_url": notifications.absolute_url(application.get_absolute_url(), base_url),
            "tracking_url": notifications.absolute_url(application.get_tracking_url(), base_url),
        }
        notifications.send("inspection_reminder_staff", [commission.email], context)
        notifications.send("inspection_reminder_applicant", [application.applicant_email], context)
        inspection.reminder_sent_at = timezone.now()
        inspection.save(update_fields=["reminder_sent_at"])
        sent += 1
    return sent
