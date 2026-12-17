"""Import past decisions from a spreadsheet so precedent is searchable from day one.

The CSV needs a header row. Column names are matched case-insensitively and
can be remapped with ``--map field=Column``. Recognised fields:

    decided_on (required)   date of the decision, e.g. 2019-05-14 or 5/14/2019
    address (required)      street address
    summary (required)      what was proposed or approved
    outcome                 approved, approved with conditions, denied, withdrawn...
    work_types              work type slugs or names, separated by ; or ,
    conditions              conditions of approval (new lines or ; separated)
    certificate_number      the certificate number, if any
    review_kind             administrative or commission
    source_reference        where the record came from (minutes page, file number)

Work types left blank are guessed from the summary using each work type's
synonyms.
"""

from __future__ import annotations

import csv
import re
from dataclasses import dataclass, field
from datetime import date, datetime
from typing import IO

from django.db import transaction

from coadesk.guidelines.models import WorkType
from coadesk.properties.models import Property

from .models import ArchiveRecord

FIELDS = [
    "decided_on",
    "address",
    "summary",
    "outcome",
    "work_types",
    "conditions",
    "certificate_number",
    "review_kind",
    "source_reference",
]
REQUIRED = ["decided_on", "address", "summary"]
DATE_FORMATS = ["%Y-%m-%d", "%m/%d/%Y", "%m/%d/%y", "%d %B %Y", "%B %d, %Y", "%b %d, %Y", "%Y/%m/%d"]

OUTCOME_WORDS = [
    ("approved_with_conditions", ("with condition", "conditional", "approved w/", "approve w/")),
    ("denied", ("denied", "deny", "disapproved", "rejected")),
    ("withdrawn", ("withdrawn", "withdrew")),
    ("not_required", ("not required", "no coa", "no certificate")),
    ("approved", ("approved", "approve", "granted", "issued")),
]


class ImportError_(Exception):
    pass


@dataclass
class ImportResult:
    created: int = 0
    skipped: int = 0
    errors: list[str] = field(default_factory=list)


def parse_date(value: str) -> date:
    value = (value or "").strip()
    for fmt in DATE_FORMATS:
        try:
            return datetime.strptime(value, fmt).date()
        except ValueError:
            continue
    raise ImportError_(f"unrecognised date {value!r}")


def parse_outcome(value: str) -> str:
    text = (value or "").strip().lower()
    if text in ArchiveRecord.Outcome.values:
        return text
    for outcome, words in OUTCOME_WORDS:
        if any(w in text for w in words):
            return outcome
    return ArchiveRecord.Outcome.OTHER


def parse_kind(value: str) -> str:
    text = (value or "").strip().lower()
    if text.startswith("admin") or "staff" in text:
        return ArchiveRecord.ReviewKind.ADMINISTRATIVE
    if "commission" in text or "board" in text or "hearing" in text:
        return ArchiveRecord.ReviewKind.COMMISSION
    return ArchiveRecord.ReviewKind.UNKNOWN


def guess_work_types(text: str, work_types: list[WorkType]) -> list[WorkType]:
    lowered = f" {text.lower()} "
    found = []
    for wt in work_types:
        terms = [wt.name.lower(), *wt.synonym_list]
        if any(re.search(rf"\b{re.escape(term)}\b", lowered) for term in terms if term):
            found.append(wt)
    return found


def resolve_work_types(value: str, summary: str, work_types: list[WorkType]) -> list[WorkType]:
    tokens = [t.strip().lower() for t in re.split(r"[;,|]", value or "") if t.strip()]
    if not tokens:
        return guess_work_types(summary, work_types)
    by_key = {}
    for wt in work_types:
        by_key[wt.slug] = wt
        by_key[wt.name.lower()] = wt
        for synonym in wt.synonym_list:
            by_key.setdefault(synonym, wt)
    return list({by_key[t].pk: by_key[t] for t in tokens if t in by_key}.values())


def import_decisions(
    handle: IO[str], mapping: dict[str, str] | None = None, *, dry_run: bool = False
) -> ImportResult:
    reader = csv.DictReader(handle)
    if not reader.fieldnames:
        raise ImportError_("The file has no header row.")
    columns = {name.strip().lower(): name for name in reader.fieldnames}
    mapping = {k: v.strip().lower() for k, v in (mapping or {}).items()}
    resolved = {}
    for fname in FIELDS:
        column = mapping.get(fname, fname)
        if column in columns:
            resolved[fname] = columns[column]
    missing = [f for f in REQUIRED if f not in resolved]
    if missing:
        raise ImportError_(f"Missing required column(s): {', '.join(missing)}. Use --map field=Column.")

    work_types = list(WorkType.objects.all())
    properties = {p.address.lower(): p for p in Property.objects.all()}
    result = ImportResult()
    with transaction.atomic():
        for line_no, row in enumerate(reader, start=2):

            def get(name, row=row):
                return (row.get(resolved[name]) or "").strip() if name in resolved else ""

            try:
                decided_on = parse_date(get("decided_on"))
                address, summary = get("address"), get("summary")
                if not address or not summary:
                    raise ImportError_("address and summary are required")
            except ImportError_ as exc:
                result.skipped += 1
                result.errors.append(f"line {line_no}: {exc}")
                continue
            certificate = get("certificate_number")
            if ArchiveRecord.objects.filter(
                decided_on=decided_on, address__iexact=address, summary=summary
            ).exists():
                result.skipped += 1
                continue
            conditions = "\n".join(c.strip() for c in re.split(r"[;\n]", get("conditions")) if c.strip())
            record = ArchiveRecord.objects.create(
                decided_on=decided_on,
                address=address,
                property=properties.get(address.lower()),
                summary=summary,
                outcome=parse_outcome(get("outcome")),
                conditions=conditions,
                certificate_number=certificate,
                review_kind=parse_kind(get("review_kind")),
                source=ArchiveRecord.Source.IMPORTED,
                source_reference=get("source_reference") or f"import line {line_no}",
            )
            record.work_types.set(resolve_work_types(get("work_types"), summary, work_types))
            result.created += 1
        if dry_run:
            transaction.set_rollback(True)
    return result
