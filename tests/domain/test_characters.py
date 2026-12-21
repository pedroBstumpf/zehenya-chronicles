"""Ficha e criação (docs/06 §3, §12): as regras da ficha nova e os dados de personagem."""

from functools import cache
from pathlib import Path

import pytest
from pydantic import ValidationError

from zehenya.content.loader import ContentRepository, character_rules, load, starting_party
from zehenya.domain.characters import Character, Check, Trait, problems
from zehenya.domain.items import ItemDef

ROOT = Path(__file__).resolve().parents[2]


@cache
def content() -> ContentRepository:
    return load(ROOT / "data")


def check(character: Character) -> list[str]:
    data = content()
    return problems(character, character_rules(data), data.aspects, data.flaws, data.backgrounds)


def hero() -> Character:
    party, _ = starting_party(content())
    return party[0]


def with_level(character: Character, aspect: str, level: int) -> Character:
    themes = tuple(
        theme.model_copy(
            update={
                "aspects": tuple(
                    Trait(id=a.id, level=level) if a.id == aspect else a for a in theme.aspects
                )
            }
        )
        for theme in character.themes
    )
    return character.model_copy(update={"themes": themes})


def test_the_data_has_the_lists_of_the_docs() -> None:
    data = content()

    assert len(data.aspects) == 74
    assert len(data.flaws) == 30
    assert len(data.backgrounds) == 20


def test_the_starting_party_follows_the_creation_rules() -> None:
    party, silver = starting_party(content())

    assert silver > 0
    for character in party:
        assert check(character) == []


def test_no_aspect_goes_above_four_at_creation() -> None:
    found = check(with_level(hero(), "swordsman", 5))

    assert "'swordsman' passa do Nível 4" in found
    assert "usou 7 pontos de 6" in found


def test_the_points_are_those_of_the_age() -> None:
    young = hero().model_copy(update={"age": "young"})

    assert check(young) == ["usou 6 pontos de 4"]


def test_older_ages_bring_flaws() -> None:
    old = with_level(hero(), "survivor", 3).model_copy(update={"age": "old"})

    assert check(old) == ["a Idade traz 1 Defeito(s)"]
    fixed = old.model_copy(update={"age_flaws": (Trait(id="coward", level=2),)})
    assert check(fixed) == []


def test_a_voluntary_flaw_gives_its_level_in_points() -> None:
    character = with_level(hero(), "survivor", 3)
    character = character.model_copy(update={"voluntary": Trait(id="coward", level=2)})

    assert check(character) == []


def test_some_flaws_cannot_be_voluntary_and_none_above_three() -> None:
    character = with_level(hero(), "survivor", 4)
    rare = character.model_copy(update={"voluntary": Trait(id="fatalist", level=3)})
    high = character.model_copy(update={"voluntary": Trait(id="coward", level=4)})

    assert check(rare) == ["'fatalist' não serve de Defeito voluntário"]
    assert "o Defeito voluntário vai até o Nível 3" in check(high)


def test_three_different_backgrounds() -> None:
    character = hero()
    two = character.model_copy(update={"backgrounds": character.backgrounds[:2]})

    assert check(two) == ["precisa de 3 Backgrounds diferentes"]


def test_flaws_that_wait_for_the_clock_say_why() -> None:
    flaws = content().flaws

    assert flaws["late_sleeper"].waiting_key == "character.waits_clock"
    assert flaws["winded"].waiting_key is None


def test_a_check_needs_its_parameter() -> None:
    with pytest.raises(ValidationError):
        Check(type="target_beyond")
    with pytest.raises(ValidationError):
        Check(type="enemies_within", squares=6)


def test_an_item_card_boosts_and_helps_by_its_labels() -> None:
    items = content().items

    assert items["sharp_sword"].boost() == 2
    assert items["chain_armor"].boost() == 2
    assert [h.situations for h in items["shield"].helps()] == [("block",)]


def test_a_weapon_item_names_its_weapon() -> None:
    with pytest.raises(ValidationError):
        ItemDef.model_validate({"id": "x", "name_key": "k", "text_key": "t", "slot": "weapon"})
