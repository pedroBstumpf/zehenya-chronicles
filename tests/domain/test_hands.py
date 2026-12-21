"""Mãos e barra rápida (docs/06 §7): onde cada item fica, sem a ficha e sem a luta."""

from pathlib import Path

from zehenya.content.loader import load
from zehenya.domain.hands import Kind, Place, draw, held, item_kinds, to_bar, to_hand

EMPTY = Place()


def test_an_item_goes_to_a_hand_and_out_with_the_same_key() -> None:
    kinds: list[Kind] = ["one"]

    placed = to_hand([EMPTY], kinds, 0, "right")

    assert placed == (Place(hand="right"),)
    assert to_hand(placed, kinds, 0, "right") == (EMPTY,)


def test_what_was_in_the_hand_goes_back_to_the_backpack() -> None:
    kinds: list[Kind] = ["one", "one"]

    placed = to_hand([Place(hand="right"), EMPTY], kinds, 1, "right")

    assert placed == (EMPTY, Place(hand="right"))


def test_a_two_handed_weapon_takes_both_hands() -> None:
    kinds: list[Kind] = ["one", "shield", "two"]
    places = [Place(hand="right"), Place(hand="left"), EMPTY]

    placed = to_hand(places, kinds, 2, "left")

    assert placed == (EMPTY, EMPTY, Place(hand="left"))
    assert held(placed, kinds, "right") == 2
    assert held(placed, kinds, "left") == 2


def test_the_other_hand_takes_the_two_handed_weapon_off() -> None:
    kinds: list[Kind] = ["two", "shield"]

    placed = to_hand([Place(hand="right"), EMPTY], kinds, 1, "left")

    assert placed == (EMPTY, Place(hand="left"))


def test_only_weapons_and_shields_go_in_the_hands() -> None:
    places = [EMPTY]

    assert to_hand(places, ["quick"], 0, "left") == (EMPTY,)
    assert to_hand(places, ["none"], 0, "left") == (EMPTY,)


def test_the_bar_takes_what_is_used_fast_one_per_slot() -> None:
    kinds: list[Kind] = ["quick", "quick", "one", "none"]
    places = [Place(bar=0), EMPTY, Place(hand="right"), EMPTY]

    placed = to_bar(places, kinds, 1, 0)
    assert placed[:2] == (EMPTY, Place(bar=0))

    placed = to_bar(placed, kinds, 2, 5)
    assert placed[2] == Place(bar=5)
    assert to_bar(placed, kinds, 3, 1) == placed
    assert to_bar(placed, kinds, 1, 0)[1] == EMPTY


def test_drawing_swaps_the_weapon_in_hand_with_the_one_in_the_bar() -> None:
    kinds: list[Kind] = ["one", "shield", "one"]
    places = [Place(hand="right"), Place(hand="left"), Place(bar=3)]

    placed = draw(places, kinds, 2)

    assert placed == (Place(bar=3), Place(hand="left"), Place(hand="right"))


def test_drawing_a_weapon_uses_the_free_hand_first() -> None:
    kinds: list[Kind] = ["shield", "one"]

    placed = draw([Place(hand="right"), Place(bar=0)], kinds, 1)

    assert placed == (Place(hand="right"), Place(hand="left"))


def test_drawing_a_two_handed_weapon_frees_both_hands() -> None:
    kinds: list[Kind] = ["one", "shield", "two", "quick"]
    places = [Place(hand="right"), Place(hand="left"), Place(bar=1), Place(bar=0)]

    placed = draw(places, kinds, 2)

    # A arma da direita fica no lugar do arco; o escudo, no primeiro espaço livre.
    assert placed == (Place(bar=1), Place(bar=2), Place(hand="right"), Place(bar=0))


def test_with_a_full_bar_the_other_hand_goes_to_the_backpack() -> None:
    kinds: list[Kind] = ["one", "shield", "two", *["quick"] * 5]
    places = [Place(hand="right"), Place(hand="left"), Place(bar=0)]
    places += [Place(bar=slot) for slot in range(1, 6)]

    placed = draw(places, kinds, 2)

    assert placed[:3] == (Place(bar=0), EMPTY, Place(hand="right"))


def test_kinds_come_from_the_item_and_its_weapon() -> None:
    content = load(Path(__file__).resolve().parents[2] / "data")
    kinds = item_kinds(content.items, content.weapons)

    assert kinds["sword"] == "one"
    assert kinds["bow"] == "two"
    assert kinds["shield"] == "shield"
    assert kinds["healing_potion"] == "quick"
    assert kinds["leather_armor"] == "none"
