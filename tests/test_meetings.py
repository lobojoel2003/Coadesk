import pytest

from coadesk.applications import services
from coadesk.applications.models import Application
from coadesk.meetings.models import AgendaItem, Meeting
from coadesk.meetings.services import generate_minutes, record_item_outcome

pytestmark = pytest.mark.django_db


@pytest.fixture
def upcoming():
    return Meeting.objects.filter(status="scheduled").order_by("starts_at").first()


@pytest.fixture
def item(upcoming):
    return upcoming.items.select_related("application").first()


def test_seeded_meetings():
    held = Meeting.objects.get(status="held")
    assert held.minutes_approved
    assert "## Call to order" in held.minutes
    assert held.items.filter(outcome="denied").exists()
    assert str(held).startswith("Meeting of ")


def test_vote_creates_commission_decision(item, staff_user):
    record_item_outcome(
        item,
        outcome="approved_with_conditions",
        motion="Approve with conditions.",
        moved_by="A",
        seconded_by="B",
        votes_for=4,
        votes_against=1,
        conditions="Use slate.",
        user=staff_user,
        notify=False,
    )
    decision = item.application.decision
    assert decision.kind == "commission"
    assert decision.meeting == item.meeting
    assert decision.vote_summary == "4–1"
    assert decision.certificate_number
    with pytest.raises(services.WorkflowError):
        record_item_outcome(item, outcome="denied", notify=False)


def test_continued_item_returns_to_review(item):
    record_item_outcome(item, outcome="continued", discussion="Bring samples.", notify=False)
    item.application.refresh_from_db()
    assert item.application.status == Application.Status.IN_REVIEW
    assert not hasattr(item.application, "decision") or item.application.decision is None


def test_withdrawn_item_withdraws_application(item):
    record_item_outcome(item, outcome="withdrawn", notify=False)
    item.application.refresh_from_db()
    assert item.application.status == Application.Status.WITHDRAWN


def test_pending_is_not_an_outcome(item):
    with pytest.raises(services.WorkflowError):
        record_item_outcome(item, outcome=AgendaItem.Outcome.PENDING)


def test_minutes_describe_votes_and_conditions(upcoming, item):
    record_item_outcome(
        item,
        outcome="denied",
        motion="Deny.",
        moved_by="A",
        seconded_by="B",
        votes_for=3,
        votes_against=2,
        abstentions=1,
        notify=False,
    )
    minutes = generate_minutes(upcoming)
    assert "Members present: Ruth Okonkwo (Chair)" in minutes
    assert "The motion carried 3–2, with 1 abstaining." in minutes
    assert "**Outcome: Denied.**" in minutes
    assert minutes.strip().endswith("adjourned.")


def test_minutes_for_empty_meeting(upcoming):
    upcoming.items.all().delete()
    upcoming.members_present = ""
    assert "No applications were on the agenda." in generate_minutes(upcoming)
    assert "none recorded" in generate_minutes(upcoming)
