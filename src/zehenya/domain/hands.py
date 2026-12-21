"""Mãos e barra rápida (docs/06 §7; Pedro, 21/12/2026).

Cada personagem tem duas mãos e seis espaços de uso rápido. Nas mãos, só armas e escudo;
a arma de duas mãos (`hands: 2` em `weapons.json`) ocupa as duas. Na barra, o que se usa
numa ação: poção, Kit, o que se arremessa, armadilha, e as armas que se trocam na luta.

As regras daqui não sabem se o item está numa ficha ou numa luta: recebem o lugar de cada
item (`Place`) e o tipo dele (`Kind`), e devolvem os lugares novos.
"""

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from typing import Literal

from zehenya.domain.combat_rules import WeaponDef
from zehenya.domain.items import ItemDef

Hand = Literal["left", "right"]
HANDS: tuple[Hand, ...] = ("left", "right")
BAR_SLOTS = 6
# one: arma de uma mão; two: de duas; quick: só na barra; none: nem mão, nem barra.
Kind = Literal["one", "two", "shield", "quick", "none"]
HELD: frozenset[Kind] = frozenset({"one", "two", "shield"})


@dataclass(frozen=True)
class Place:
    """Onde o item está: numa mão, num espaço da barra (0 a 5) ou só na mochila."""

    hand: Hand | None = None
    bar: int | None = None


def kind_of(item: ItemDef, weapons: Mapping[str, WeaponDef]) -> Kind:
    if item.weapon is not None:
        return "two" if weapons[item.weapon].hands == 2 else "one"
    if item.slot == "shield":
        return "shield"
    if item.treats is not None or item.throw is not None or item.trap is not None:
        return "quick"
    return "none"


def item_kinds(items: Mapping[str, ItemDef], weapons: Mapping[str, WeaponDef]) -> dict[str, Kind]:
    """O tipo de cada item, pelo id: quem chama as regras monta uma vez."""
    return {item_id: kind_of(item, weapons) for item_id, item in items.items()}


def held(places: Sequence[Place], kinds: Sequence[Kind], hand: Hand) -> int | None:
    """O item que a mão segura: o que está nela, ou a arma de duas mãos na outra."""
    for index, place in enumerate(places):
        if place.hand == hand:
            return index
    for index, place in enumerate(places):
        if place.hand is not None and kinds[index] == "two":
            return index
    return None


def to_hand(
    places: Sequence[Place], kinds: Sequence[Kind], index: int, hand: Hand
) -> tuple[Place, ...]:
    """Põe o item na mão, ou tira, se ele já está nela. O que a mão (ou as duas) segurava
    volta para a mochila. Item que não se segura fica como está."""
    found = list(places)
    if kinds[index] not in HELD:
        return tuple(found)
    if held(places, kinds, hand) == index:
        found[index] = Place()
        return tuple(found)
    targets = HANDS if kinds[index] == "two" else (hand,)
    for target in targets:
        other = held(places, kinds, target)
        if other is not None and other != index:
            found[other] = Place()
    found[index] = Place(hand=hand)
    return tuple(found)


def to_bar(
    places: Sequence[Place], kinds: Sequence[Kind], index: int, slot: int
) -> tuple[Place, ...]:
    """Põe o item no espaço da barra, ou tira, se ele já está nele. Sai da mão; o que
    estava no espaço volta para a mochila."""
    found = list(places)
    if kinds[index] == "none" or not 0 <= slot < BAR_SLOTS:
        return tuple(found)
    if places[index].bar == slot:
        found[index] = Place()
        return tuple(found)
    for other, place in enumerate(places):
        if place.bar == slot:
            found[other] = Place()
    found[index] = Place(bar=slot)
    return tuple(found)


def draw(places: Sequence[Place], kinds: Sequence[Kind], index: int) -> tuple[Place, ...]:
    """Trocar a arma na luta: o item da barra vai para a mão, e o que ela segurava fica no
    espaço dele. Se a arma de duas mãos tira também a outra mão, o item dela vai para o
    primeiro espaço livre, ou para a mochila."""
    slot, kind = places[index].bar, kinds[index]
    if slot is None or kind not in HELD:
        raise ValueError("trocar a arma pede uma arma ou escudo da barra")
    targets = HANDS[::-1] if kind == "two" else (_hand_for(places, kinds, kind),)
    displaced = list(dict.fromkeys(i for t in targets if (i := held(places, kinds, t)) is not None))
    taken = {p.bar for i, p in enumerate(places) if i != index and p.bar is not None}
    free = [s for s in range(BAR_SLOTS) if s != slot and s not in taken]
    found = list(places)
    found[index] = Place(hand=targets[0])
    for order, other in enumerate(displaced):
        if order == 0:
            found[other] = Place(bar=slot)
        else:
            found[other] = Place(bar=free.pop(0)) if free else Place()
    return tuple(found)


def _hand_for(places: Sequence[Place], kinds: Sequence[Kind], kind: Kind) -> Hand:
    """A mão que recebe: a que segura o mesmo tipo (arma com arma, escudo com escudo), ou
    a livre, ou a de costume: a direita para a arma, a esquerda para o escudo."""
    same = {"shield"} if kind == "shield" else {"one", "two"}
    order: tuple[Hand, ...] = ("left", "right") if kind == "shield" else ("right", "left")
    for hand in order:
        other = held(places, kinds, hand)
        if other is not None and kinds[other] in same:
            return hand
    for hand in order:
        if held(places, kinds, hand) is None:
            return hand
    return order[0]
