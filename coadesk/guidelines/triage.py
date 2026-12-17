"""Sort proposed work into review tracks: none, administrative or full.

Every decision comes with plain-language reasons so an owner understands the
path ahead and staff can check the reasoning against the ordinance.
"""

from __future__ import annotations

from collections.abc import Iterable, Sequence
from dataclasses import dataclass, field

from .constants import ELEVATION_PHRASES, TRACK_ORDER, Action, Elevation, Review, heavier
from .models import MinorWorkRule
from .work import ProposedWork

ALWAYS_FULL_ACTIONS = {Action.DEMOLISH, Action.CONSTRUCT}


@dataclass
class ItemTriage:
    work: ProposedWork
    track: str
    rule: MinorWorkRule | None = None
    reasons: list[str] = field(default_factory=list)

    @property
    def track_label(self) -> str:
        return Review(self.track).label

    def as_dict(self) -> dict:
        return {
            "work": self.work.label,
            "track": self.track,
            "rule": self.rule.code if self.rule else "",
            "reasons": self.reasons,
        }


@dataclass
class TriageResult:
    track: str
    items: list[ItemTriage]

    @property
    def track_label(self) -> str:
        return Review(self.track).label

    @property
    def is_administrative(self) -> bool:
        return self.track == Review.ADMINISTRATIVE

    @property
    def summary(self) -> str:
        if not self.items:
            return "Describe the work to see which review it needs."
        if self.track == Review.NONE:
            return "This work does not appear to need a certificate of appropriateness."
        if self.track == Review.ADMINISTRATIVE:
            return (
                "This work appears eligible for administrative approval by staff, "
                "without waiting for a commission hearing."
            )
        heavy = [i for i in self.items if i.track == Review.FULL]
        if len(heavy) == len(self.items):
            return "This work needs review by the full commission at a public meeting."
        return (
            f"{len(heavy)} of {len(self.items)} items need review by the full commission, "
            "so the application goes to a public meeting."
        )

    def as_list(self) -> list[dict]:
        return [item.as_dict() for item in self.items]


def _unmet_conditions(rule: MinorWorkRule, work: ProposedWork, property_status: str | None) -> list[str]:
    unmet: list[str] = []
    if rule.actions and work.action not in rule.actions:
        allowed = ", ".join(Action(a).label.lower() for a in rule.actions)
        unmet.append(f"it covers only: {allowed}")
    if rule.elevations and work.elevation not in rule.elevations:
        allowed = " or ".join(ELEVATION_PHRASES[Elevation(e)] for e in rule.elevations)
        unmet.append(f"it covers work only {allowed}")
    if rule.property_statuses and property_status and property_status not in rule.property_statuses:
        unmet.append("it does not cover this class of property")
    if rule.requires_in_kind and not work.effectively_in_kind:
        if work.in_kind and work.materials_differ:
            unmet.append(
                f"the proposed material ({work.proposed_material}) differs from the existing "
                f"({work.existing_material}), so the work is not in kind"
            )
        else:
            unmet.append("the work must match the existing material and design (in kind)")
    if rule.requires_not_visible and work.visible_from_street:
        unmet.append("the work must not be visible from a public street")
    return unmet


def triage_item(
    work: ProposedWork,
    property_status: str | None,
    rules: Sequence[MinorWorkRule],
) -> ItemTriage:
    if work.action in ALWAYS_FULL_ACTIONS:
        noun = "Demolition" if work.action == Action.DEMOLISH else "New construction"
        return ItemTriage(
            work,
            Review.FULL,
            reasons=[f"{noun} always goes to the full commission."],
        )

    applicable = [r for r in rules if any(wt.pk == work.work_type.pk for wt in r.work_types.all())]
    satisfied: list[MinorWorkRule] = []
    near_misses: list[tuple[MinorWorkRule, list[str]]] = []
    for rule in applicable:
        unmet = _unmet_conditions(rule, work, property_status)
        if unmet:
            near_misses.append((rule, unmet))
        else:
            satisfied.append(rule)

    if satisfied:
        best = min(satisfied, key=lambda r: (TRACK_ORDER[Review(r.track)], r.order, r.code))
        verb = (
            "needs no certificate" if best.track == Review.NONE else "qualifies for administrative approval"
        )
        return ItemTriage(
            work, best.track, best, [f"{work.label.capitalize()} {verb} under {best.citation}."]
        )

    track = work.work_type.default_review
    reasons: list[str] = []
    for rule, unmet in sorted(near_misses, key=lambda x: (len(x[1]), x[0].order))[:2]:
        reasons.append(f"Not eligible for {rule.code} {rule.title}: {'; '.join(unmet)}.")
    if track == Review.FULL:
        reasons.append(f"{work.label.capitalize()} goes to the full commission.")
    elif track == Review.ADMINISTRATIVE:
        reasons.append(f"{work.work_type.name} work is reviewed administratively by staff.")
    else:
        reasons.append(f"{work.work_type.name} work is not regulated by the ordinance.")
    return ItemTriage(work, track, None, reasons)


def triage(
    works: Iterable[ProposedWork],
    property_status: str | None = None,
    rules: Sequence[MinorWorkRule] | None = None,
) -> TriageResult:
    works = list(works)
    if rules is None:
        rules = list(MinorWorkRule.objects.filter(active=True).prefetch_related("work_types"))
    items = [triage_item(w, property_status, rules) for w in works]
    track = Review.NONE.value
    for item in items:
        track = heavier(track, item.track)
    if not items:
        track = Review.FULL.value
    return TriageResult(str(track), items)
