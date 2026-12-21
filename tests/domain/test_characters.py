"""Ficha e criação (docs/06 §3, §12): as regras da ficha nova e os dados de personagem."""

from functools import cache
from pathlib import Path

import pytest
from pydantic import ValidationError

from zehenya.content.loader import ContentRepository, character_rules, load, starting_party
from zehenya.domain.characters import (
    Carried,
    Character,
    Check,
    Trait,
    equip,
    give,
    hold,
    problems,
    put_in_bar,
    settle_hands,
)
from zehenya.domain.hands import Kind, item_kinds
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


def kinds() -> dict[str, Kind]:
    data = content()
    return item_kinds(data.items, data.weapons)


def test_enter_puts_the_weapon_in_the_right_hand_and_the_shield_in_the_left() -> None:
    bare = hero().model_copy(update={"items": tuple(Carried(item=c.item) for c in hero().items)})
    sword = next(i for i, c in enumerate(bare.items) if c.item == "sharp_sword")
    shield = next(i for i, c in enumerate(bare.items) if c.item == "shield")

    armed = equip(equip(bare, sword, content().items, kinds()), shield, content().items, kinds())

    assert armed.items[sword].hand == "right"
    assert armed.items[shield].hand == "left"
    assert equip(armed, sword, content().items, kinds()).items[sword].hand is None


def test_a_bow_in_hand_takes_the_shield_off() -> None:
    character = hero().model_copy(update={"items": (*hero().items, Carried(item="bow"))})
    bow = len(character.items) - 1

    archer = hold(character, bow, "right", kinds())

    assert [c.item for c in archer.items if c.hand] == ["bow"]


def test_the_bar_holds_the_potion_and_leaves_the_armor_out() -> None:
    character = hero()
    armor = next(i for i, c in enumerate(character.items) if c.item == "leather_armor")
    sword = next(i for i, c in enumerate(character.items) if c.item == "sharp_sword")

    assert put_in_bar(character, armor, 3, kinds()) == character
    moved = put_in_bar(character, sword, 3, kinds())
    assert (moved.items[sword].hand, moved.items[sword].bar) == (None, 3)


def test_an_item_stays_in_one_place() -> None:
    with pytest.raises(ValidationError):
        Carried(item="sword", hand="right", bar=0)


def test_an_old_save_puts_the_equipped_weapon_and_shield_in_the_hands() -> None:
    old = hero().model_copy(
        update={
            "items": (
                Carried(item="sharp_sword", equipped=True),
                Carried(item="leather_armor", equipped=True),
                Carried(item="shield", equipped=True),
            )
        }
    )

    settled = settle_hands(old, kinds())

    assert [(c.item, c.hand, c.equipped) for c in settled.items] == [
        ("sharp_sword", "right", False),
        ("leather_armor", None, True),
        ("shield", "left", False),
    ]


def test_giving_takes_the_item_out_of_the_hand_and_the_bar() -> None:
    first, second = hero(), hero().model_copy(update={"id": "other", "items": ()})

    giver, receiver = give(first, 0, second)

    assert first.items[0].hand == "right"
    assert receiver.items[-1] == Carried(item=first.items[0].item)
    assert len(giver.items) == len(first.items) - 1
