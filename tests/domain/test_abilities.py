"""Habilidades (docs/06 §4): onde cabem, as escolhas nos Níveis 3 e 6 e o que valem na luta."""

from functools import cache
from pathlib import Path

import pytest

from zehenya.content.loader import ContentRepository, character_rules, load, starting_party
from zehenya.domain.abilities import (
    AbilityError,
    add_pick,
    fatigue_index,
    fits,
    grown_area,
    options,
    owed,
    owed_by,
    pick,
    problems,
    raised_limits,
    talents,
    waiting,
)
from zehenya.domain.characters import AbilityPick, Character, Trait

ROOT = Path(__file__).resolve().parents[2]
LEVELS = (3, 6)


@cache
def content() -> ContentRepository:
    return load(ROOT / "data")


def ids(found: object) -> set[str]:
    return {a.id for a in found}  # type: ignore[attr-defined]


def warrior() -> Character:
    members, _ = starting_party(content())
    return members[0]


def with_level(character: Character, aspect: str, level: int) -> Character:
    themes = tuple(
        t.model_copy(
            update={
                "aspects": tuple(
                    Trait(id=a.id, level=level) if a.id == aspect else a for a in t.aspects
                )
            }
        )
        for t in character.themes
    )
    return character.model_copy(update={"themes": themes})


def test_the_levels_that_give_an_ability_come_from_the_data() -> None:
    assert character_rules(content()).ability_levels == LEVELS


def test_what_fits_follows_the_situations_of_the_aspect() -> None:
    data = content()
    medic, elusive = data.aspects["medic"], data.aspects["elusive"]

    assert "curer" in ids(options(medic, (), data.abilities))
    assert "curer" not in ids(options(elusive, (), data.abilities))
    assert "defender" in ids(options(elusive, (), data.abilities))
    assert {"quickness", "powerful", "surprise_action", "second_chance"} <= ids(
        options(elusive, (), data.abilities)
    )


def test_magic_abilities_fit_only_magic_aspects_and_schools() -> None:
    data = content()
    enlarge = data.abilities["enlarge"]

    assert fits(enlarge, data.aspects["elementalism"])
    assert fits(enlarge, data.aspects["pyromancer"])
    assert not fits(enlarge, data.aspects["swordsman"])


def test_an_ability_that_waits_a_system_is_shown_apart() -> None:
    data = content()
    burglar = data.aspects["burglar"]

    assert "stealthy" not in ids(options(burglar, (), data.abilities))
    assert "stealthy" in ids(waiting(burglar, data.abilities))


def test_one_ability_at_level_three_and_another_at_six() -> None:
    picks = (AbilityPick(aspect="swordsman", ability="counterattack"),)

    assert owed({"swordsman": 2}, (), LEVELS) == {}
    assert owed({"swordsman": 3}, (), LEVELS) == {"swordsman": 1}
    assert owed({"swordsman": 6}, picks, LEVELS) == {"swordsman": 1}
    assert owed({"swordsman": 5}, picks, LEVELS) == {}


def test_a_pick_is_refused_without_room_or_when_it_does_not_fit() -> None:
    data = content()
    swordsman = data.aspects["swordsman"]

    with pytest.raises(AbilityError):
        add_pick((), swordsman, 2, "counterattack", data.abilities, LEVELS)
    with pytest.raises(AbilityError):
        add_pick((), swordsman, 3, "curer", data.abilities, LEVELS)
    with pytest.raises(AbilityError):
        add_pick((), swordsman, 3, "missing", data.abilities, LEVELS)


def test_the_same_ability_again_at_six_is_rank_two() -> None:
    data = content()
    hero = with_level(warrior(), "swordsman", 6)
    hero = hero.model_copy(update={"abilities": ()})

    hero = pick(hero, "swordsman", "counterattack", data.aspects, data.abilities, LEVELS)
    hero = pick(hero, "swordsman", "counterattack", data.aspects, data.abilities, LEVELS)
    (talent,) = talents(hero.abilities, {"swordsman": 6}, data.abilities)

    assert talent.rank == 2
    assert talent.scaled == 6
    with pytest.raises(AbilityError):
        pick(hero, "swordsman", "quickness", data.aspects, data.abilities, LEVELS)


def test_problems_of_a_sheet_say_what_is_owed_and_what_does_not_fit() -> None:
    data = content()
    hero = warrior()
    assert problems(hero, data.aspects, data.abilities, LEVELS) == []

    bare = hero.model_copy(update={"abilities": ()})
    wrong = hero.model_copy(
        update={"abilities": (AbilityPick(aspect="swordsman", ability="curer"),)}
    )

    assert problems(bare, data.aspects, data.abilities, LEVELS) == [
        "'swordsman' ainda pede 1 Habilidade(s)"
    ]
    assert problems(wrong, data.aspects, data.abilities, LEVELS)[0].startswith("'curer'")
    assert owed_by(bare, LEVELS) == {"swordsman": 1}


def test_limit_abilities_add_the_aspect_level() -> None:
    data = content()
    one = talents(
        (AbilityPick(aspect="armored", ability="self_defense"),), {"armored": 4}, data.abilities
    )
    two = talents(
        (AbilityPick(aspect="armored", ability="self_defense"),) * 2,
        {"armored": 6},
        data.abilities,
    )
    limits = {"body": 12, "mind": 12, "spirit": 12}

    assert raised_limits(limits, one)["body"] == 16
    assert raised_limits(limits, two) == {"body": 24, "mind": 12, "spirit": 12}


def test_waiting_abilities_do_not_reach_the_fight() -> None:
    picks = (AbilityPick(aspect="burglar", ability="stealthy"),)

    assert talents(picks, {"burglar": 3}, content().abilities) == ()


def test_an_area_grows_one_step_at_a_time() -> None:
    assert [grown_area(1, 1), grown_area(2, 1), grown_area(4, 1)] == [2, 4, 6]
    assert grown_area(2, 2) == 6


def test_defender_delays_the_fatigue() -> None:
    assert [fatigue_index(n, 1) for n in range(4)] == [0, 1, 2, 3]
    assert [fatigue_index(n, 3) for n in range(5)] == [0, 0, 0, 1, 2]
    assert fatigue_index(10, 99) == 0
