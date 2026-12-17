import io
from datetime import date

import pytest
from django.core.management import CommandError, call_command

from coadesk.archive.importer import (
    ImportError_,
    import_decisions,
    parse_date,
    parse_kind,
    parse_outcome,
)
from coadesk.archive.models import ArchiveRecord
from coadesk.archive.similar import similar_decisions

pytestmark = pytest.mark.django_db

CSV = """Date,Location,What,Result,Kind,Cond,Cert
5/14/2019,41 Church Street,Replace slate roof with asphalt shingles,Denied,Commission,,
2019-06-02,99 Nowhere Lane,New picket fence in front yard,Approved w/ conditions,Staff,Max 4 ft; Paint white,COA-2019-010
not a date,1 Main Street,Something,Approved,,,
2019-07-01,,Missing address,Approved,,,
"""


def test_import_with_column_mapping():
    mapping = {
        "decided_on": "Date",
        "address": "Location",
        "summary": "What",
        "outcome": "Result",
        "review_kind": "Kind",
        "conditions": "Cond",
        "certificate_number": "Cert",
    }
    result = import_decisions(io.StringIO(CSV), mapping)
    assert result.created == 2
    assert result.skipped == 2
    assert "unrecognised date" in result.errors[0]
    roof = ArchiveRecord.objects.get(address="41 Church Street", decided_on=date(2019, 5, 14))
    assert roof.outcome == "denied"
    assert roof.review_kind == "commission"
    assert roof.property is not None
    assert set(roof.work_types.values_list("slug", flat=True)) == {"roofing"}
    fence = ArchiveRecord.objects.get(address="99 Nowhere Lane")
    assert fence.outcome == "approved_with_conditions"
    assert fence.conditions == "Max 4 ft\nPaint white"
    assert fence.review_kind == "administrative"
    assert fence.property is None

    again = import_decisions(io.StringIO(CSV), mapping)
    assert again.created == 0


def test_dry_run_saves_nothing():
    before = ArchiveRecord.objects.count()
    text = "decided_on,address,summary,work_types\n2020-01-01,8 Mill Street,Gutters,gutters;Windows\n"
    result = import_decisions(io.StringIO(text), dry_run=True)
    assert result.created == 1
    assert ArchiveRecord.objects.count() == before


def test_missing_columns_are_reported():
    with pytest.raises(ImportError_, match="Missing required"):
        import_decisions(io.StringIO("foo,bar\n1,2\n"))
    with pytest.raises(ImportError_, match="no header"):
        import_decisions(io.StringIO(""))


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        ("approved", "approved"),
        ("Approved with conditions", "approved_with_conditions"),
        ("DISAPPROVED", "denied"),
        ("withdrew", "withdrawn"),
        ("No COA needed", "not_required"),
        ("Granted", "approved"),
        ("tabled", "other"),
    ],
)
def test_parse_outcome(raw, expected):
    assert parse_outcome(raw) == expected


def test_parse_helpers():
    assert parse_date("March 3, 2021") == date(2021, 3, 3)
    assert parse_kind("board hearing") == "commission"
    assert parse_kind("") == "unknown"


def test_import_command(tmp_path):
    path = tmp_path / "decisions.csv"
    path.write_text("Date,Address,Summary\n2018-04-01,7 Water Street,Repaint trim\n")
    out = io.StringIO()
    call_command("import_decisions", str(path), "--map", "decided_on=Date", stdout=out)
    assert "Imported 1" in out.getvalue()
    with pytest.raises(CommandError):
        call_command("import_decisions", str(path), "--map", "bogus=Date")
    with pytest.raises(CommandError):
        call_command("import_decisions", str(path), "--map", "nonsense")
    with pytest.raises(CommandError):
        call_command("import_decisions", str(tmp_path / "missing.csv"))


def test_similar_decisions_prefer_same_property_and_work(work, prop):
    precedents = similar_decisions(
        [work("roofing", "replace", "roof", proposed_material="asphalt")],
        property_id=prop("9 Elm Street").pk,
        text="replace slate roof",
    )
    assert precedents[0].record.address == "9 Elm Street"
    assert "Same property" in precedents[0].reasons
    assert all(p.score > 0 for p in precedents)


def test_record_helpers():
    record = ArchiveRecord.objects.filter(outcome="denied").first()
    assert record.outcome_class == "denied"
    assert not record.is_approval
    assert record.get_absolute_url() == f"/decisions/{record.pk}/"
    assert record.address in str(record)
