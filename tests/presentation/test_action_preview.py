from combat_fakes import ROOT, battle, fighter, foe

from zehenya.content.loader import load
from zehenya.domain.combat import Order
from zehenya.domain.labels import Condition
from zehenya.domain.rng import Rng
from zehenya.presentation.action_preview import ActionPreview

CONTENT = load(ROOT / "data")
NAMES = {"a": "Iara", "x": "Lobo"}


def preview() -> ActionPreview:
    return ActionPreview(CONTENT.texts, CONTENT.combinations, NAMES)


def test_the_panel_shows_the_target_the_odds_and_each_tag_that_reacts() -> None:
    frozen = foe("x", (0, 3, 2), conditions=(Condition("frozen", 2),))
    fight = battle(fighter("a", (0, 1, 2), weapon="mace"), frozen, rng=Rng(1))

    lines = [line.text for line in preview().lines(fight, Order("crush", (0, 3, 2)), "a")]

    assert lines[0].startswith("com ")
    assert any(text.startswith("Lobo: Poder") for text in lines)
    assert any("%" in text for text in lines)
    reason = CONTENT.texts["combination.impact_shatters_frozen"]
    assert f"! {reason}" in lines


def test_an_order_out_of_reach_says_so_before_the_click() -> None:
    fight = battle(fighter("a", (0, 1, 2)), foe("x", (0, 15, 2)), rng=Rng(1))

    (line,) = preview().lines(fight, Order("slash", (0, 15, 2)), "a")

    assert line.text == CONTENT.texts["combat.preview.invalid"]


def test_a_spell_shows_the_power_chosen_before_rolling() -> None:
    mage = fighter("a", (0, 2, 2), schools={"elementalism": 3}, forms=frozenset({"fire"}))
    fight = battle(mage, foe("x", (0, 8, 2)), rng=Rng(1))
    order = Order("cast", (0, 8, 2), form="fire", method="po", power=3)
    (found,) = fight.preview(order, "a")
    power = sum(t.value for t in found.terms) + found.advantage + 3
    power += CONTENT.document("rules/magic")["roll_bonus"]

    lines = [line.text for line in preview().lines(fight, order, "a")]

    assert any(text.startswith(f"Lobo: Poder {power} ") for text in lines)
