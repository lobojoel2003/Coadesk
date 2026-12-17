from __future__ import annotations

from django.db import transaction
from django.utils import timezone
from django.utils.dateformat import format as date_format

from coadesk.applications.models import Application, Decision
from coadesk.applications.services import WorkflowError, record_decision, withdraw
from coadesk.core.models import Commission

from .models import AgendaItem, Meeting

OUTCOME_TO_DECISION = {
    AgendaItem.Outcome.APPROVED: Decision.Outcome.APPROVED,
    AgendaItem.Outcome.APPROVED_WITH_CONDITIONS: Decision.Outcome.APPROVED_WITH_CONDITIONS,
    AgendaItem.Outcome.DENIED: Decision.Outcome.DENIED,
}


@transaction.atomic
def record_item_outcome(
    item: AgendaItem,
    *,
    outcome: str,
    motion: str = "",
    moved_by: str = "",
    seconded_by: str = "",
    votes_for: int = 0,
    votes_against: int = 0,
    abstentions: int = 0,
    conditions: str = "",
    discussion: str = "",
    findings: str = "",
    user=None,
    base_url: str | None = None,
    notify: bool = True,
) -> AgendaItem:
    if item.is_decided and item.outcome != AgendaItem.Outcome.CONTINUED:
        raise WorkflowError("This agenda item already has an outcome.")
    if outcome == AgendaItem.Outcome.PENDING:
        raise WorkflowError("Choose an outcome.")

    item.outcome = outcome
    item.motion = motion
    item.moved_by = moved_by
    item.seconded_by = seconded_by
    item.votes_for = votes_for
    item.votes_against = votes_against
    item.abstentions = abstentions
    item.conditions = conditions
    item.discussion = discussion
    item.save()

    application = item.application
    meeting = item.meeting
    if outcome in OUTCOME_TO_DECISION:
        record_decision(
            application,
            outcome=OUTCOME_TO_DECISION[AgendaItem.Outcome(outcome)],
            kind=Decision.Kind.COMMISSION,
            decided_on=timezone.localdate(meeting.starts_at),
            user=user,
            meeting=meeting,
            motion=motion,
            moved_by=moved_by,
            seconded_by=seconded_by,
            votes_for=votes_for,
            votes_against=votes_against,
            abstentions=abstentions,
            conditions=conditions,
            findings=findings or discussion,
            base_url=base_url,
            notify=notify,
        )
    elif outcome == AgendaItem.Outcome.CONTINUED:
        application.status = Application.Status.IN_REVIEW
        application.save(update_fields=["status", "updated_at"])
    elif outcome == AgendaItem.Outcome.WITHDRAWN and application.is_open:
        withdraw(application)

    if meeting.status == Meeting.Status.SCHEDULED and meeting.starts_at <= timezone.now():
        meeting.status = Meeting.Status.HELD
        meeting.save(update_fields=["status"])
    return item


def _names(names: list[str]) -> str:
    if not names:
        return "none recorded"
    if len(names) == 1:
        return names[0]
    return ", ".join(names[:-1]) + " and " + names[-1]


def generate_minutes(meeting: Meeting) -> str:
    commission = Commission.load()
    local = timezone.localtime(meeting.starts_at)
    lines = [
        "## Call to order",
        f"The {commission.name} met on {date_format(local, 'l, F j, Y')} at "
        f"{date_format(local, 'g:i A')}" + (f" at {meeting.location}." if meeting.location else "."),
        f"Members present: {_names(meeting.present_list)}.",
    ]
    if meeting.absent_list:
        lines.append(f"Members absent: {_names(meeting.absent_list)}.")
    lines += ["", "## Applications"]

    items = meeting.items.select_related("application__property", "application__report")
    if not items:
        lines.append("No applications were on the agenda.")
    for index, item in enumerate(items, start=1):
        application = item.application
        lines.append(f"### {index}. Application {application.number}, {application.property.address}")
        lines.append(f"{application.applicant_name} proposes: {application.project_summary.strip()}")
        report = getattr(application, "report", None)
        if report:
            lines.append(f"Staff recommendation: {report.get_recommendation_display()}.")
        if item.discussion.strip():
            lines.append(item.discussion.strip())
        if item.motion.strip():
            mover = f" by {item.moved_by}" if item.moved_by else ""
            second = f", seconded by {item.seconded_by}" if item.seconded_by else ""
            carried = "carried" if item.votes_for > item.votes_against else "failed"
            tally = f"{item.votes_for}–{item.votes_against}"
            if item.abstentions:
                tally += f", with {item.abstentions} abstaining"
            lines.append(f"Motion{mover}{second}: {item.motion.strip()} The motion {carried} {tally}.")
        lines.append(f"**Outcome: {item.get_outcome_display()}.**")
        conditions = [c.strip() for c in item.conditions.splitlines() if c.strip()]
        if conditions:
            lines.append("Conditions:")
            lines += [f"{n}. {c}" for n, c in enumerate(conditions, start=1)]
        lines.append("")

    if meeting.notes.strip():
        lines += ["## Other business", meeting.notes.strip(), ""]
    lines += ["## Adjournment", "There being no further business, the meeting was adjourned."]
    return "\n".join(lines).strip() + "\n"
