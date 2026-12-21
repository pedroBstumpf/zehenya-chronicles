"""A ficha na luta (docs/06 §2 a §4, §7): filtros, Defeitos, Background, a divisão do Poder
com as Condições dos Aspectos e as ações de Itens."""

from functools import cache
from pathlib import Path

import pytest
from combat_fakes import battle, book, fighter, foe
from fakes import FixedRng

from zehenya.content.loader import load, starting_party
from zehenya.domain.aspects import Applies, Aspect
from zehenya.domain.characters import Character
from zehenya.domain.combat import (
    CombatError,
    Help,
    Order,
    Reply,
    Stock,
    Weapon,
    fighter_from_character,
    sheet_after,
)
from zehenya.domain.labels import Condition
from zehenya.domain.rng import Rng
from zehenya.domain.rolls import Term

ROOT = Path(__file__).resolve().parents[2]


@cache
def party() -> tuple[Character, ...]:
    members, _ = starting_party(load(ROOT / "data"))
    return members


def kinds(fight_log: list[object], kind: str) -> list[object]:
    return [e for e in fight_log if getattr(e, "kind", None) == kind]


def flaw_terms(terms: tuple[Term, ...]) -> list[str]:
    return [t.key for t in terms if t.kind == "flaw"]


# --- A ficha vira lutador ----------------------------------------------------------------


def test_the_sheet_becomes_a_fighter_with_its_gear() -> None:
    warrior = fighter_from_character(party()[0], book(), (0, 0, 0))

    assert warrior.weapon == Weapon("sword", 2, "sharp_sword")
    assert warrior.armor == 1
    assert warrior.worn == {"armor", "shield"}
    assert Help("label.guard.name", 1, frozenset({"block"})) in warrior.helps
    assert warrior.tags == {"person"}
    assert ("winded", 2) in warrior.flaws
    assert [s.item for s in warrior.bag][:2] == ["sharp_sword", "leather_armor"]


def test_a_school_becomes_the_level_of_the_school() -> None:
    mage = fighter_from_character(party()[2], book(), (0, 0, 0))

    assert mage.schools == {"elementalism": 3}
    assert "aspect.elementalism.name" not in [a.key for a in mage.aspects]
    assert mage.forms == {"fire", "water", "lightning"}


def test_the_swordsman_fits_only_with_a_sword() -> None:
    warrior = fighter_from_character(party()[0], book(), (0, 0, 0))
    fight = battle(warrior, foe("x", (0, 1, 0)), rng=Rng(1))

    slash = fight.fitting(Order("slash", target=(0, 1, 0)), "test_1")
    assert slash[:2] == ["aspect.swordsman.name", "aspect.choleric.name"]
    warrior.weapons = (Weapon("spear", 1),)
    assert fight.fitting(Order("pierce", target=(0, 1, 0)), "test_1") == ["aspect.choleric.name"]


def test_the_magic_helper_reads_the_method() -> None:
    shifter = fighter("a", (0, 0, 0))
    shifter.schools = {"elementalism": 2}
    shifter.aspects = (
        Aspect("shift", 3, magic=True, filtered=book().aspects["shapeshifter"].supports),
    )
    fight = battle(shifter, foe("x", (0, 5, 0)), rng=Rng(1))

    assert fight.cast_cap("a", "fire", "en") > fight.cast_cap("a", "fire", "po")


# --- Defeitos ----------------------------------------------------------------------------


def test_a_flaw_subtracts_only_when_its_checks_hold() -> None:
    hero = fighter("a", (0, 0, 0), flaws=(("winded", 2),))
    fight = battle(hero, foe("x", (0, 1, 0)), rng=Rng(1))
    order = Order("slash", target=(0, 1, 0))

    assert flaw_terms(fight.preview(order, "a")[0].terms) == []
    hero.moved = True
    assert Term("flaw", "flaw.winded.name", -2) in fight.preview(order, "a")[0].terms


def test_flaws_read_the_target() -> None:
    hero = fighter("a", (0, 0, 0), flaws=(("beast_trauma", 2), ("intimidated", 1)))
    wolf = foe("x", (0, 1, 0), tags=frozenset({"beast"}), size=4)
    fight = battle(hero, wolf, rng=Rng(1))

    terms = fight.preview(Order("slash", target=(0, 1, 0)), "a")[0].terms

    assert flaw_terms(terms) == ["flaw.beast_trauma.name", "flaw.intimidated.name"]


def test_talking_attacks_the_mind() -> None:
    hero = fighter("a", (0, 0, 0), talk=3, flaws=(("blunt", 2),))
    fight = battle(hero, foe("x", (0, 3, 0)), rng=Rng(1))

    terms = fight.preview(Order("intimidate", target="x"), "a")[0].terms

    assert flaw_terms(terms) == ["flaw.blunt.name"]


def test_a_flaw_waiting_for_the_clock_never_weighs() -> None:
    hero = fighter("a", (0, 0, 0), flaws=(("late_sleeper", 3),))
    fight = battle(hero, foe("x", (0, 1, 0)), rng=Rng(1))

    assert flaw_terms(fight.preview(Order("slash", target=(0, 1, 0)), "a")[0].terms) == []


def test_flaws_weigh_on_reactions_against_the_attacker() -> None:
    hero = fighter("a", (0, 0, 0), defense=4, flaws=(("beast_trauma", 2),))
    wolf = foe("x", (0, 1, 0), tags=frozenset({"beast"}))
    person = foe("y", (0, 0, 3))
    fight = battle(hero, wolf, person, rng=Rng(1))

    against_wolf = fight.defense_odds(hero, wolf, True)["block"]
    against_person = fight.defense_odds(hero, person, True)["block"]

    assert against_wolf != against_person


# --- Background e itens que ajudam --------------------------------------------------------


def test_a_background_adds_two_where_it_fits() -> None:
    hero = fighter("a", (0, 0, 0), talk=3, backgrounds=("deserter",))
    soldier = foe("x", (0, 3, 0), tags=frozenset({"soldier", "person"}))
    raider = foe("y", (0, 0, 3), tags=frozenset({"person"}))
    fight = battle(hero, soldier, raider, rng=Rng(1))

    with_soldier = fight.preview(Order("intimidate", target="x"), "a")[0].terms
    with_raider = fight.preview(Order("intimidate", target="y"), "a")[0].terms

    assert Term("background", "background.deserter.name", 2) in with_soldier
    assert not [t for t in with_raider if t.kind == "background"]


def test_an_item_that_helps_adds_its_level() -> None:
    hero = fighter("a", (0, 0, 0), helps=(Help("label.guard.name", 1, frozenset({"block"})),))
    fight = battle(hero, foe("x", (0, 5, 0)), rng=Rng(1))

    terms = fight.preview(Order("defend"), "a")[0].terms

    assert Term("item", "label.guard.name", 1) in terms


# --- A divisão do Poder com os Aspectos ---------------------------------------------------


def poisoner_fight(split: str) -> tuple[list[Condition], list[Condition]]:
    hero = fighter("a", (0, 0, 0))
    poisoner = Aspect("p", 3, frozenset({"strike"}), applies=(Applies(condition="poisoned"),))
    hero.aspects = (*hero.aspects, poisoner)
    target = foe("x", (0, 1, 0), defense=0, player=True)
    # 5 + 5 + Poder 9 = 19: Sucesso, Poder final 9 + 1 da espada. O 4 é o lugar do corte.
    fight = battle(hero, target, rng=FixedRng(5, 5, 4))
    fight.begin("a")
    fight.perform(Order("slash", target=(0, 1, 0), split=split))  # type: ignore[arg-type]
    fight.respond(Reply("resist"))
    return list(target.conditions), list(hero.conditions)


def test_an_aspect_condition_takes_half_of_the_power() -> None:
    conditions, _ = poisoner_fight("half")

    assert conditions == [Condition("cut", 5), Condition("poisoned", 5)]


def test_the_player_can_put_all_the_power_on_one_side() -> None:
    first, _ = poisoner_fight("first")
    second, _ = poisoner_fight("second")

    assert first == [Condition("cut", 10)]
    assert second == [Condition("poisoned", 10)]


def test_an_aspect_can_apply_its_condition_on_oneself() -> None:
    hero = fighter("a", (0, 0, 0))
    angry = book().aspects["choleric"]
    hero.aspects = (
        *hero.aspects,
        Aspect("c", 3, frozenset({"strike"}), applies=angry.applies),
    )
    target = foe("x", (0, 1, 0), defense=0, player=True)
    fight = battle(hero, target, rng=FixedRng(5, 5, 4))
    fight.begin("a")
    fight.perform(Order("slash", target=(0, 1, 0)))
    fight.respond(Reply("resist"))

    assert Condition("furious", 5) in hero.conditions
    assert Condition("exposed", 5) in hero.conditions
    assert target.conditions == (Condition("cut", 5),)


# --- Ações de Itens -----------------------------------------------------------------------


def test_a_potion_treats_without_rolling_and_is_spent() -> None:
    hero = fighter("a", (0, 0, 0), conditions=(Condition("cut", 6),))
    hero.bag = [Stock("healing_potion")]
    fight = battle(hero, foe("x", (0, 9, 0)), rng=FixedRng())
    fight.begin("a")

    fight.perform(Order("use_item", item=0))

    assert hero.conditions == (Condition("cut", 2),)
    assert hero.bag == []
    assert kinds(fight.log, "treat")


def test_a_kit_rolls_to_treat_an_ally_and_spends_a_use() -> None:
    hero = fighter("a", (0, 0, 0))
    hero.aspects = (*hero.aspects, Aspect("medic", 4, frozenset({"treat"})))
    hero.bag = [Stock("healer_kit", 2)]
    ally = fighter("b", (0, 2, 0), conditions=(Condition("bruise", 6),))
    fight = battle(hero, ally, foe("x", (0, 9, 0)), rng=FixedRng(8, 8))
    fight.begin("a")

    fight.perform(Order("use_item", target="b", item=0))

    assert ally.conditions == (Condition("bruise", 2),)
    assert hero.bag == [Stock("healer_kit", 1)]


def test_nothing_to_treat_does_not_spend_the_action() -> None:
    hero = fighter("a", (0, 0, 0))
    hero.bag = [Stock("healing_potion")]
    fight = battle(hero, foe("x", (0, 9, 0)), rng=FixedRng())
    fight.begin("a")

    with pytest.raises(CombatError):
        fight.perform(Order("use_item", item=0))
    assert hero.actions == 2


def test_a_thrown_stone_hits_and_is_spent_but_the_knife_returns() -> None:
    hero = fighter("a", (0, 0, 0))
    hero.bag = [Stock("stone"), Stock("throwing_knife")]
    target = foe("x", (0, 5, 0), defense=0, player=True)
    # 5 + 5 + Poder 6 = 16: Parcial, 3. O 4 é o lugar do ferimento.
    fight = battle(hero, target, rng=FixedRng(5, 5, 4, 5, 5, 4))
    fight.begin("a")

    fight.perform(Order("throw", target=(0, 5, 0), item=0))
    fight.respond(Reply("resist"))
    fight.perform(Order("throw", target=(0, 5, 0), item=0))
    fight.respond(Reply("resist"))

    assert Condition("bruise", 3) in target.conditions
    assert [s.item for s in hero.bag] == ["throwing_knife"]


def test_a_trap_springs_on_the_other_side_with_minus_two_on_the_reaction() -> None:
    hero = fighter("a", (0, 0, 0))
    hero.aspects = (*hero.aspects, Aspect("trapper", 4, frozenset({"create"})))
    hero.bag = [Stock("snare")]
    target = foe("x", (0, 6, 0), player=True)
    # 8 + 8 + Poder 4 = 20: Sucesso, a armadilha fica com 4.
    fight = battle(hero, target, rng=FixedRng(8, 8))
    fight.begin("a")
    fight.perform(Order("set_trap", target=(0, 2, 0), item=0))
    fight.end_turn()
    assert fight.traps and hero.bag == []

    fight.begin("x")
    fight.perform(Order("move", target=(0, 2, 0)))

    assert fight.pending is not None
    assert fight.pending.penalty == -2
    fight.respond(Reply("resist"))
    assert Condition("stuck", 4) in target.conditions
    assert not fight.traps
    assert kinds(fight.log, "spring")


def test_stealing_takes_silver_from_a_person_once() -> None:
    hero = fighter("a", (0, 0, 0))
    hero.aspects = (*hero.aspects, Aspect("burglar", 4, frozenset({"hide"})))
    person = foe("x", (0, 1, 0), tags=frozenset({"person"}))
    wolf = foe("w", (0, 0, 1), tags=frozenset({"beast"}))
    fight = battle(hero, person, wolf, rng=FixedRng(8, 8))
    fight.begin("a")

    fight.perform(Order("steal", target="x"))

    assert fight.silver == 40
    with pytest.raises(CombatError):
        fight.perform(Order("steal", target="x"))
    with pytest.raises(CombatError):
        fight.perform(Order("steal", target="w"))


def test_the_preview_refuses_what_the_action_would_refuse() -> None:
    hero = fighter("a", (0, 0, 0))
    hero.bag = [Stock("healer_kit", 2), Stock("snare")]
    wolf = foe("w", (0, 1, 0), tags=frozenset({"beast"}))
    fight = battle(hero, wolf, rng=FixedRng())

    for order in (
        Order("steal", target="w"),
        Order("use_item", item=0),
        Order("set_trap", target=(0, 7, 0), item=1),
    ):
        with pytest.raises(CombatError):
            fight.preview(order, "a")
    assert fight.preview(Order("set_trap", target=(0, 0, 2), item=1), "a")


# --- Depois da luta -----------------------------------------------------------------------


def test_after_the_fight_wounds_stay_and_passing_conditions_go() -> None:
    sheet = party()[0]
    warrior = fighter_from_character(sheet, book(), (0, 0, 0))
    warrior.conditions = (Condition("cut", 3), Condition("distracted", 2))
    warrior.bag = [s for s in warrior.bag if s.item != "healing_potion"]

    after = sheet_after(sheet, warrior, book())

    assert [c.condition() for c in after.conditions] == [Condition("cut", 3)]
    assert "healing_potion" not in [c.item for c in after.items]
    assert next(c for c in after.items if c.item == "sharp_sword").equipped


def test_who_fell_gets_up_with_one_left_until_the_death_roll() -> None:
    sheet = party()[0]
    warrior = fighter_from_character(sheet, book(), (0, 0, 0))
    warrior.conditions = (Condition("cut", 7), Condition("bruise", 5))
    warrior.out, warrior.out_limit = "down", "body"

    after = sheet_after(sheet, warrior, book())

    assert [c.condition() for c in after.conditions] == [
        Condition("cut", 7),
        Condition("bruise", 4),
    ]
