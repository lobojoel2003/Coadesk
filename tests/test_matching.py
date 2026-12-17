from unittest import mock

import pytest

from coadesk.guidelines import llm
from coadesk.guidelines.matching import match_guidelines
from coadesk.guidelines.models import GuidelineSection

pytestmark = pytest.mark.django_db


def numbers(matches):
    return [m.section.number for m in matches]


def test_side_window_replacement_matches_window_guidelines(work):
    matches = match_guidelines(
        [
            work(
                "windows",
                "replace",
                "side",
                existing_material="wood, 2-over-2",
                proposed_material="wood, 2-over-2",
                in_kind=True,
                description="replace rotted windows on the side elevation",
            )
        ]
    )
    found = numbers(matches)
    assert "2.3" in found[:2]
    assert {"2.1", "1.2"} <= set(found)
    assert "9.1" not in found
    top = next(m for m in matches if m.section.number == "2.3")
    assert "Covers windows" in top.reasons
    assert top.primary_source == "structure"
    assert top.section.lead_figure is not None


def test_discouraged_material_is_flagged(work):
    matches = match_guidelines([work("siding", "replace", "whole", proposed_material="vinyl clapboard")])
    by_number = {m.section.number: m for m in matches}
    assert "6.2" in by_number
    assert by_number["6.2"].flags_discouraged
    assert any(r.startswith("Discourages vinyl") for r in by_number["6.2"].reasons)


def test_free_text_alone_finds_sections():
    matches = match_guidelines([], "solar panels on the roof")
    assert "12.1" in numbers(matches)
    assert matches[0].primary_source == "text"


def test_nothing_to_match_returns_nothing():
    assert match_guidelines([], "   ") == []


def test_local_model_suggestions_add_weight_and_reason(work, settings):
    settings.COADESK_LLM_URL = "http://localhost:11434/v1"
    suggestion = llm.Suggestion("4.3", "ramps belong at side entrances")
    with mock.patch.object(llm, "suggest_sections", return_value=[suggestion]) as suggest:
        matches = match_guidelines(
            [work("porches", "install", "side", description="add an accessible ramp")], use_llm=True
        )
    assert suggest.called
    ramp = next(m for m in matches if m.section.number == "4.3")
    assert "llm" in ramp.sources
    assert ramp.primary_source == "llm"
    assert any("Suggested by the local model" in r for r in ramp.reasons)


def test_local_model_failure_is_not_fatal(work, settings, caplog):
    settings.COADESK_LLM_URL = "http://localhost:11434/v1"
    with mock.patch.object(llm, "suggest_sections", side_effect=llm.LLMError("down")):
        matches = match_guidelines([work("roofing", "replace", "roof")], use_llm=True)
    assert matches
    assert "Local model suggestion failed" in caplog.text


def test_section_helpers():
    section = GuidelineSection.objects.get(number="2.3")
    assert section.citation == "2.3 Replacement windows"
    assert len(section.standards) == 4
    assert "vinyl" in section.discouraged_list
    assert section.get_absolute_url() == "/guidelines/2.3/"
    assert str(section) == section.citation
