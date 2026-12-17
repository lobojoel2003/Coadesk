from datetime import timedelta

import pytest
from django.core import mail
from django.utils import timezone

from coadesk.applications import services
from coadesk.applications.models import Application, Decision, Inspection, WorkItem
from coadesk.applications.reports import assess, recommend
from coadesk.archive.models import ArchiveRecord
from coadesk.guidelines.models import GuidelineSection
from coadesk.meetings.models import Meeting

pytestmark = pytest.mark.django_db


def new_application(prop, address="41 Church Street", **overrides):
    data = {
        "property": prop(address),
        "applicant_name": "Jo Rivera",
        "applicant_email": "jo@example.test",
        "project_summary": "Replace rotted side windows.",
    }
    data.update(overrides)
    return Application(**data)


def window_item(work_type, **overrides):
    data = {
        "work_type": work_type("windows"),
        "action": "replace",
        "elevation": "side",
        "existing_material": "wood 2/2",
        "proposed_material": "wood 2/2",
        "in_kind": True,
        "description": "Three windows with rotted bottom rails.",
    }
    data.update(overrides)
    return WorkItem(**data)


@pytest.fixture
def submitted(prop, work_type, png_upload, django_capture_on_commit_callbacks):
    with django_capture_on_commit_callbacks(execute=True):
        submission = services.submit_application(
            new_application(prop), [window_item(work_type)], [png_upload()], captions=["South side"]
        )
    return submission


def test_submission_analyses_and_notifies(submitted):
    application = submitted.application
    assert application.number.startswith(f"{timezone.localdate().year}-")
    assert application.review_track == "administrative"
    assert application.track_reasons[0]["rule"] == "MW-2"
    assert application.citations.filter(section__number="2.3").exists()
    assert application.photos.get().caption == "South side"
    assert application.report.recommendation == "approve_with_conditions"
    assert "## Applicable guidelines" in application.report.body
    assert submitted.tracking_url == f"https://coa.example.test/track/{application.token}/"
    subjects = sorted(m.subject for m in mail.outbox)
    assert any("received" in s for s in subjects)
    assert any(s.startswith("New application") for s in subjects)


def test_submission_needs_work_items(prop):
    with pytest.raises(services.WorkflowError):
        services.submit_application(new_application(prop), [], [])


def test_administrative_approval_issues_certificate_inspection_and_archive(
    submitted, staff_user, django_capture_on_commit_callbacks
):
    application = submitted.application
    application.expected_completion = timezone.localdate() + timedelta(days=30)
    application.save()
    mail.outbox.clear()
    with django_capture_on_commit_callbacks(execute=True):
        decision = services.approve_administratively(application, staff_user, conditions="Match the muntins.")
    application.refresh_from_db()
    assert application.status == Application.Status.APPROVED
    assert decision.outcome == Decision.Outcome.APPROVED_WITH_CONDITIONS
    assert decision.certificate_number.startswith(f"COA-{timezone.localdate().year}-")
    assert decision.expires_on == decision.decided_on + timedelta(days=365)
    inspection = decision.inspections.get()
    assert inspection.due_on == application.expected_completion + timedelta(days=14)
    record = ArchiveRecord.objects.get(application=application)
    assert record.source == "coadesk" and record.certificate_number == decision.certificate_number
    assert list(record.work_types.values_list("slug", flat=True)) == ["windows"]
    assert mail.outbox[0].subject.startswith(f"Decision on application {application.number}")
    assert decision.conditions_list == ["Match the muntins."]
    assert decision.vote_summary == ""
    assert not decision.is_expired

    with pytest.raises(services.WorkflowError, match="already closed"):
        services.approve_administratively(application, staff_user)


def test_no_certificate_needed_records_not_required(prop, work_type, staff_user):
    item = WorkItem(
        work_type=work_type("painting"), action="alter", elevation="whole", description="New colors"
    )
    application = services.submit_application(new_application(prop), [item], [], notify=False).application
    assert application.review_track == "none"
    decision = services.approve_administratively(application, staff_user, notify=False)
    assert decision.outcome == Decision.Outcome.NOT_REQUIRED
    assert decision.certificate_number is None
    assert not decision.inspections.exists()


def test_full_review_cannot_be_approved_by_staff(prop, work_type, staff_user):
    item = window_item(work_type, proposed_material="vinyl", in_kind=False)
    application = services.submit_application(new_application(prop), [item], [], notify=False).application
    assert application.review_track == "full"
    with pytest.raises(services.WorkflowError, match="commission vote"):
        services.approve_administratively(application, staff_user)


def test_conditions_required_for_conditional_approval(submitted):
    with pytest.raises(services.WorkflowError, match="condition"):
        services.record_decision(
            submitted.application, outcome="approved_with_conditions", kind="commission", notify=False
        )


def test_triage_override_survives_reanalysis(submitted):
    application = submitted.application
    application.review_track = "full"
    application.track_overridden = True
    application.save()
    services.run_triage(application)
    assert application.review_track == "full"


def test_refresh_keeps_staff_citations(submitted):
    application = submitted.application
    section = GuidelineSection.objects.get(number="9.1")
    application.citations.create(section=section, source="staff", finding="not_applicable", note="n/a")
    services.refresh_citations(application, use_llm=False)
    assert application.citations.filter(section=section, source="staff").exists()


def test_schedule_and_withdraw(submitted):
    application = submitted.application
    past = Meeting.objects.filter(status="held").first()
    with pytest.raises(services.WorkflowError, match="not happened yet"):
        services.schedule_for_meeting(application, past)
    upcoming = Meeting.objects.filter(status="scheduled").first()
    item = services.schedule_for_meeting(application, upcoming)
    application.refresh_from_db()
    assert application.status == Application.Status.SCHEDULED
    item.outcome = "continued"
    item.save()
    again = services.schedule_for_meeting(application, upcoming)
    assert again.pk == item.pk and again.outcome == "pending"
    services.withdraw(application)
    application.refresh_from_db()
    assert application.status == Application.Status.WITHDRAWN
    item.refresh_from_db()
    assert item.outcome == "withdrawn"
    with pytest.raises(services.WorkflowError):
        services.withdraw(application)


def test_start_review_assigns_staff(submitted, staff_user):
    application = submitted.application
    services.start_review(application, staff_user)
    application.refresh_from_db()
    assert application.status == Application.Status.IN_REVIEW
    assert application.assigned_to == staff_user


def test_inspection_reminders_go_out_once(django_capture_on_commit_callbacks):
    overdue = Inspection.objects.filter(status="scheduled", due_on__lt=timezone.localdate()).first()
    assert overdue is not None
    mail.outbox.clear()
    sent = services.send_inspection_reminders()
    assert sent >= 1
    overdue.refresh_from_db()
    assert overdue.reminder_sent_at is not None
    assert any("Inspection due" in m.subject for m in mail.outbox)
    assert services.send_inspection_reminders() == 0
    assert overdue.is_overdue and overdue.days_until_due < 0


def test_recommendation_logic():
    assert recommend("none", [], []) == "not_required"
    assert recommend("full", ["consistent", "inconsistent"], ["x"]) == "discuss"
    assert recommend("administrative", ["consistent"], ["x"]) == "approve_with_conditions"
    assert recommend("administrative", ["needs_info"], []) == "approve_with_conditions"
    assert recommend("administrative", ["consistent"], []) == "approve"


def test_assessment_messages(work):
    section = GuidelineSection.objects.get(number="2.3")
    assert assess(section, [work("windows", "replace", proposed_material="vinyl")]).finding == "inconsistent"
    assert assess(section, [work("windows", "repair")]).finding == "consistent"
    assert assess(section, [work("windows", "replace", in_kind=True)]).finding == "consistent"
    changed = assess(
        section, [work("windows", "replace", existing_material="wood", proposed_material="clad wood")]
    )
    assert changed.finding == "needs_info" and "clad wood" in changed.note
    unrelated = assess(section, [work("fences", "install", "site")])
    assert unrelated.finding == "needs_info" and "description matches" in unrelated.note
    hidden = assess(
        GuidelineSection.objects.get(number="9.1"),
        [work("fences", "remove", "site", visible_from_street=False)],
    )
    assert hidden.finding == "consistent"
