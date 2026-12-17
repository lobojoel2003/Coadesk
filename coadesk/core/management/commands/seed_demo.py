"""Load the Alder Falls demo: guidelines, a mapped district, decision history,
live applications at every stage, meetings and demo staff accounts.

    python manage.py seed_demo
    python manage.py seed_demo --flush --password demo-pass-2026
"""

from __future__ import annotations

import secrets
from datetime import datetime, time, timedelta
from pathlib import Path

from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group
from django.core.files import File
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from django.utils import timezone

from coadesk.applications import services
from coadesk.applications.models import Application, Decision, Inspection, WorkItem
from coadesk.archive.models import ArchiveRecord
from coadesk.core.demo import guidelines as demo_guidelines
from coadesk.core.demo import town
from coadesk.core.models import Commission, Sequence
from coadesk.core.permissions import COMMISSIONER_GROUP, STAFF_GROUP
from coadesk.guidelines.models import (
    GuidelineChapter,
    GuidelineFigure,
    GuidelineSection,
    MinorWorkRule,
    WorkType,
)
from coadesk.meetings.models import AgendaItem, Meeting
from coadesk.meetings.services import generate_minutes, record_item_outcome
from coadesk.properties.models import District, Property

DEMO_DIR = Path(__file__).resolve().parents[2] / "demo"
MEMBERS = ["Ruth Okonkwo (Chair)", "Daniel Avery", "Priya Natarajan", "Tom Lindqvist", "Grace Mbeki"]


def second_tuesday(year: int, month: int):
    first = datetime(year, month, 1).date()
    offset = (1 - first.weekday()) % 7
    return first + timedelta(days=offset + 7)


def meeting_dates(today):
    """The commission meets on the second Tuesday of each month."""
    this_month = second_tuesday(today.year, today.month)
    if this_month > today:
        upcoming = this_month
        prev_year, prev_month = (today.year, today.month - 1) if today.month > 1 else (today.year - 1, 12)
        previous = second_tuesday(prev_year, prev_month)
    else:
        previous = this_month
        next_year, next_month = (today.year, today.month + 1) if today.month < 12 else (today.year + 1, 1)
        upcoming = second_tuesday(next_year, next_month)
    return previous, upcoming


class Command(BaseCommand):
    help = "Load the Alder Falls demo commission (guidelines, district, decisions, applications, meetings)."

    def add_arguments(self, parser):
        parser.add_argument("--flush", action="store_true", help="Delete existing commission data first.")
        parser.add_argument("--password", help="Password for the demo accounts (default: random).")
        parser.add_argument("--no-users", action="store_true", help="Do not create demo accounts.")

    def handle(self, *args, **options):
        if options["flush"]:
            self.flush()
        elif GuidelineSection.objects.exists() or Property.objects.exists():
            raise CommandError("Commission data already exists. Re-run with --flush to replace it.")

        with transaction.atomic():
            self.today = timezone.localdate()
            self.commission()
            self.work_types = self.guidelines()
            self.properties = self.district()
            self.history()
            password = None if options["no_users"] else (options["password"] or secrets.token_urlsafe(9))
            self.staff_user = self.users(password) if password else None
            self.live_applications()

        self.stdout.write(self.style.SUCCESS("Alder Falls demo loaded."))
        self.stdout.write(
            f"  {WorkType.objects.count()} work types, {GuidelineSection.objects.count()} guideline sections, "
            f"{Property.objects.count()} properties, {ArchiveRecord.objects.count()} archived decisions, "
            f"{Application.objects.count()} applications"
        )
        if password:
            self.stdout.write("  Demo accounts (change these before going live):")
            self.stdout.write(f"    staff        / {password}   (commission staff)")
            self.stdout.write(f"    commissioner / {password}   (commissioner, read-only)")
            self.stdout.write(f"    admin        / {password}   (superuser)")

    # ------------------------------------------------------------------
    def flush(self):
        AgendaItem.objects.all().delete()
        Inspection.objects.all().delete()
        Decision.objects.all().delete()
        Application.objects.all().delete()
        Meeting.objects.all().delete()
        ArchiveRecord.objects.all().delete()
        Property.objects.all().delete()
        District.objects.all().delete()
        GuidelineFigure.objects.all().delete()
        GuidelineSection.objects.all().delete()
        GuidelineChapter.objects.all().delete()
        MinorWorkRule.objects.all().delete()
        WorkType.objects.all().delete()
        Sequence.objects.all().delete()
        get_user_model().objects.filter(username__in=["staff", "commissioner", "admin"]).delete()

    def commission(self):
        commission = Commission.load()
        commission.name = "Alder Falls Historic District Commission"
        commission.municipality = "Village of Alder Falls"
        commission.ordinance_citation = "Village Code Chapter 142, Historic Preservation"
        commission.intro = (
            "Alder Falls' historic district has 34 buildings along Main, Mill, Water, Church and Elm "
            "Streets. Pick your building, describe the work and see the guidelines that apply. Small, "
            "in-kind repairs are approved by staff in days; larger changes go to the commission."
        )
        commission.address = "Village Hall, 1 Main Street, Alder Falls"
        commission.email = "preservation@alderfalls.example"
        commission.phone = "(555) 014-2200"
        commission.chair_name = "Ruth Okonkwo"
        commission.staff_name = "Sam Whitaker"
        commission.staff_title = "Preservation Planner"
        commission.meeting_schedule = "Second Tuesday of each month, 7:00 pm, Village Hall"
        commission.map_center_lat = town.ORIGIN_LAT
        commission.map_center_lng = town.ORIGIN_LNG
        commission.map_zoom = 17
        commission.map_show_tiles = False
        commission.save()

    def guidelines(self) -> dict[str, WorkType]:
        work_types = {}
        for order, (slug, name, category, synonyms, review) in enumerate(demo_guidelines.WORK_TYPES):
            work_types[slug] = WorkType.objects.create(
                slug=slug, name=name, category=category, synonyms=synonyms, default_review=review, order=order
            )
        for order, rule in enumerate(demo_guidelines.MINOR_WORK_RULES):
            obj = MinorWorkRule.objects.create(
                code=rule["code"],
                title=rule["title"],
                description=rule["description"],
                ordinance_reference=rule["ordinance_reference"],
                track=rule["track"],
                actions=rule.get("actions", []),
                elevations=rule.get("elevations", []),
                requires_in_kind=rule.get("requires_in_kind", False),
                requires_not_visible=rule.get("requires_not_visible", False),
                order=order,
            )
            obj.work_types.set([work_types[s] for s in rule["work_types"]])
        for chapter_data in demo_guidelines.CHAPTERS:
            chapter = GuidelineChapter.objects.create(
                number=chapter_data["number"], title=chapter_data["title"], summary=chapter_data["summary"]
            )
            for order, data in enumerate(chapter_data["sections"]):
                section = GuidelineSection.objects.create(
                    chapter=chapter,
                    number=data["number"],
                    title=data["title"],
                    intent=data["intent"],
                    text="\n".join(data["standards"]),
                    elevations=data.get("elevations", []),
                    actions=data.get("actions", []),
                    keywords=data.get("keywords", ""),
                    discouraged_materials=data.get("discouraged", ""),
                    standard_condition=data.get("condition", ""),
                    applies_generally=data.get("applies_generally", False),
                    order=order,
                )
                section.work_types.set([work_types[s] for s in data.get("work_types", [])])
                for fig_order, (image, kind, caption) in enumerate(data.get("figures", [])):
                    figure = GuidelineFigure(section=section, caption=caption, kind=kind, order=fig_order)
                    with (DEMO_DIR / "figures" / f"{image}.png").open("rb") as fh:
                        figure.image.save(f"{image}.png", File(fh), save=True)
                section.save()  # refresh the search vector now that work types are set
        return work_types

    def district(self) -> dict[str, Property]:
        district = District.objects.create(
            name="Alder Falls Historic District",
            description="The village's 19th- and early 20th-century commercial core and the residential streets around it.",
            designated_on=datetime(1986, 6, 10).date(),
            boundary=town.boundary_geojson(),
            streets=town.streets_geojson(),
        )
        props = {}
        for data in town.properties():
            prop = Property(
                district=district,
                address=data["address"],
                parcel_id=data["parcel_id"],
                status=data["status"],
                architectural_style=data["architectural_style"],
                construction_date=data["construction_date"],
                description=data["description"],
                latitude=data["latitude"],
                longitude=data["longitude"],
                footprint=data["footprint"] or data["vacant_lot"],
            )
            if data["facade"]:
                with (DEMO_DIR / "facades" / f"{data['facade']}.png").open("rb") as fh:
                    prop.photo.save(f"{data['facade']}.png", File(fh), save=False)
            prop.save()
            props[prop.address] = prop
        return props

    def history(self):
        for index, (days, address, types, summary, outcome, kind, conditions) in enumerate(town.HISTORY):
            decided = self.today - timedelta(days=days)
            approval = outcome in ("approved", "approved_with_conditions")
            record = ArchiveRecord.objects.create(
                decided_on=decided,
                address=address,
                property=self.properties.get(address),
                summary=summary,
                outcome=outcome,
                conditions=conditions,
                certificate_number=f"COA-{decided.year}-{900 + index:03d}" if approval else "",
                review_kind=kind,
                source=ArchiveRecord.Source.IMPORTED,
                source_reference="Commission minutes and certificate files",
            )
            record.work_types.set([self.work_types[t] for t in types])

    def users(self, password: str):
        User = get_user_model()
        staff_group = Group.objects.get_or_create(name=STAFF_GROUP)[0]
        member_group = Group.objects.get_or_create(name=COMMISSIONER_GROUP)[0]
        staff = User.objects.create_user(
            "staff", "staff@alderfalls.example", password, first_name="Sam", last_name="Whitaker"
        )
        staff.groups.add(staff_group)
        member = User.objects.create_user(
            "commissioner",
            "commissioner@alderfalls.example",
            password,
            first_name="Daniel",
            last_name="Avery",
        )
        member.groups.add(member_group)
        User.objects.create_superuser("admin", "admin@alderfalls.example", password, first_name="Admin")
        return staff

    # ------------------------------------------------------------------
    def _apply(
        self, address, days_ago, applicant, summary, items, *, role="owner", photo=None, completion=None
    ):
        submitted = timezone.now() - timedelta(days=days_ago, hours=3)
        application = Application(
            property=self.properties[address],
            applicant_name=applicant,
            applicant_email=f"{applicant.split()[0].lower()}@example.com",
            applicant_phone="(555) 010-0000",
            applicant_role=role,
            owner_consent=True,
            project_summary=summary,
            submitted_at=submitted,
            expected_completion=completion,
        )
        work_items = []
        for item in items:
            work_type = self.work_types[item.pop("type")]
            work_items.append(WorkItem(work_type=work_type, **item))
        photos = []
        if photo:
            handle = (DEMO_DIR / "facades" / f"{photo}.png").open("rb")
            photos.append(File(handle, name=f"{photo}-existing.png"))
        try:
            submission = services.submit_application(
                application, work_items, photos, captions=["Existing conditions (drawing)"], notify=False
            )
        finally:
            for upload in photos:
                upload.close()
        return submission.application

    def live_applications(self):
        today = self.today
        previous_date, upcoming_date = meeting_dates(today)
        tz = timezone.get_current_timezone()
        previous = Meeting.objects.create(
            starts_at=timezone.make_aware(datetime.combine(previous_date, time(19, 0)), tz),
            location="Village Hall, 1 Main Street",
            status=Meeting.Status.HELD,
            members_present="\n".join(MEMBERS[:4]),
            members_absent=MEMBERS[4],
            notes="Public comment: none. The commission reviewed the draft solar guidance for section 12.1.",
        )
        upcoming = Meeting.objects.create(
            starts_at=timezone.make_aware(datetime.combine(upcoming_date, time(19, 0)), tz),
            location="Village Hall, 1 Main Street",
            members_present="\n".join(MEMBERS),
        )

        # Approved by staff, inspection now overdue ------------------------
        gutter = self._apply(
            "22 Water Street",
            230,
            "Olivia Chen",
            "Replace the leaking gutters and downspouts.",
            [
                dict(
                    type="gutters",
                    action="replace",
                    elevation="whole",
                    existing_material="aluminum k-style",
                    proposed_material="half-round aluminum, white",
                    visible_from_street=True,
                    description="Replace all gutters and downspouts.",
                )
            ],
            photo="colonial-revival",
            completion=today - timedelta(days=150),
        )
        services.record_decision(
            gutter,
            outcome=Decision.Outcome.APPROVED,
            kind=Decision.Kind.ADMINISTRATIVE,
            decided_on=today - timedelta(days=220),
            user=self.staff_user,
            findings="Half-round profile meets 5.4.",
            notify=False,
        )

        # Decided at the previous meeting -----------------------------------
        porch = self._apply(
            "15 Water Street",
            62,
            "Helen Marsh",
            "Enclose the front porch with windows to make a year-round sunroom.",
            [
                dict(
                    type="porches",
                    action="alter",
                    elevation="front",
                    existing_material="wood posts and balustrade",
                    proposed_material="framed walls with vinyl windows",
                    description="Enclose the full-width front porch with insulated walls and four windows.",
                )
            ],
            photo="queen-anne",
        )
        roof = self._apply(
            "120 Main Street",
            55,
            "Marcus Bell",
            "Replace the worn asphalt roof and rebuild the porch steps.",
            [
                dict(
                    type="roofing",
                    action="replace",
                    elevation="roof",
                    existing_material="asphalt shingles",
                    proposed_material="architectural asphalt shingles, dark gray",
                    description="Strip and replace the asphalt roof on the main house.",
                ),
                dict(
                    type="porches",
                    action="replace",
                    elevation="front",
                    existing_material="wood",
                    proposed_material="wood",
                    in_kind=False,
                    description="Rebuild the porch steps with wood treads and add a painted wood handrail.",
                ),
            ],
            photo="queen-anne",
        )
        roof_item = AgendaItem.objects.create(meeting=previous, application=roof, order=1)
        porch_item = AgendaItem.objects.create(meeting=previous, application=porch, order=2)
        Application.objects.filter(pk__in=[porch.pk, roof.pk]).update(status=Application.Status.SCHEDULED)
        porch.refresh_from_db()
        roof.refresh_from_db()
        record_item_outcome(
            roof_item,
            outcome="approved_with_conditions",
            motion="Approve as submitted with the staff conditions.",
            moved_by="Priya Natarajan",
            seconded_by="Tom Lindqvist",
            votes_for=4,
            conditions="Shingles shall be a uniform dark color.\nHandrail shall be simple painted wood.",
            discussion="The applicant confirmed the porch posts and balusters will be kept.",
            notify=False,
        )
        record_item_outcome(
            porch_item,
            outcome="denied",
            motion="Deny the enclosure of the front porch as inconsistent with 4.1.",
            moved_by="Daniel Avery",
            seconded_by="Ruth Okonkwo (Chair)",
            votes_for=4,
            discussion="Members suggested a rear sunroom addition under 10.1 as an alternative; the applicant may reapply.",
            notify=False,
        )
        previous.minutes = generate_minutes(previous)
        previous.minutes_generated_at = timezone.now()
        previous.minutes_approved = True
        previous.save()

        # Approved by staff recently, inspection upcoming ------------------
        windows = self._apply(
            "29 Church Street",
            24,
            "Nadia Petrov",
            "Replace two rotted side windows with matching wood windows.",
            [
                dict(
                    type="windows",
                    action="replace",
                    elevation="side",
                    existing_material="wood, 2-over-2",
                    proposed_material="wood, 2-over-2",
                    in_kind=True,
                    visible_from_street=True,
                    description="Two first-floor windows on the north side have rotted bottom rails and sills beyond repair.",
                )
            ],
            photo="queen-anne",
            completion=today + timedelta(days=4),
        )
        report = windows.report
        services.approve_administratively(
            windows,
            self.staff_user,
            conditions=report.suggested_conditions,
            findings="In-kind replacement under MW-2; staff confirmed the sash cannot be repaired.",
            notify=False,
        )

        # Open applications: the staff queue -------------------------------
        self._apply(
            "41 Church Street",
            2,
            "Jordan Alvarez",
            "Replace the windows on the side elevation; the bottom sashes are rotted.",
            [
                dict(
                    type="windows",
                    action="replace",
                    elevation="side",
                    existing_material="wood, 2-over-2",
                    proposed_material="wood, 2-over-2",
                    in_kind=True,
                    visible_from_street=True,
                    description="Replace three deteriorated 2-over-2 wood windows on the south side with new wood windows of the same pattern and size.",
                )
            ],
            photo="italianate",
            completion=today + timedelta(days=90),
        )
        self._apply(
            "112 Main Street",
            5,
            "Ellen Fairweather",
            "Add solar panels on the back of the house.",
            [
                dict(
                    type="solar",
                    action="install",
                    elevation="roof",
                    proposed_material="black-framed panels, flush mounted",
                    visible_from_street=False,
                    description="Twelve panels on the rear slope of the main roof, flush mounted, not visible from Main Street.",
                )
            ],
            photo="colonial-revival",
        )
        siding = self._apply(
            "7 Water Street",
            3,
            "Kevin O'Hare",
            "Cover the house in vinyl siding to cut down on painting.",
            [
                dict(
                    type="siding",
                    action="replace",
                    elevation="whole",
                    existing_material="wood clapboard",
                    proposed_material="vinyl clapboard, white",
                    visible_from_street=True,
                    description="Install vinyl siding over the existing clapboard on all four elevations, wrapping the window casings.",
                )
            ],
            photo="greek-revival",
        )
        services.start_review(siding, self.staff_user)
        slate = self._apply(
            "18 Mill Street",
            19,
            "Grace Holloway",
            "Replace the slate roof with synthetic slate.",
            [
                dict(
                    type="roofing",
                    action="replace",
                    elevation="roof",
                    existing_material="slate with fishscale band",
                    proposed_material="synthetic slate",
                    visible_from_street=True,
                    description="The slate is failing on the north slope. Replace all slopes with a synthetic slate product of similar color.",
                )
            ],
            photo="italianate",
        )
        services.schedule_for_meeting(slate, upcoming)
        sign = self._apply(
            "211 Main Street",
            12,
            "Priya Shah",
            "New sign and awning for the bakery opening in the spring.",
            [
                dict(
                    type="signs",
                    action="install",
                    elevation="front",
                    proposed_material="painted wood, gooseneck lights",
                    visible_from_street=True,
                    description="Painted wood sign in the sign band, 14 feet by 2 feet, lit by two gooseneck lamps.",
                ),
                dict(
                    type="storefronts",
                    action="install",
                    elevation="front",
                    proposed_material="canvas awning",
                    visible_from_street=True,
                    description="Operable canvas awning over the two display windows.",
                ),
            ],
            role="tenant",
            photo="commercial",
        )
        services.schedule_for_meeting(sign, upcoming)
        self._apply(
            "301 Main Street",
            1,
            "Leo Kaminski",
            "Repaint the house in new colors.",
            [
                dict(
                    type="painting",
                    action="alter",
                    elevation="whole",
                    existing_material="painted wood",
                    proposed_material="painted wood",
                    description="Body sage green, trim cream, sash dark red.",
                )
            ],
            photo="bungalow",
        )
