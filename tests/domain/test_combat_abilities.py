"""As Habilidades na luta (docs/06 §4; docs/09, "Reação")."""

from dataclasses import replace
from functools import cache
from pathlib import Path

import pytest
from combat_fakes import battle, book, fighter, foe
from fakes import FixedRng

from zehenya.content.loader import load, starting_party
from zehenya.domain.abilities import Talent
from zehenya.domain.aspects import Aspect
from zehenya.domain.characters import AbilityPick, Character
from zehenya.domain.combat import (
    CombatError,
    Fighter,
    Order,
    Reply,
    Stock,
    fighter_from_character,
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


def talent(ability: str, aspect: str, level: int, rank: int = 1) -> Talent:
    return Talent(book().abilities[ability], aspect, level, rank)


def gifted(fighter_: Fighter, *found: Talent) -> Fighter:
    """O lutador dos testes com ids nos Aspectos (`attack`, `defense`) e as Habilidades."""
    named = tuple(replace(a, id=a.key.removeprefix("test.")) for a in fighter_.aspects)
    fighter_.aspects = named
    fighter_.talents = found
    return fighter_


def caster(fighter_id: str, *found: Talent, **fields: object) -> Fighter:
    hero = fighter(fighter_id, (0, 0, 0), player=True, **fields)  # type: ignore[arg-type]
    hero.schools = {"elementalism": 3}
    hero.forms = frozenset({"fire"})
    return gifted(hero, *found)


# --- Na ficha ----------------------------------------------------------------------------


def test_limit_abilities_raise_the_limit_of_the_fighter() -> None:
    picks = (AbilityPick(aspect="swordsman", ability="self_defense"),)
    warrior = party()[0].model_copy(update={"abilities": picks})

    fighter_ = fighter_from_character(warrior, book(), (0, 0, 0))

    assert fighter_.limits["body"] == warrior.limits["body"] + 4
    assert [t.ability.id for t in fighter_.talents] == ["self_defense"]


# --- Rapidez -----------------------------------------------------------------------------


def test_quickness_gives_an_action_only_for_its_aspect() -> None:
    hero = gifted(fighter("a", (0, 0, 0)), talent("quickness", "attack", 4))
    fight = battle(hero, foe("x", (0, 9, 0)), rng=Rng(1))
    fight.begin("a")
    assert fight.actions_left("a") == 3

    fight.perform(Order("move", (0, 1, 0)))

    assert (hero.actions, hero.quick) == (1, {"attack": 1})
    fight.undo_move()
    assert (hero.actions, hero.quick) == (2, {"attack": 1})


def test_an_action_with_the_aspect_spends_quickness_first() -> None:
    hero = gifted(fighter("a", (0, 0, 0)), talent("quickness", "attack", 4))
    fight = battle(hero, foe("x", (0, 1, 0), limits={"body": 99}), rng=Rng(3))
    fight.begin("a")

    fight.perform(Order("slash", (0, 1, 0)))

    assert (hero.actions, hero.quick) == (2, {"attack": 0})


# --- Poderoso ----------------------------------------------------------------------------


def test_powerful_counts_levels_above_and_beats_a_weaker_aspect() -> None:
    hero = gifted(fighter("a", (0, 0, 0), strike=6), talent("powerful", "attack", 6))
    fight = battle(hero, foe("x", (0, 1, 0), strike=5, defense=4), rng=Rng(1))

    terms = fight.preview(Order("slash", (0, 1, 0)), "a")[0].terms

    # 6 + 1 = 7, dois acima do 5 do outro lado: +1 e +4.
    assert Term("ability", "ability.powerful.name", 5) in terms


def test_powerful_never_takes_power_away() -> None:
    hero = gifted(fighter("a", (0, 0, 0), strike=3), talent("powerful", "attack", 3))
    fight = battle(hero, foe("x", (0, 1, 0), strike=9), rng=Rng(1))

    terms = fight.preview(Order("slash", (0, 1, 0)), "a")[0].terms

    assert Term("ability", "ability.powerful.name", 1) in terms


def test_powerful_on_a_school_raises_the_cast_cap() -> None:
    hero = caster("a", talent("powerful", "elementalism", 3))
    fight = battle(hero, foe("x", (0, 9, 0)), rng=Rng(1))

    assert fight.cast_cap("a", "fire", "po") == 4


# --- Ação Surpresa -----------------------------------------------------------------------


def test_surprise_action_acts_between_the_turns_of_others_once() -> None:
    hero = gifted(fighter("a", (0, 0, 0)), talent("surprise_action", "attack", 3))
    fight = battle(hero, foe("x", (0, 9, 0)), rng=Rng(1))
    fight.begin("a")
    fight.end_turn()
    assert fight.side == "foes"

    fight.surprise("a")

    assert (fight.active, hero.actions) == ("a", 1)
    fight.end_turn()
    assert (fight.active, fight.side) == (None, "foes")
    assert fight.uses_left("a", "out_of_turn") == 0
    with pytest.raises(CombatError):
        fight.surprise("a")


def test_surprise_action_waits_for_the_turn_to_end() -> None:
    hero = gifted(fighter("a", (0, 0, 0)), talent("surprise_action", "attack", 3))
    fight = battle(hero, foe("x", (0, 9, 0)), rng=Rng(1))
    fight.begin("a")

    with pytest.raises(CombatError):
        fight.surprise("a")


# --- Maestria e Engrandecer --------------------------------------------------------------


def test_mastery_makes_magic_cheaper_but_never_free() -> None:
    hero = caster("a", talent("mastery", "elementalism", 3))
    fight = battle(hero, foe("x", (0, 9, 0)), rng=Rng(1))
    fight.begin("a")

    fight.perform(Order("cast", form="fire", method="en", power=3))
    fight.perform(Order("cast", form="fire", method="en", power=1))

    assert [e.value for e in kinds(fight.log, "drain")] == [1, 1]  # type: ignore[attr-defined]


def test_enlarge_grows_the_area_and_overloads_on_a_failure() -> None:
    hero = caster("a", talent("enlarge", "elementalism", 3))
    fight = battle(hero, foe("x", (0, 9, 0)), rng=FixedRng(1, 4))
    fight.begin("a")

    assert fight.can_enlarge("a", "fire", "po")
    assert not fight.can_enlarge("a", "fire", "en")
    assert fight.cast_area("a", "fire", "po", enlarge=True) == 4

    # 1 + 4 + 1 + 2 = 8: Falha.
    fight.perform(Order("cast", (0, 6, 0), form="fire", method="po", power=1, enlarge=True))

    assert Condition("overloaded", 3) in hero.conditions


def test_enlarge_needs_the_ability() -> None:
    hero = caster("a")
    fight = battle(hero, foe("x", (0, 9, 0)), rng=Rng(1))
    fight.begin("a")

    with pytest.raises(CombatError):
        fight.perform(Order("cast", (0, 6, 0), form="fire", method="po", power=1, enlarge=True))
    assert hero.actions == 2


# --- Precisão ----------------------------------------------------------------------------


def test_precision_ignores_reaction_power_equal_to_the_aspect_level() -> None:
    wolf = foe("x", (0, 4, 2), defense=3, weapon="bite", limits={"body": 20})
    hero = gifted(fighter("a", (0, 2, 2)), talent("precision", "attack", 6))
    # Ataque 9 + 7 + 6 = 22: 7. O lobo bloqueia 2, e a Precisão ignora 6: nada anula.
    fight = battle(hero, wolf, rng=FixedRng(9, 7, 6, 6, 1))
    fight.begin("a")

    fight.perform(Order("slash", (0, 4, 2)))

    assert wolf.conditions == (Condition("cut", 7, frozenset({"arm"})),)


def test_precision_rank_two_also_ignores_the_armor() -> None:
    wolf = foe("x", (0, 4, 2), defense=3, weapon="bite", armor=3, limits={"body": 20})
    hero = gifted(fighter("a", (0, 2, 2)), talent("precision", "attack", 1, rank=2))
    fight = battle(hero, wolf, rng=Rng(1))

    plain = fight.defense_odds(wolf, hero, True)
    bare = fight.defense_odds(wolf, hero, True, pierce=1, bare=True)

    assert "resist" in plain and "resist" not in bare


# --- Reação: Defensor, Salvaguarda, Contra-Ataque ----------------------------------------


def test_defender_delays_the_fatigue_of_reacting_with_its_aspect() -> None:
    hero = gifted(fighter("a", (0, 2, 2)), talent("defender", "defense", 4))
    plain = gifted(fighter("b", (0, 0, 0)))
    wolf = foe("x", (0, 4, 2))
    fight = battle(hero, plain, wolf, rng=Rng(1))
    hero.reactions = plain.reactions = 2

    assert fight.defense_odds(hero, wolf, True) != fight.defense_odds(plain, wolf, True)
    hero.reactions = 0
    fresh = fight.defense_odds(hero, wolf, True)
    hero.reactions = 2
    assert fight.defense_odds(hero, wolf, True) == fresh


def guarded_fight(faces: tuple[int, ...]):  # type: ignore[no-untyped-def]
    hero = fighter("a", (0, 2, 2), player=True)
    guard = gifted(fighter("b", (0, 2, 4), player=True), talent("safeguard", "defense", 4))
    wolf = foe("x", (0, 4, 2), strike=4, weapon="bite")
    fight = battle(hero, guard, wolf, rng=FixedRng(*faces))
    fight.begin("a")
    fight.end_turn()
    fight.begin("x")
    return fight, hero, guard


def test_safeguard_reacts_for_an_ally_and_takes_what_is_left() -> None:
    # Lobo: 10 + 10 + 4 = 24, Crítico: 8 e a mordida 1: Ameaça 9. O guarda bloqueia com
    # 5 + 5 + 4 = 14, Parcial: 2. Sobram 7, nele.
    fight, hero, guard = guarded_fight((10, 10, 5, 5, 4))
    fight.perform(Order("pierce", (0, 2, 2)))
    assert fight.pending is not None and fight.pending.guards == ("b",)
    assert {row.kind for row in fight.reaction_rows("b")} == {"block"}

    with pytest.raises(CombatError):
        fight.respond(Reply("dodge", guard="b"))
    fight.respond(Reply("block", guard="b"))

    assert hero.conditions == () and hero.reactions == 0
    assert guard.conditions == (Condition("puncture", 7),)
    assert (guard.guarded, guard.reactions) == (1, 1)


def test_safeguard_is_out_of_reach_far_away() -> None:
    fight, _, guard = guarded_fight((10, 10, 5, 5))
    guard.square = (0, 15, 10)

    fight.perform(Order("pierce", (0, 2, 2)))

    assert fight.pending is not None and fight.pending.guards == ()


def test_counterattack_sends_back_what_the_reaction_passes() -> None:
    hero = gifted(fighter("a", (0, 2, 2), player=True), talent("counterattack", "defense", 4))
    wolf = foe("x", (0, 4, 2), strike=4, weapon="bite", limits={"body": 20})
    # Lobo: 8 + 6 + 4 = 18, Parcial: 2, e a mordida 1: 3. Bloqueio 10 + 10 + 4 = 24,
    # Crítico: 8. Passa 5, mais metade do Nível 4: 7 voltam no lobo (o lugar deu 3).
    fight = battle(hero, wolf, rng=FixedRng(8, 6, 10, 10, 3))
    fight.begin("a")
    fight.end_turn()
    fight.begin("x")

    fight.perform(Order("pierce", (0, 2, 2)))
    fight.respond(Reply("block"))

    (counter,) = kinds(fight.log, "counter")
    assert counter.value == 7  # type: ignore[attr-defined]
    assert wolf.conditions == (Condition("puncture", 7),)


def test_without_counterattack_nothing_goes_back() -> None:
    hero = fighter("a", (0, 2, 2), player=True)
    wolf = foe("x", (0, 4, 2), strike=4, weapon="bite")
    fight = battle(hero, wolf, rng=FixedRng(8, 6, 10, 10))
    fight.begin("a")
    fight.end_turn()
    fight.begin("x")

    fight.perform(Order("pierce", (0, 2, 2)))
    fight.respond(Reply("block"))

    assert not kinds(fight.log, "counter") and wolf.conditions == ()


# --- Curador -----------------------------------------------------------------------------


def test_curer_adds_the_aspect_level_to_a_kit_that_worked() -> None:
    hero = fighter("a", (0, 0, 0))
    hero.aspects = (*hero.aspects, Aspect("medic", 4, frozenset({"treat"}), id="medic"))
    hero.talents = (talent("curer", "medic", 4),)
    hero.bag = [Stock("healer_kit", 2, bar=0)]
    ally = fighter("b", (0, 2, 0), conditions=(Condition("bruise", 6),))
    # 8 + 8 + 4 = 20: Sucesso, 4, e o Curador soma 4.
    fight = battle(hero, ally, foe("x", (0, 9, 0)), rng=FixedRng(8, 8))
    fight.begin("a")

    fight.perform(Order("use_item", target="b", item=0))

    assert ally.conditions == ()


# --- Segunda Chance ----------------------------------------------------------------------


def test_second_chance_rerolls_the_lowest_die_on_a_failure() -> None:
    hero = gifted(fighter("a", (0, 2, 2), player=True), talent("second_chance", "attack", 3))
    wolf = foe("x", (0, 4, 2), limits={"body": 99})
    # 1 + 2 + 6 = 9: Falha. Rola de novo o 1: 10 + 2 + 6 = 18, Parcial.
    fight = battle(hero, wolf, rng=FixedRng(1, 2, 10, 1, 1, 1))
    fight.begin("a")

    fight.perform(Order("slash", (0, 4, 2)))
    assert fight.pending is not None and fight.pending.kind == "reroll"
    assert fight.pending.dice == (1, 2)
    assert fight.suggest() == Reply("reroll")

    fight.respond(Reply("reroll"))

    roll = kinds(fight.log, "roll")[0]
    assert roll.dice == (10, 2)  # type: ignore[attr-defined]
    assert fight.uses_left("a", "reroll") == 0


def test_second_chance_kept_spends_nothing_and_it_never_asks_on_success() -> None:
    hero = gifted(fighter("a", (0, 2, 2), player=True), talent("second_chance", "attack", 3))
    wolf = foe("x", (0, 4, 2), limits={"body": 99})
    fight = battle(hero, wolf, rng=FixedRng(1, 2, 10, 9, 1, 1, 1))
    fight.begin("a")

    fight.perform(Order("slash", (0, 4, 2)))
    fight.respond(Reply("keep"))
    assert fight.uses_left("a", "reroll") == 1
    fight.perform(Order("slash", (0, 4, 2)))

    assert fight.pending is None or fight.pending.kind != "reroll"


def test_second_chance_rank_two_adds_four_to_the_roll() -> None:
    hero = gifted(
        fighter("a", (0, 2, 2), player=True), talent("second_chance", "attack", 6, rank=2)
    )
    wolf = foe("x", (0, 4, 2), limits={"body": 99})
    # 1 + 2 + 6 = 9; de novo, 5 + 2 + 6 + 4 = 17.
    fight = battle(hero, wolf, rng=FixedRng(1, 2, 5, 1, 1, 1))
    fight.begin("a")

    fight.perform(Order("slash", (0, 4, 2)))
    fight.respond(Reply("reroll"))

    assert kinds(fight.log, "roll")[0].detail.endswith(":17:partial")  # type: ignore[attr-defined]
