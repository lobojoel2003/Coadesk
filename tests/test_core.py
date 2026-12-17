import io

import pytest
from django.core.management import CommandError, call_command

from coadesk import __version__
from coadesk.core import build_info
from coadesk.core.models import Commission, Sequence
from coadesk.core.search import Hit, is_postgres, python_rank, ranked_search, safe_headline, stem, tokenize
from coadesk.core.text import render
from coadesk.guidelines.models import GuidelineSection
from coadesk.properties.models import Property


def test_render_formats_and_escapes():
    html = render(
        "## Title\nIntro **bold** <script>x</script>\n\n- one\n- two\n1. first\n2. second\n> quoted\n### Sub\nplain"
    )
    assert "<h3>Title</h3>" in html
    assert "<strong>bold</strong>" in html
    assert "&lt;script&gt;" in html and "<script>" not in html
    assert "<ul>\n<li>one</li>\n<li>two</li>\n</ul>" in html
    assert "<ol>" in html and "<li>second</li>" in html
    assert "<blockquote>quoted</blockquote>" in html
    assert "<h4>Sub</h4>" in html
    assert render("") == ""


def test_tokenize_and_stem():
    assert tokenize("The Windows were replaced") == ["window", "replac"]
    assert stem("properties") == "property"
    assert stem("is") == "is"


def test_python_rank_weights_title_over_body():
    terms = tokenize("slate roof")
    assert python_rank(terms, {"A": "Slate roofs"}) > python_rank(terms, {"C": "slate roofs"})
    assert python_rank([], {"A": "x"}) == 0


def test_safe_headline_escapes_document_text():
    raw = "<b>\u27e6vinyl\u27e7</b> windows"
    assert safe_headline(raw) == "&lt;b&gt;<mark>vinyl</mark>&lt;/b&gt; windows"
    assert safe_headline("") == ""


@pytest.mark.django_db
def test_ranked_search_finds_and_ranks():
    hits = ranked_search(
        GuidelineSection.objects.all(), "slate roof", GuidelineSection.SEARCH_FIELDS, limit=5
    )
    assert hits and isinstance(hits[0], Hit)
    assert "5.2" in [h.obj.number for h in hits]
    assert ranked_search(GuidelineSection.objects.all(), "  ", GuidelineSection.SEARCH_FIELDS) == []
    assert ranked_search(GuidelineSection.objects.all(), "the of and", GuidelineSection.SEARCH_FIELDS) == []
    strict = ranked_search(
        GuidelineSection.objects.all(), "slate chimney", GuidelineSection.SEARCH_FIELDS, require_all=True
    )
    assert all("slate" in (h.obj.text + h.obj.keywords).lower() for h in strict)


@pytest.mark.django_db
def test_search_headline_on_postgres():
    if not is_postgres():
        pytest.skip("headlines need PostgreSQL")
    hits = ranked_search(
        GuidelineSection.objects.all(), "vinyl", GuidelineSection.SEARCH_FIELDS, headline_field="text"
    )
    assert any("<mark>" in h.headline for h in hits)


@pytest.mark.django_db
def test_commission_is_a_singleton():
    first = Commission.load()
    first.name = "Test Commission"
    first.save()
    again = Commission(name="Other")
    again.save()
    assert Commission.objects.count() == 1
    assert Commission.load().name == "Other"
    assert str(Commission.load()) == "Other"


@pytest.mark.django_db
def test_sequences_count_up():
    assert Sequence.next_value("demo-x") == 1
    assert Sequence.next_value("demo-x") == 2
    assert str(Sequence.objects.get(key="demo-x")) == "demo-x=2"


@pytest.mark.django_db
def test_property_slugs_are_unique_and_features_render():
    a = Property.objects.create(address="5 Test Lane")
    b = Property.objects.create(address="5 Test Lane")
    assert a.slug == "5-test-lane" and b.slug == "5-test-lane-2"
    assert a.geojson_feature()["geometry"] is None
    a.latitude, a.longitude = 42.1, -74.1
    assert a.geojson_feature()["geometry"]["type"] == "Point"
    assert a.is_historic and a.status_class == "contributing"


def test_build_info_reads_environment(monkeypatch):
    build_info.get_build_info.cache_clear()
    monkeypatch.setenv("COADESK_BUILD_NUMBER", "42")
    monkeypatch.setenv("COADESK_GIT_SHA", "abcdef1234567")
    monkeypatch.setenv("COADESK_BUILD_DATE", "2026-12-17T00:00:00Z")
    info = build_info.get_build_info()
    assert info.label == f"v{__version__} · build 42 · abcdef1"
    assert info.as_dict()["build"] == "42"
    build_info.get_build_info.cache_clear()


def test_build_info_reads_build_file(monkeypatch, tmp_path):
    build_info.get_build_info.cache_clear()
    for name in ("COADESK_BUILD_NUMBER", "COADESK_GIT_SHA", "COADESK_BUILD_DATE"):
        monkeypatch.delenv(name, raising=False)
    path = tmp_path / "BUILD.json"
    path.write_text('{"build": "7", "commit": "1234567890", "date": "2026-01-01"}')
    monkeypatch.setattr(build_info, "BUILD_FILE", path)
    assert build_info.get_build_info().build == "7"
    build_info.get_build_info.cache_clear()
    path.write_text("not json")
    assert build_info.get_build_info().build == ""
    build_info.get_build_info.cache_clear()


@pytest.mark.django_db
def test_seed_demo_refuses_to_overwrite_and_can_flush():
    with pytest.raises(CommandError, match="--flush"):
        call_command("seed_demo", stdout=io.StringIO())
    out = io.StringIO()
    call_command("seed_demo", "--flush", "--password", "a-long-demo-password", stdout=out)
    assert "Alder Falls demo loaded" in out.getvalue()
    assert "staff        / a-long-demo-password" in out.getvalue()


@pytest.mark.django_db
def test_maintenance_commands():
    out = io.StringIO()
    call_command("rebuild_search_index", stdout=out)
    assert out.getvalue()
    out = io.StringIO()
    call_command("send_inspection_reminders", "--dry-run", stdout=out)
    assert "22 Water Street" in out.getvalue()
    out = io.StringIO()
    call_command("send_inspection_reminders", stdout=out)
    assert "Sent 1 inspection reminder" in out.getvalue()


def test_main_entry_point(monkeypatch, capsys):
    from coadesk import __main__

    monkeypatch.setattr("sys.argv", ["coadesk", "check"])
    __main__.main()
    assert "no issues" in capsys.readouterr().out
