"""Find past decisions that resemble a new proposal."""

from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass, field

from django.db.models import Q

from coadesk.core.search import ranked_search
from coadesk.guidelines.work import ProposedWork

from .models import ArchiveRecord


@dataclass
class Precedent:
    record: ArchiveRecord
    score: float = 0.0
    reasons: list[str] = field(default_factory=list)


def similar_decisions(
    works: Iterable[ProposedWork],
    *,
    property_id: int | None = None,
    text: str = "",
    limit: int = 5,
    exclude_application_id: int | None = None,
) -> list[Precedent]:
    works = list(works)
    type_ids = {w.work_type.pk for w in works}
    type_names = {w.work_type.pk: w.work_type.name.lower() for w in works}
    query = " ".join([w.search_text for w in works] + [text]).strip()

    base = ArchiveRecord.objects.select_related("property").prefetch_related("work_types")
    if exclude_application_id:
        base = base.exclude(application_id=exclude_application_id)

    scored: dict[int, Precedent] = {}

    def entry(record: ArchiveRecord) -> Precedent:
        if record.pk not in scored:
            scored[record.pk] = Precedent(record)
        return scored[record.pk]

    candidate_filter = Q(work_types__in=type_ids) if type_ids else Q(pk__in=[])
    if property_id:
        candidate_filter |= Q(property_id=property_id)
    for record in base.filter(candidate_filter).distinct()[:400]:
        p = entry(record)
        shared = [type_names[wt.pk] for wt in record.work_types.all() if wt.pk in type_ids]
        if shared:
            p.score += 2.0 * len(shared)
            p.reasons.append("Same kind of work: " + ", ".join(sorted(shared)))
        if property_id and record.property_id == property_id:
            p.score += 2.5
            p.reasons.append("Same property")

    if query:
        hits = ranked_search(base, query, ArchiveRecord.SEARCH_FIELDS, limit=25)
        if hits:
            top = max(h.rank for h in hits) or 1.0
            for hit in hits:
                share = hit.rank / top
                if share < 0.15:
                    continue
                p = entry(hit.obj)
                p.score += 2.0 * share
                if "Similar description" not in p.reasons:
                    p.reasons.append("Similar description")

    results = sorted(
        (p for p in scored.values() if p.score > 0),
        key=lambda p: (-p.score, -p.record.decided_on.toordinal(), p.record.pk),
    )
    return results[:limit]
