from typing import Any

from combat_fakes import ROOT, battle, fighter, foe
from fakes import FixedRng

from zehenya.content.loader import load
from zehenya.domain.combat import Order, Stock
from zehenya.domain.conditions import Condition
from zehenya.domain.rng import Rng
from zehenya.engine.effects import EffectPlayer
from zehenya.presentation.event_animator import EventAnimator, center_of

CONTENT = load(ROOT / "data")
LAYOUT = CONTENT.document("ui/combat")


def animator(fight: Any, rolled: list[tuple[int, ...]] | None = None) -> EventAnimator:
    effects = EffectPlayer(None)  # type: ignore[arg-type]  # só toca, não desenha aqui
    shown = rolled if rolled is not None else []
    return EventAnimator(
        fight,
        CONTENT.texts,
        CONTENT.combinations,
        {"a": "Iara", "x": "Lobo"},
        effects,
        LAYOUT["effects"],
        LAYOUT["animation"],
        lambda faces, _line: shown.append(tuple(faces)),
    )


def test_a_step_slides_by_time_and_ends_where_the_rule_says() -> None:
    fight = battle(fighter("a", (0, 2, 2)), foe("x", (0, 15, 8)), rng=Rng(1))
    shown = animator(fight)
    start = shown.shown["a"].at
    fight.begin("a")
    fight.perform(Order("move", (0, 6, 2)))
    shown.sync()

    shown.update(0.05)
    halfway = shown.shown["a"].at
    while shown.busy:
        shown.update(0.05)

    end = center_of((0, 6, 2), fight.fighters["a"].side_len)
    assert start[0] < halfway[0] < end[0]
    assert shown.shown["a"].at == end


def test_a_hit_shows_the_dice_and_the_condition_that_stays() -> None:
    fight = battle(fighter("a", (0, 2, 2)), foe("x", (0, 4, 2)), rng=FixedRng(10, 10, 1, 1, 3))
    rolled: list[tuple[int, ...]] = []
    shown = animator(fight, rolled)
    fight.begin("a")
    fight.perform(Order("slash", (0, 4, 2)))
    shown.sync()

    texts = set()
    while shown.busy:
        shown.update(0.02)
        texts |= {p.text for p in shown.popups}

    assert rolled[0] == (10, 10)
    assert any(text.endswith(CONTENT.texts["condition.cut.name"]) for text in texts)


def test_a_potion_shows_what_it_treated() -> None:
    hero = fighter("a", (0, 2, 2), conditions=(Condition("cut", 6),))
    hero.bag = [Stock("healing_potion", bar=0)]
    fight = battle(hero, foe("x", (0, 15, 8)), rng=FixedRng())
    shown = animator(fight)
    fight.begin("a")
    fight.perform(Order("use_item", item=0))
    shown.sync()

    while shown.busy:
        shown.update(0.05)

    cut = CONTENT.texts["condition.cut.name"]
    assert f"{cut} de Iara cai 4." in shown.lines
