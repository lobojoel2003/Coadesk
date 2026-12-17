from datetime import timedelta

import pytest
from django.urls import reverse
from django.utils import timezone

from coadesk.applications.models import Application, GuidelineCitation, Inspection
from coadesk.guidelines.models import GuidelineSection
from coadesk.meetings.models import AgendaItem, Meeting

pytestmark = pytest.mark.django_db


def app_at(address):
    return Application.objects.filter(property__address=address).order_by("-pk").first()


def url(name, application, *args):
    return reverse(f"applications:{name}", args=[application.number, *args])


@pytest.mark.parametrize(
    "path",
    [
        "/staff/",
        "/staff/applications/",
        "/staff/applications/?status=all&q=Church",
        "/staff/applications/?status=approved&track=administrative",
        "/staff/inspections/",
        "/staff/inspections/?show=all",
        "/staff/inspections/?show=passed",
        "/staff/meetings/",
    ],
)
def test_staff_pages_render(staff_client, path):
    assert staff_client.get(path).status_code == 200


def test_commissioner_can_read_but_not_act(commissioner_client):
    application = app_at("7 Water Street")
    assert commissioner_client.get("/staff/").status_code == 200
    assert commissioner_client.get(application.get_absolute_url()).status_code == 200
    assert commissioner_client.post(url("withdraw", application)).status_code == 403
    assert commissioner_client.get(url("edit_report", application)).status_code == 403


def test_regular_user_is_forbidden(client, django_user_model):
    user = django_user_model.objects.create_user("visitor", password="pw-for-tests-1")
    client.force_login(user)
    assert client.get("/staff/").status_code == 403


def test_application_detail_shows_everything(staff_client):
    response = staff_client.get(app_at("7 Water Street").get_absolute_url())
    content = response.content.decode()
    assert "Full commission review" in content
    assert "Substitute siding materials" in content
    assert "Staff recommendation" in content
    assert "Similar past decisions" in content
    assert "Place on the agenda" in content


def test_review_flow_for_minor_work(staff_client):
    application = app_at("41 Church Street")
    staff_client.post(url("start_review", application))
    application.refresh_from_db()
    assert application.status == "in_review"

    response = staff_client.post(
        url("approve", application), {"conditions": "Match the sash.", "findings": "OK"}
    )
    assert response.status_code == 302
    application.refresh_from_db()
    assert application.status == "approved"
    certificate = staff_client.get(url("certificate", application))
    assert b"Match the sash." in certificate.content

    again = staff_client.post(url("approve", application), {}, follow=True)
    assert b"already closed" in again.content


def test_track_override_and_restore(staff_client):
    application = app_at("41 Church Street")
    response = staff_client.post(
        url("override_track", application), {"review_track": "full", "reason": "Landmark-adjacent"}
    )
    assert response.status_code == 302
    application.refresh_from_db()
    assert application.review_track == "full" and application.track_overridden
    bad = staff_client.post(url("override_track", application), {"review_track": "full"}, follow=True)
    assert b"give a reason" in bad.content
    staff_client.post(url("clear_override", application))
    application.refresh_from_db()
    assert application.review_track == "administrative" and not application.track_overridden


def test_report_edit_regenerate_and_print(staff_client):
    application = app_at("7 Water Street")
    edit_url = url("edit_report", application)
    assert staff_client.get(edit_url).status_code == 200
    response = staff_client.post(
        edit_url, {"recommendation": "deny", "suggested_conditions": "", "body": "## Custom\nStaff text."}
    )
    assert response.status_code == 302
    application.report.refresh_from_db()
    assert application.report.is_edited and application.report.recommendation == "deny"

    staff_client.post(url("refresh", application))
    application.report.refresh_from_db()
    assert application.report.body.startswith("## Custom")

    printed = staff_client.get(url("report_print", application))
    assert b"<h3>Custom</h3>" in printed.content

    staff_client.post(url("regenerate_report", application))
    application.report.refresh_from_db()
    assert not application.report.is_edited


def test_citation_management(staff_client):
    application = app_at("7 Water Street")
    section = GuidelineSection.objects.get(number="9.1")
    staff_client.post(url("add_citation", application), {"section": section.pk, "note": "Fence too"})
    citation = GuidelineCitation.objects.get(application=application, section=section)
    assert citation.source == "staff"
    existing = application.citations.exclude(pk=citation.pk).first()
    staff_client.post(url("add_citation", application), {"section": existing.section.pk})
    existing.refresh_from_db()
    assert existing.source == "staff"

    staff_client.post(
        url("update_citation", application, citation.pk), {"finding": "not_applicable", "note": "n/a"}
    )
    citation.refresh_from_db()
    assert citation.finding == "not_applicable"
    staff_client.post(url("remove_citation", application, citation.pk))
    assert not GuidelineCitation.objects.filter(pk=citation.pk).exists()


def test_schedule_and_withdraw(staff_client):
    application = app_at("7 Water Street")
    meeting = Meeting.objects.get(status="scheduled")
    staff_client.post(url("schedule", application), {"meeting": meeting.pk})
    application.refresh_from_db()
    assert application.status == "scheduled"
    bad = staff_client.post(url("schedule", application), {"meeting": 0}, follow=True)
    assert b"Choose an upcoming meeting" in bad.content
    staff_client.post(url("withdraw", application))
    application.refresh_from_db()
    assert application.status == "withdrawn"


def test_full_review_cannot_be_approved_from_the_ui(staff_client):
    application = app_at("7 Water Street")
    response = staff_client.post(url("approve", application), {}, follow=True)
    assert b"needs a commission vote" in response.content


def test_inspection_update_and_safe_redirect(staff_client):
    inspection = Inspection.objects.filter(status="scheduled").first()
    response = staff_client.post(
        reverse("applications:inspection_update", args=[inspection.pk]),
        {"status": "passed", "due_on": inspection.due_on.isoformat(), "next": "https://evil.example/"},
    )
    assert response["Location"] == reverse("applications:inspections")
    inspection.refresh_from_db()
    assert inspection.status == "passed"
    assert inspection.completed_on == timezone.localdate()

    response = staff_client.post(
        reverse("applications:inspection_update", args=[inspection.pk]),
        {"status": "bogus", "next": "/staff/"},
    )
    assert response["Location"] == "/staff/"


def test_calendar_feed_requires_token(client, settings):
    settings.COADESK_CALENDAR_TOKEN = ""
    assert client.get(reverse("applications:inspections_ics")).status_code == 403
    settings.COADESK_CALENDAR_TOKEN = "s3cret-token"
    assert client.get(reverse("applications:inspections_ics") + "?token=nope").status_code == 403
    response = client.get(reverse("applications:inspections_ics") + "?token=s3cret-token")
    body = response.content.decode()
    assert response["Content-Type"].startswith("text/calendar")
    assert body.startswith("BEGIN:VCALENDAR") and "BEGIN:VEVENT" in body
    assert "Inspect 22 Water Street" in body


def test_inspection_list_shows_calendar_link_to_staff(staff_client, settings):
    settings.COADESK_CALENDAR_TOKEN = "s3cret-token"
    assert b"Subscribe in your calendar" in staff_client.get("/staff/inspections/").content


def test_meeting_lifecycle(staff_client):
    when = (timezone.localtime() + timedelta(days=40)).strftime("%Y-%m-%dT19:00")
    response = staff_client.post(
        reverse("meetings:create"),
        {"starts_at": when, "location": "Hall", "status": "scheduled", "members_present": "A\nB\nC"},
    )
    meeting = Meeting.objects.order_by("-pk").first()
    assert response.status_code == 302 and meeting.location == "Hall"
    assert staff_client.get(reverse("meetings:create")).status_code == 200
    staff_client.post(
        reverse("meetings:edit", args=[meeting.pk]),
        {"starts_at": when, "location": "Annex", "status": "scheduled", "members_present": "A\nB\nC"},
    )
    meeting.refresh_from_db()
    assert meeting.location == "Annex"

    application = app_at("7 Water Street")
    staff_client.post(url("schedule", application), {"meeting": meeting.pk})
    item = AgendaItem.objects.get(meeting=meeting, application=application)
    detail = staff_client.get(meeting.get_absolute_url())
    assert b"Record the motion and vote" in detail.content

    outcome_url = reverse("meetings:record_outcome", args=[meeting.pk, item.pk])
    bad = staff_client.post(outcome_url, {f"item{item.pk}-outcome": "approved_with_conditions"}, follow=True)
    assert b"List the conditions" in bad.content
    bad = staff_client.post(
        outcome_url,
        {
            f"item{item.pk}-outcome": "approved",
            f"item{item.pk}-votes_for": "1",
            f"item{item.pk}-votes_against": "2",
        },
        follow=True,
    )
    assert b"more votes for than against" in bad.content
    staff_client.post(
        outcome_url,
        {
            f"item{item.pk}-outcome": "denied",
            f"item{item.pk}-motion": "Deny vinyl siding.",
            f"item{item.pk}-votes_for": "3",
            f"item{item.pk}-votes_against": "0",
            f"item{item.pk}-abstentions": "0",
        },
    )
    application.refresh_from_db()
    assert application.status == "denied"
    again = staff_client.post(
        outcome_url,
        {
            f"item{item.pk}-outcome": "denied",
            f"item{item.pk}-votes_for": "3",
            f"item{item.pk}-votes_against": "0",
            f"item{item.pk}-abstentions": "0",
        },
        follow=True,
    )
    assert b"already has an outcome" in again.content

    staff_client.post(reverse("meetings:draft_minutes", args=[meeting.pk]))
    meeting.refresh_from_db()
    assert "Deny vinyl siding." in meeting.minutes
    staff_client.post(
        reverse("meetings:save_minutes", args=[meeting.pk]), {"minutes": "Edited.", "minutes_approved": "on"}
    )
    meeting.refresh_from_db()
    assert meeting.minutes == "Edited." and meeting.minutes_approved


def test_remove_agenda_item(staff_client):
    meeting = Meeting.objects.get(status="scheduled")
    item = meeting.items.first()
    staff_client.post(reverse("meetings:remove_item", args=[meeting.pk, item.pk]))
    assert not AgendaItem.objects.filter(pk=item.pk).exists()
    item.application.refresh_from_db()
    assert item.application.status == "in_review"

    held = Meeting.objects.get(status="held")
    decided = held.items.first()
    response = staff_client.post(reverse("meetings:remove_item", args=[held.pk, decided.pk]), follow=True)
    assert b"already has an outcome" in response.content


def test_staff_paper_application_is_marked(client, django_user_model, prop):
    admin = django_user_model.objects.create_superuser("boss", "boss@example.test", "pw-for-tests-1")
    client.force_login(admin)
    from tests.test_views_public import form_data

    response = client.post("/apply/", form_data(prop))
    assert response.status_code == 302
    assert Application.objects.order_by("-pk").first().source == "staff"


def test_admin_pages_load(client, django_user_model):
    admin = django_user_model.objects.create_superuser("root", "root@example.test", "pw-for-tests-1")
    client.force_login(admin)
    for path in [
        "/admin/",
        "/admin/guidelines/guidelinesection/",
        "/admin/guidelines/guidelinesection/1/change/",
        "/admin/applications/application/",
        "/admin/core/commission/",
        "/admin/archive/archiverecord/",
        "/admin/meetings/meeting/",
        "/admin/properties/property/",
    ]:
        assert client.get(path).status_code == 200, path
