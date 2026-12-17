import pytest

from coadesk.guidelines.constants import Review, heavier
from coadesk.guidelines.triage import triage

pytestmark = pytest.mark.django_db


def test_in_kind_window_replacement_is_administrative(work):
    result = triage(
        [
            work(
                "windows",
                "replace",
                "side",
                existing_material="wood 2/2",
                proposed_material="wood 2/2",
                in_kind=True,
            )
        ],
        "contributing",
    )
    assert result.track == Review.ADMINISTRATIVE
    assert result.items[0].rule.code == "MW-2"
    assert "MW-2" in result.items[0].reasons[0]
    assert result.is_administrative
    assert "administrative approval" in result.summary


def test_vinyl_window_replacement_needs_full_review_and_says_why(work):
    result = triage(
        [
            work(
                "windows",
                "replace",
                "front",
                existing_material="wood",
                proposed_material="vinyl",
                in_kind=True,
            )
        ],
        "contributing",
    )
    assert result.track == Review.FULL
    reasons = " ".join(result.items[0].reasons)
    assert "proposed material (vinyl) differs from the existing (wood)" in reasons
    assert "full commission" in result.summary


def test_ordinary_repair_in_kind_needs_no_certificate(work):
    result = triage([work("porches", "repair", "front", in_kind=True)], "contributing")
    assert result.track == Review.NONE
    assert "no certificate" in result.items[0].reasons[0]
    assert "does not appear to need" in result.summary


def test_paint_color_is_not_regulated(work):
    result = triage([work("painting", "alter", "whole")], "contributing")
    assert result.track == Review.NONE
    assert result.items[0].rule.code == "MW-8"


@pytest.mark.parametrize("action", ["demolish", "construct"])
def test_demolition_and_new_construction_always_go_to_commission(work, action):
    result = triage([work("windows", action, "rear", in_kind=True)], "non_contributing")
    assert result.track == Review.FULL
    assert "always goes to the full commission" in result.items[0].reasons[0]


def test_solar_out_of_view_is_administrative_but_visible_is_not(work):
    hidden = triage([work("solar", "install", "roof", visible_from_street=False)], "contributing")
    visible = triage([work("solar", "install", "roof", visible_from_street=True)], "contributing")
    assert hidden.track == Review.ADMINISTRATIVE
    assert visible.track == Review.FULL
    assert any("must not be visible" in r for r in visible.items[0].reasons)


def test_rule_elevation_limits_are_explained(work):
    result = triage([work("fences", "install", "front", visible_from_street=False)], "contributing")
    assert result.track == Review.FULL
    assert any("covers work only" in r for r in result.items[0].reasons)


def test_heaviest_item_sets_the_track(work):
    result = triage(
        [
            work("painting", "alter", "whole"),
            work("gutters", "replace", "whole"),
            work("siding", "replace", "whole", proposed_material="vinyl"),
        ],
        "contributing",
    )
    assert [i.track for i in result.items] == ["none", "administrative", "full"]
    assert result.track == Review.FULL
    assert "1 of 3 items" in result.summary
    assert result.as_list()[2]["track"] == "full"


def test_default_review_when_no_rule_applies(work):
    administrative = triage([work("storm-windows", "repair", "front")], "contributing")
    assert administrative.track == Review.ADMINISTRATIVE
    assert "reviewed administratively" in administrative.items[0].reasons[-1]


def test_empty_proposal_defaults_to_full_review():
    result = triage([], "contributing")
    assert result.track == Review.FULL
    assert result.summary.startswith("Describe the work")


def test_heavier_orders_tracks():
    assert heavier("none", "full") == "full"
    assert heavier("administrative", "none") == "administrative"
