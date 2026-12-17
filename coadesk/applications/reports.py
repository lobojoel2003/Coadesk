"""Draft the staff report for an application.

The draft is deterministic: the same application always produces the same
text, every claim cites a guideline section or a past decision, and staff can
edit every word before it goes to the commission.
"""

from __future__ import annotations

from dataclasses import dataclass

from django.utils import timezone
from django.utils.dateformat import format as date_format

from coadesk.archive.similar import Precedent, similar_decisions
from coadesk.guidelines.constants import Action, Review
from coadesk.guidelines.work import ProposedWork

from .models import Application, GuidelineCitation, StaffReport

Finding = GuidelineCitation.Finding
Recommendation = StaffReport.Recommendation


@dataclass
class Assessment:
    finding: str
    note: str


def assess(section, works: list[ProposedWork]) -> Assessment:
    """A first-pass finding for one guideline section against the proposal."""
    type_ids = {wt.pk for wt in section.work_types.all()}
    relevant = [w for w in works if not type_ids or w.work_type.pk in type_ids]
    if not relevant:
        return Assessment(
            Finding.NEEDS_INFO,
            "Cited because the description matches this section; staff to confirm it applies.",
        )

    for work in relevant:
        text = f"{work.proposed_material} {work.description}".lower()
        for term in section.discouraged_list:
            if term and term in text:
                return Assessment(
                    Finding.INCONSISTENT,
                    f"The proposal mentions {term}, which section {section.number} discourages.",
                )

    notes: list[str] = []
    needs_info = False
    for work in relevant:
        if work.action == Action.REPAIR:
            notes.append(f"{work.label.capitalize()} retains historic material.")
        elif work.effectively_in_kind:
            notes.append(f"{work.label.capitalize()} is in kind: same material and design.")
        elif work.action == Action.REMOVE and not work.visible_from_street:
            notes.append(f"{work.label.capitalize()} is not visible from the street.")
        elif work.materials_differ:
            needs_info = True
            notes.append(
                f"{work.label.capitalize()} would change {work.existing_material} to "
                f"{work.proposed_material}; confirm the substitute matches the historic profile, "
                "dimensions and finish."
            )
        else:
            needs_info = True
            notes.append(f"{work.label.capitalize()}: confirm materials and details against the standard.")
    return Assessment(Finding.NEEDS_INFO if needs_info else Finding.CONSISTENT, " ".join(notes))


def recommend(track: str, findings: list[str], conditions: list[str]) -> str:
    if track == Review.NONE:
        return Recommendation.NOT_REQUIRED
    if Finding.INCONSISTENT in findings:
        return Recommendation.DISCUSS
    if conditions or Finding.NEEDS_INFO in findings:
        return Recommendation.APPROVE_WITH_CONDITIONS
    return Recommendation.APPROVE


def _long_date(value) -> str:
    return date_format(value, "F j, Y")


def _quote(section) -> str:
    standards = section.standards
    return standards[0] if standards else section.intent


def build_report_text(
    application: Application,
    citations: list[GuidelineCitation],
    precedents: list[Precedent],
    recommendation: str,
    conditions: list[str],
) -> str:
    prop = application.property
    lines: list[str] = []

    descriptor = prop.get_status_display().lower()
    style = f" {prop.architectural_style}" if prop.architectural_style else ""
    built = f", built {prop.construction_date}" if prop.construction_date else ""
    district = f" in the {prop.district.name}" if prop.district else ""
    lines += [
        "## Summary",
        f"{prop.address} is a {descriptor}{style} building{built}{district}. "
        f"{application.applicant_name} ({application.get_applicant_role_display().lower()}) "
        f"applied on {_long_date(timezone.localtime(application.submitted_at))}: "
        f"{application.project_summary.strip()}",
        "",
        "## Proposed work",
    ]
    for item in application.items.all():
        details = []
        if item.existing_material:
            details.append(f"Existing: {item.existing_material}.")
        if item.proposed_material:
            details.append(f"Proposed: {item.proposed_material}.")
        details.append("In kind." if item.in_kind else "Not in kind.")
        details.append(
            "Visible from the street." if item.visible_from_street else "Not visible from the street."
        )
        lines.append(f"- **{item.label.capitalize()}.** {' '.join(details)} {item.description.strip()}")
    lines.append("")

    lines += ["## Review path", f"**{application.get_review_track_display()}.**"]
    if application.track_overridden and application.track_override_reason:
        lines.append(f"Staff set this track: {application.track_override_reason}")
    for entry in application.track_reasons:
        for reason in entry.get("reasons", []):
            lines.append(f"- {reason}")
    lines.append("")

    lines.append("## Applicable guidelines")
    if not citations:
        lines.append("No guideline sections matched. Staff should cite the governing sections.")
    for citation in citations:
        section = citation.section
        lines.append(f"### {section.number} {section.title}")
        quote = _quote(section)
        if quote:
            lines.append(f"> {quote}")
        label = Finding(citation.finding).label if citation.finding else Finding.PENDING.label
        lines.append(f"**Finding: {label}.** {citation.note}".rstrip())
        lines.append("")

    lines.append("## Similar past decisions")
    if not precedents:
        lines.append("No comparable decisions are in the archive yet.")
    for precedent in precedents:
        record = precedent.record
        number = f"**{record.certificate_number}**, " if record.certificate_number else ""
        lines.append(
            f"- {number}{record.address}, {_long_date(record.decided_on)}: "
            f"{record.get_outcome_display()}. {record.summary.strip()}"
        )
    lines.append("")

    lines += ["## Staff recommendation", f"**{Recommendation(recommendation).label}.**"]
    if recommendation == Recommendation.DISCUSS:
        lines.append(
            "Part of the proposal conflicts with the guidelines cited above. Staff recommends the "
            "commission discuss modifications with the applicant before voting."
        )
    if conditions:
        lines.append("Suggested conditions:")
        lines += [f"{n}. {c}" for n, c in enumerate(conditions, start=1)]
    return "\n".join(lines).strip() + "\n"


def generate_staff_report(application: Application, *, keep_edits: bool = False) -> StaffReport:
    """Create or refresh the draft. Assessments are written back to citations."""
    works = application.proposed_work
    citations = list(
        application.citations.select_related("section", "section__chapter").prefetch_related(
            "section__work_types"
        )
    )
    for citation in citations:
        if citation.source == GuidelineCitation.Source.STAFF and citation.finding:
            continue
        result = assess(citation.section, works)
        if citation.finding != result.finding or citation.note != result.note:
            citation.finding = result.finding
            citation.note = result.note
            citation.save(update_fields=["finding", "note"])

    findings = [c.finding for c in citations]
    conditions: list[str] = []
    for citation in citations:
        cond = citation.section.standard_condition.strip()
        if cond and citation.finding != Finding.NOT_APPLICABLE and cond not in conditions:
            conditions.append(cond)
    recommendation = recommend(application.review_track, findings, conditions)
    if recommendation in (Recommendation.APPROVE, Recommendation.NOT_REQUIRED):
        conditions = []

    precedents = similar_decisions(
        works,
        property_id=application.property_id,
        text=application.project_summary,
        exclude_application_id=application.pk,
    )
    body = build_report_text(application, citations, precedents, recommendation, conditions)

    report = StaffReport.objects.filter(application=application).first()
    if report and keep_edits and report.is_edited:
        return report
    if report is None:
        report = StaffReport(application=application)
    report.body = body
    report.recommendation = recommendation
    report.suggested_conditions = "\n".join(conditions)
    report.generated_at = timezone.now()
    report.is_edited = False
    report.updated_by = None
    report.save()
    return report
