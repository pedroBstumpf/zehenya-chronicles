"""Morte, Cicatrizes, Luto, Herança e o PE na luta (docs/06 §5, §15)."""

from functools import cache
from pathlib import Path

import pytest
from combat_fakes import battle, fighter, foe, full_book
from fakes import FixedRng

from zehenya.content.loader import (
    ContentRepository,
    death_rules,
    evolution_book,
    load,
    starting_party,
)
from zehenya.domain.characters import Bond, Character, Lasting, Trait
from zehenya.domain.combat import Battle, CombatError, Fighter, Order, Reply
from zehenya.domain.death import (
    DeathError,
    DeathRules,
    Heritage,
    death_roll,
    fate_of,
    heritages,
    inherit,
    leave,
    scar_options,
    take_scar,
)
from zehenya.domain.evolution import EvolutionRules, reducible_flaws, spend_on_flaw
from zehenya.domain.grid import CombatGrid
from zehenya.domain.maps import Place
from zehenya.domain.rng import Rng
from zehenya.domain.state import GameState, Location, Spot

ROOT = Path(__file__).resolve().parents[2]


@cache
def content() -> ContentRepository:
    return load(ROOT / "data")


def rules() -> DeathRules:
    return death_rules(content())


def party() -> tuple[Character, ...]:
    members, _ = starting_party(content())
    return members


def max_points() -> int:
    return EvolutionRules.model_validate(content().document("rules/evolution")).max_story_points


# --- Rolagem de Morte ----------------------------------------------------------------


@pytest.mark.parametrize(
    ("faces", "fate"),
    [((1, 1, 1), "death"), ((1, 3, 4), "death"), ((1, 5, 3), "thread"), ((5, 3, 4), "near")],
)
def test_the_death_roll_reads_the_luck(faces: tuple[int, ...], fate: str) -> None:
    roll = death_roll(FixedRng(*faces), rules())
    assert roll.dice == faces and roll.fate == fate


def test_gentle_mortality_turns_death_into_by_a_thread() -> None:
    assert fate_of(-6, rules(), "gentle") == "thread"
    assert fate_of(-6, rules(), "merciless") == "death"


# --- Cicatrizes ----------------------------------------------------------------------


def test_the_scars_come_from_the_limit_and_prefer_the_blow() -> None:
    hero = party()[0]
    found = scar_options(hero, "body", frozenset({"leg"}), content().scars, rules(), Rng(3))

    assert len(found) == rules().choices
    assert all(scar.limit == "body" for scar in found)
    assert all(not scar.tags or "leg" in scar.tags for scar in found)


def test_a_scar_already_taken_is_not_drawn_again() -> None:
    hero = party()[0].model_copy(update={"marks": (Trait(id="limping", level=2),)})
    for seed in range(10):
        found = scar_options(hero, "body", frozenset(), content().scars, rules(), Rng(seed))
        assert "limping" not in {scar.id for scar in found}


def test_a_scar_brings_the_mark_a_stronger_limit_and_a_story_point() -> None:
    hero = party()[0].model_copy(update={"story_points": 0})
    scar = content().scars["limping"]

    marked = take_scar(hero, scar, rules(), max_points())

    assert marked.marks == (Trait(id="limping", level=rules().scar_level),)
    assert marked.limits["body"] == hero.limits["body"] + rules().scar_limit
    assert marked.story_points == 1
    assert Trait(id="limping", level=2) in marked.flaws()  # a marca pesa como Defeito


def test_the_grave_scar_is_level_six_and_the_point_over_the_maximum_is_lost() -> None:
    hero = party()[0].model_copy(update={"story_points": max_points()})
    scar = content().scars["mana_void"]

    marked = take_scar(hero, scar, rules(), max_points(), grave=True)

    assert marked.marks[0].level == rules().grave_level
    assert marked.story_points == max_points()
    with pytest.raises(DeathError):
        take_scar(marked, scar, rules(), max_points())


def test_a_story_point_lowers_a_mark_too() -> None:
    hero = party()[0].model_copy(
        update={"marks": (Trait(id="limping", level=6),), "story_points": 1}
    )
    index = reducible_flaws(hero).index(Trait(id="limping", level=6))
    lowered = spend_on_flaw(hero, index, evolution_book(content()))

    assert lowered.marks == (Trait(id="limping", level=4),)


# --- Quem fica -----------------------------------------------------------------------


def test_who_had_a_bond_mourns_the_dead_and_the_order_stays() -> None:
    hero, second, third = party()
    hero = hero.model_copy(update={"bonds": (Bond(id=second.id, level=3),)})
    third = third.model_copy(update={"bonds": (Bond(id=second.id, level=-2),)})

    left = leave((hero, second, third), second, rules(), dead=True)

    assert [m.id for m in left] == [hero.id, third.id]
    assert left[0].conditions == (Lasting(definition="mourning", level=3),)
    assert left[1].conditions == ()  # Laço negativo: sem Luto


def test_mourning_keeps_the_larger_level_and_retiring_leaves_no_grief() -> None:
    hero, second, _ = party()
    grieving = hero.model_copy(
        update={
            "bonds": (Bond(id=second.id, level=2),),
            "conditions": (Lasting(definition="mourning", level=4),),
        }
    )
    assert leave((grieving, second), second, rules(), dead=True)[0].conditions == (
        Lasting(definition="mourning", level=4),
    )
    assert leave((grieving, second), second, rules(), dead=False)[0] == grieving


def test_the_heir_receives_an_aspect_and_a_flaw_of_the_dead() -> None:
    dead, heir, _ = party()
    pairs = heritages(dead, heir, content().aspects, rules(), Rng(5))
    mine = {t.id for t in heir.aspects()}

    assert 1 <= len(pairs) <= rules().choices
    assert all(p.aspect not in mine for p in pairs)
    assert all(content().aspects[p.aspect].school is None for p in pairs)

    pair = pairs[0]
    heir_after = inherit(heir, pair, rules())
    fewest = min(len(t.aspects) for t in heir.themes)
    assert Trait(id=pair.aspect, level=1) in heir_after.aspects()
    assert any(len(t.aspects) == fewest + 1 for t in heir_after.themes)
    assert heir_after.marks == (Trait(id=pair.flaw, level=rules().heritage_flaw_level),)
    with pytest.raises(DeathError):
        inherit(heir_after, Heritage(pair.aspect, pair.flaw), rules())


def test_who_leaves_the_party_leaves_the_place_and_the_lead() -> None:
    hero, second, third = party()
    here = Place(floor=0, at=(1, 1))
    location = Location(
        map="sandbox",
        leader=hero.id,
        members=tuple(Spot(id=m.id, place=here) for m in (hero, second, third)),
    )
    state = GameState(party=(hero, second, third), location=location)

    after = state.with_party((second, third))

    assert after.location is not None
    assert after.location.leader == second.id
    assert [s.id for s in after.location.members] == [second.id, third.id]


# --- Na luta -------------------------------------------------------------------------


def full_battle(*fighters: Fighter, rng: Rng, **options: object) -> Battle:
    return Battle(fighters, CombatGrid.open(20, 12), full_book(), rng, **options)  # type: ignore[arg-type]


def test_reaching_zero_rolls_death_and_the_fall_is_kept_for_after_the_fight() -> None:
    hero = fighter("a", (0, 2, 2), player=True)
    wolf = foe("x", (0, 10, 2))
    fight = full_battle(hero, wolf, rng=FixedRng(5, 6, 5))

    fight._afflict(hero, "cut", 20)

    assert hero.out == "down" and hero.out_limit == "body"
    assert hero.death is not None and hero.death.fate == "near"
    assert "wound" in hero.blow
    death = next(e for e in fight.log if e.kind == "death")
    assert (death.value, death.detail, death.dice) == (6, "near", (5, 6, 5))


def test_a_foe_that_rolls_well_flees_and_gentle_spares_the_party() -> None:
    hero = fighter("a", (0, 2, 2), player=True)
    wolf = foe("x", (0, 10, 2))
    fight = full_battle(hero, wolf, rng=FixedRng(6, 6, 6, 1, 1, 1), mortality="gentle")

    fight._afflict(wolf, "cut", 20)
    fight._afflict(hero, "cut", 20)

    assert wolf.out == "fled"
    assert hero.death is not None and hero.death.fate == "thread"


def test_without_the_death_rules_who_falls_only_leaves_the_fight() -> None:
    hero = fighter("a", (0, 2, 2), player=True)
    fight = battle(hero, foe("x", (0, 10, 2)), rng=FixedRng())

    fight._afflict(hero, "cut", 20)

    assert hero.out == "down" and hero.death is None


def test_a_story_point_rerolls_everything_with_five_more_on_the_final_power() -> None:
    def attack(*faces: int, points: int) -> Battle:
        hero = fighter("a", (0, 2, 2), player=True, story_points=points)
        wolf = foe("x", (0, 4, 2), limits={"body": 99})
        fight = battle(hero, wolf, rng=FixedRng(*faces))
        fight.begin("a")
        fight.perform(Order("slash", (0, 4, 2)))
        return fight

    plain = attack(10, 10, 1, 1, 1, 1, points=0)
    fight = attack(1, 2, 10, 10, 1, 1, 1, 1, points=1)
    # 1 + 2 + 6 = 9: Falha. O PE rola tudo de novo: 10 + 10 + 6 = 26, Crítico.
    assert fight.pending is not None and fight.pending.options == ("story", "keep")
    assert fight.suggest() == Reply("story")

    fight.respond(Reply("story"))

    rolls = [e for e in fight.log if e.kind == "roll"]
    plain_rolls = [e for e in plain.log if e.kind == "roll"]
    assert rolls[0].dice == (10, 10)
    assert rolls[0].value == plain_rolls[0].value + full_book().rules.story.reroll_bonus
    assert fight.fighters["a"].story_points == 0
    assert not fight.story_left("a", "reroll")


def test_a_story_point_reroll_is_once_per_scene() -> None:
    hero = fighter("a", (0, 2, 2), player=True, story_points=2)
    wolf = foe("x", (0, 4, 2), limits={"body": 99})
    fight = battle(hero, wolf, rng=FixedRng(1, 2, 1, 2, 1, 1, 1, 2))
    fight.begin("a")
    fight.perform(Order("slash", (0, 4, 2)))
    fight.respond(Reply("story"))  # de novo Falha: 1 + 2 + 6

    assert fight.pending is None or fight.pending.kind != "reroll"
    assert fight.fighters["a"].story_points == 1


def test_changing_the_world_makes_a_foe_distracted_without_an_action() -> None:
    hero = fighter("a", (0, 2, 2), player=True, story_points=1)
    wolf = foe("x", (0, 6, 2), limits={"body": 99})
    fight = battle(hero, wolf, rng=FixedRng(6, 6))
    fight.begin("a")
    power = fight.story_power("a")

    fight.tell("distracted", "x")

    # 6 + 6 + Poder: Sucesso, e o Poder final vira o Nível.
    assert [(c.definition, c.level) for c in wolf.conditions] == [("distracted", power)]
    assert fight.actions_left("a") == 2
    assert hero.story_points == 0
    with pytest.raises(CombatError):
        fight.tell("rain")  # sem PE, e já mudou o mundo nesta luta


def test_fog_covers_who_stands_in_it_and_the_escape_route_opens_an_exit() -> None:
    hero = fighter("a", (0, 2, 2), player=True, story_points=2)
    wolf = foe("x", (0, 8, 2), limits={"body": 99})
    fight = battle(hero, wolf, rng=FixedRng(6, 6))
    fight.begin("a")
    assert fight.line("a", "x") == "clear"

    fight.tell("fog", (0, 7, 1))

    assert fight.line("a", "x") == "cover"
    zone = fight.zones[0]
    assert zone.tags == frozenset({"fog"}) and zone.rounds > 0

    other = battle(fighter("b", (0, 2, 2), player=True, story_points=1), rng=FixedRng(6, 6))
    other.begin("b")
    other.tell("escape_route")
    assert (0, 2, 2) in other.exits


def test_a_label_that_waits_a_system_or_lies_out_of_reach_spends_nothing() -> None:
    hero = fighter("a", (0, 2, 2), player=True, story_points=1)
    fight = battle(hero, foe("x", (0, 6, 2)), rng=FixedRng())
    fight.begin("a")

    with pytest.raises(CombatError):
        fight.tell("darkness")
    with pytest.raises(CombatError):
        fight.tell("ready_trap", (0, 19, 11))

    assert hero.story_points == 1 and fight.story_left("a", "label")
