"""O Treino na luta (docs/06 §5): cada rolagem com alvo anota os Aspectos que entraram."""

from functools import cache
from pathlib import Path

from combat_fakes import battle, book, fighter, foe
from fakes import FixedRng

from zehenya.content.loader import load, starting_party
from zehenya.domain.aspects import Aspect
from zehenya.domain.characters import Character, Training
from zehenya.domain.combat import Order, Reply, fighter_from_character
from zehenya.domain.evolution import Practice
from zehenya.domain.rolls import Outcome

ROOT = Path(__file__).resolve().parents[2]


@cache
def party() -> tuple[Character, ...]:
    members, _ = starting_party(load(ROOT / "data"))
    return members


def swordsman() -> Aspect:
    return Aspect("k.sword", 6, frozenset({"strike"}), id="swordsman")


def test_a_strike_trains_the_pair_with_its_outcome() -> None:
    hero = fighter("a", (0, 0, 0), player=True)
    hero.aspects = (swordsman(), Aspect("k.angry", 2, frozenset({"strike"}), id="choleric"))
    # 10 + 10 + 8 = 28: Crítico. O alvo reage com 1 e 1; o 4 é o lugar do corte.
    fight = battle(hero, foe("x", (0, 1, 0)), rng=FixedRng(10, 10, 1, 1, 4))
    fight.begin("a")
    fight.perform(Order("slash", target=(0, 1, 0)))

    assert fight.practices == [
        Practice("a", frozenset({"swordsman", "choleric"}), Outcome.CRITICAL_SUCCESS)
    ]


def test_a_fumble_trains_with_a_critical_failure() -> None:
    hero = fighter("a", (0, 0, 0), player=True, strike=0)
    hero.aspects = (Aspect("k.weak", 1, frozenset({"strike"}), id="choleric"),)
    fight = battle(hero, foe("x", (0, 1, 0)), rng=FixedRng(1, 1))
    fight.begin("a")
    fight.perform(Order("slash", target=(0, 1, 0)))

    assert fight.practices == [Practice("a", frozenset({"choleric"}), Outcome.CRITICAL_FAILURE)]


def test_hitting_the_air_does_not_train() -> None:
    hero = fighter("a", (0, 0, 0), player=True)
    hero.aspects = (swordsman(),)
    fight = battle(hero, foe("x", (0, 9, 0)), rng=FixedRng(10, 10))
    fight.begin("a")
    fight.perform(Order("slash", target=(0, 1, 0)))

    assert fight.practices == []


def test_the_foes_do_not_train() -> None:
    hero = fighter("a", (0, 0, 0))
    fight = battle(hero, foe("x", (0, 1, 0)), rng=FixedRng(10, 10, 1, 1, 4))
    fight.begin("a")
    fight.perform(Order("slash", target=(0, 1, 0)))

    assert fight.practices == []


def test_a_reaction_trains_the_defense() -> None:
    hero = fighter("a", (0, 1, 0), player=True)
    hero.aspects = (Aspect("k.guard", 3, frozenset({"block", "dodge"}), id="shieldbearer"),)
    attacker = foe("x", (0, 0, 0))
    # O inimigo rola 8 + 8 + 6; a Reação, 12 + 12 + 3: Crítico.
    fight = battle(hero, attacker, rng=FixedRng(8, 8, 12, 12, 4), surprised="party")
    fight.begin("x")
    fight.perform(Order("slash", target=(0, 1, 0)))
    fight.respond(Reply("dodge"))

    assert fight.practices == [Practice("a", frozenset({"shieldbearer"}), Outcome.CRITICAL_SUCCESS)]


def test_an_aspect_being_learned_trains_where_it_would_help() -> None:
    hero = fighter("a", (0, 0, 0), player=True)
    hero.aspects = (swordsman(),)
    hero.learning = (Aspect("k.axe", 0, frozenset({"strike"}), id="axeman"),)
    fight = battle(hero, foe("x", (0, 1, 0)), rng=FixedRng(10, 10, 1, 1, 4))
    fight.begin("a")
    fight.perform(Order("slash", target=(0, 1, 0)))

    assert fight.practices[0].aspects == {"swordsman", "axeman"}


def test_a_spell_trains_the_school_and_the_magic_aspect() -> None:
    mage = fighter_from_character(party()[2], book(), (0, 0, 0))
    fight = battle(mage, foe("x", (0, 4, 0)), rng=FixedRng(10, 10, 1, 1, 1, 1))
    fight.begin("test_3")
    fight.perform(Order("cast", target=(0, 4, 0), form="fire", method="po", power=2))

    assert fight.practices[0].aspects == {"elementalism", "pyromancer"}


def test_the_sheet_brings_its_ids_and_what_it_is_learning() -> None:
    hero = party()[0]
    first = hero.themes[0].model_copy(
        update={"training": (Training(aspect="swordsman"), Training(aspect="axeman"))}
    )
    hero = hero.model_copy(update={"themes": (first, *hero.themes[1:])})

    warrior = fighter_from_character(hero, book(), (0, 0, 0))

    assert [a.id for a in warrior.aspects][:2] == ["swordsman", "armored"]
    assert [a.id for a in warrior.learning] == ["axeman"]
    assert all(a.level == 0 for a in warrior.learning)
