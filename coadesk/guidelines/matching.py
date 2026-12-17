"""Match proposed work to the sections of the design guidelines that govern it.

Three signals are blended, each with a reason a person can read:

1. Structure: the section is tagged with the work type, elevation and action.
2. Words: PostgreSQL full-text search of the owner's description against the
   section text (a simpler ranking on SQLite).
3. Optionally, a local language model re-reads the shortlist and suggests the
   sections it thinks apply (see ``llm.py``).
"""

from __future__ import annotations

import logging
from collections.abc import Iterable
from dataclasses import dataclass, field

from django.db.models import Prefetch

from coadesk.core.search import ranked_search

from . import llm
from .constants import Action, Elevation
from .models import GuidelineFigure, GuidelineSection
from .work import ProposedWork, normalise_material

logger = logging.getLogger(__name__)

MIN_SCORE = 1.5
# Keep only matches within reach of the best one, so a strong structural match
# is not padded out with loosely related sections.
RELATIVE_CUTOFF = 0.45


@dataclass
class GuidelineMatch:
    section: GuidelineSection
    score: float = 0.0
    reasons: list[str] = field(default_factory=list)
    sources: set[str] = field(default_factory=set)

    def add(self, points: float, reason: str | None = None, source: str = "structure") -> None:
        self.score += points
        if reason and reason not in self.reasons:
            self.reasons.append(reason)
        if points > 0:
            self.sources.add(source)

    @property
    def primary_source(self) -> str:
        for source in ("llm", "structure", "text"):
            if source in self.sources:
                return source
        return "structure"

    @property
    def flags_discouraged(self) -> bool:
        return any(r.startswith("Discourages") for r in self.reasons)


def section_queryset():
    return GuidelineSection.objects.select_related("chapter").prefetch_related(
        "work_types",
        Prefetch("figures", queryset=GuidelineFigure.objects.order_by("order", "pk")),
    )


def _discouraged_hits(section: GuidelineSection, work: ProposedWork) -> list[str]:
    proposed = normalise_material(f"{work.proposed_material} {work.description}")
    return [term for term in section.discouraged_list if term and term in proposed]


def match_guidelines(
    works: Iterable[ProposedWork],
    extra_text: str = "",
    *,
    limit: int = 6,
    use_llm: bool = False,
) -> list[GuidelineMatch]:
    works = list(works)
    if not works and not extra_text.strip():
        return []

    sections = list(section_queryset())
    matches = {s.pk: GuidelineMatch(s) for s in sections}

    for work in works:
        for section in sections:
            match = matches[section.pk]
            type_ids = {wt.pk for wt in section.work_types.all()}
            if work.work_type.pk not in type_ids:
                continue
            match.add(3.0, f"Covers {work.work_type.name.lower()}")
            if section.elevations:
                if work.elevation in section.elevations:
                    match.add(1.0, f"Speaks to work {Elevation(work.elevation).label.lower()}")
                else:
                    match.add(-1.5)
            if section.actions:
                if work.action in section.actions:
                    match.add(1.5, f"Addresses the decision to {Action(work.action).label.lower()}")
                else:
                    match.add(-2.0)
            for term in _discouraged_hits(section, work):
                match.add(1.5, f"Discourages {term}, which this proposal mentions")

    query = " ".join([w.search_text for w in works] + [extra_text])
    hits = ranked_search(GuidelineSection.objects.all(), query, GuidelineSection.SEARCH_FIELDS, limit=12)
    if hits:
        top = max(h.rank for h in hits) or 1.0
        for hit in hits:
            share = hit.rank / top
            if share < 0.2:
                continue
            matches[hit.obj.pk].add(2.5 * share, "Matches words in the description", source="text")

    ranked = sorted(matches.values(), key=lambda m: (-m.score, m.section.number))

    if use_llm and llm.is_enabled():
        shortlist = [m for m in ranked[:15] if m.score > 0] or ranked[:15]
        description = "\n".join(f"- {w.label}: {w.description}" for w in works)
        if extra_text:
            description += f"\n{extra_text}"
        try:
            suggestions = llm.suggest_sections(description, [m.section for m in shortlist])
        except llm.LLMError as exc:
            logger.warning("Local model suggestion failed: %s", exc)
            suggestions = []
        by_number = {m.section.number: m for m in ranked}
        for suggestion in suggestions:
            match = by_number.get(suggestion.number)
            if match:
                match.add(2.0, f"Suggested by the local model: {suggestion.reason}", source="llm")
        ranked = sorted(matches.values(), key=lambda m: (-m.score, m.section.number))

    if not ranked:
        return []
    floor = max(MIN_SCORE, ranked[0].score * RELATIVE_CUTOFF)
    return [m for m in ranked if m.score >= floor][:limit]
