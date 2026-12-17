import json

import pytest
from django.core import mail
from django.urls import reverse

from coadesk.applications.models import Application, Decision
from coadesk.guidelines.models import WorkType

pytestmark = pytest.mark.django_db


def form_data(prop, **overrides):
    windows = WorkType.objects.get(slug="windows")
    data = {
        "property": prop("41 Church Street").pk,
        "project_summary": "Replace the windows on the side elevation.",
        "applicant_name": "Jo Rivera",
        "applicant_email": "jo@example.test",
        "applicant_role": "owner",
        "items-TOTAL_FORMS": "1",
        "items-INITIAL_FORMS": "0",
        "items-MIN_NUM_FORMS": "1",
        "items-MAX_NUM_FORMS": "10",
        "items-0-work_type": windows.pk,
        "items-0-action": "replace",
        "items-0-elevation": "side",
        "items-0-existing_material": "wood 2/2",
        "items-0-proposed_material": "wood 2/2",
        "items-0-in_kind": "on",
        "items-0-visible_from_street": "on",
        "items-0-description": "Three rotted sashes.",
    }
    data.update(overrides)
    return data


@pytest.mark.parametrize(
    "url",
    [
        "/",
        "/apply/",
        "/apply/?property=41-church-street",
        "/guidelines/",
        "/guidelines/?q=vinyl+siding",
        "/guidelines/?work_type=windows",
        "/guidelines/2.3/",
        "/guidelines/1.1/",
        "/properties/",
        "/properties/?q=Main&status=contributing",
        "/properties/41-church-street/",
        "/decisions/",
        "/decisions/?q=slate+roof&outcome=denied",
        "/decisions/?work_type=1&year=2024",
        "/meetings/",
        "/verify/",
        "/accounts/login/",
    ],
)
def test_public_pages_render(client, url):
    response = client.get(url)
    assert response.status_code == 200, url
    assert b"Coadesk" in response.content


def test_home_shows_commission_and_map(client):
    response = client.get("/")
    assert b"Alder Falls Historic District Commission" in response.content
    assert b"data-map" in response.content


def test_geojson_lists_buildings(client):
    data = client.get("/properties/map.geojson").json()
    assert data["type"] == "FeatureCollection"
    assert len(data["features"]) == 34
    assert data["district"]["boundary"]["type"] == "Polygon"
    first = data["features"][0]["properties"]
    assert first["apply_url"].startswith("/apply/?property=")


def test_healthz_reports_version(client):
    data = client.get("/healthz").json()
    assert data["status"] == "ok" and data["database"] == "ok"
    assert data["version"]


def test_unknown_section_404(client):
    assert client.get("/guidelines/99.9/").status_code == 404
    assert client.get("/properties/no-such-place/").status_code == 404


def test_preview_returns_live_guidance(client, prop):
    response = client.post(reverse("applications:preview"), form_data(prop))
    html = response.content.decode()
    assert response.status_code == 200
    assert "Administrative approval" in html
    assert "Replacement windows" in html
    assert "Past decisions on similar work" in html


def test_preview_with_nothing_chosen(client):
    response = client.post(reverse("applications:preview"), {"items-TOTAL_FORMS": "x"})
    assert response.status_code == 200
    assert b"Choose the kind of work" in response.content


def test_preview_requires_post(client):
    assert client.get(reverse("applications:preview")).status_code == 405


def test_apply_end_to_end(client, prop, png_upload, django_capture_on_commit_callbacks):
    data = form_data(prop, photos=[png_upload("a.png"), png_upload("b.png")])
    with django_capture_on_commit_callbacks(execute=True):
        response = client.post("/apply/", data)
    application = Application.objects.order_by("-pk").first()
    assert response.status_code == 302
    assert response["Location"] == application.get_tracking_url()
    assert application.photos.count() == 2
    assert application.review_track == "administrative"
    assert application.source == "online"
    assert len(mail.outbox) == 2

    page = client.get(response["Location"])
    assert page.status_code == 200
    assert b"Eligible for staff approval" in page.content
    assert b"Replacement windows" in page.content


def test_apply_validation_errors(client, prop):
    data = form_data(
        prop, applicant_role="contractor", estimated_start="2027-05-01", expected_completion="2027-01-01"
    )
    response = client.post("/apply/", data)
    assert response.status_code == 200
    content = response.content.decode()
    assert "Confirm the owner has authorised you to apply." in content
    assert "Completion cannot be before the start." in content


def test_apply_rejects_too_many_or_bad_photos(client, prop, png_upload, settings):
    settings.COADESK_MAX_PHOTOS = 1
    response = client.post("/apply/", form_data(prop, photos=[png_upload("a.png"), png_upload("b.png")]))
    assert b"Upload at most 1 photos." in response.content
    settings.COADESK_MAX_PHOTOS = 5
    settings.COADESK_MAX_PHOTO_MB = 0
    response = client.post("/apply/", form_data(prop, photos=[png_upload("big.png")]))
    assert b"larger than 0 MB" in response.content


def test_tracking_page_for_scheduled_and_decided(client):
    scheduled = Application.objects.filter(status="scheduled").first()
    response = client.get(scheduled.get_tracking_url())
    assert b"Scheduled for the commission" in response.content

    denied = Application.objects.filter(status="denied").first()
    response = client.get(denied.get_tracking_url())
    assert b"Denied on" in response.content
    notice = client.get(reverse("applications:track_certificate", args=[denied.token]))
    assert b"Notice of Decision" in notice.content


def test_certificate_and_verification(client):
    decision = Decision.objects.exclude(certificate_number=None).select_related("application").first()
    response = client.get(reverse("applications:track_certificate", args=[decision.application.token]))
    assert response.status_code == 200
    content = response.content.decode()
    assert "Certificate of Appropriateness" in content
    assert decision.certificate_number in content
    assert "<svg" in content  # QR code for verification

    verify = client.get(f"/verify/{decision.certificate_number}/")
    assert b"Valid certificate" in verify.content
    lookup = client.get("/verify/?n=" + decision.certificate_number.lower())
    assert b"Valid certificate" in lookup.content
    missing = client.get("/verify/COA-1900-999/")
    assert b"No certificate found" in missing.content


def test_certificate_needs_a_decision(client):
    open_app = Application.objects.filter(status="submitted").first()
    response = client.get(reverse("applications:track_certificate", args=[open_app.token]))
    assert response.status_code == 404


def test_archive_detail_and_exports(client):
    data = client.get("/decisions/export.json?outcome=denied").json()["decisions"]
    assert data and all(d["outcome"] == "denied" for d in data)
    assert "applicant" not in json.dumps(data).lower()
    csv_response = client.get("/decisions/export.csv")
    assert csv_response["Content-Type"].startswith("text/csv")
    assert csv_response.content.decode().splitlines()[0].startswith("decided_on,address")
    from coadesk.archive.models import ArchiveRecord

    record = ArchiveRecord.objects.filter(application__isnull=False).first()
    page = client.get(record.get_absolute_url())
    assert page.status_code == 200
    assert record.address.encode() in page.content


def test_public_meeting_pages(client):
    from coadesk.meetings.models import Meeting

    held = Meeting.objects.get(status="held")
    response = client.get(held.get_public_url())
    assert b"Minutes" in response.content
    upcoming = Meeting.objects.get(status="scheduled")
    response = client.get(upcoming.get_public_url())
    assert b"Agenda" in response.content
    upcoming.status = "cancelled"
    upcoming.save()
    assert client.get(upcoming.get_public_url()).status_code == 404


def test_staff_pages_need_login(client):
    response = client.get("/staff/")
    assert response.status_code == 302
    assert response["Location"].startswith("/accounts/login/")


def test_media_is_served(client):
    from coadesk.guidelines.models import GuidelineFigure

    figure = GuidelineFigure.objects.first()
    response = client.get(figure.image.url)
    assert response.status_code == 200
