"""O cenário na luta e quem entra nela (docs/06 §1, "Tags no espaço"; docs/09, "IA")."""

from typing import Any

from combat_fakes import battle, fighter, foe
from fakes import FixedRng

from zehenya.domain.combat import Fighter, Order
from zehenya.domain.grid import CombatGrid, Scenery, Square
from zehenya.domain.labels import Condition
from zehenya.domain.rng import Rng


def block(column: int, row: int, width: int = 2, height: int = 2) -> frozenset[Square]:
    return frozenset((0, column + dx, row + dy) for dx in range(width) for dy in range(height))


def ground(*pieces: Scenery, zones: dict[Square, frozenset[str]] | None = None) -> CombatGrid:
    grid = CombatGrid.open(20, 12)
    return CombatGrid(grid.columns, grid.rows, grid.layers, zones or {}, scenery=pieces)


def grass(zone_id: str, column: int, row: int = 2) -> Scenery:
    return Scenery(zone_id, "zone", block(column, row), frozenset({"flammable"}))


def barrel(object_id: str, column: int, row: int) -> Scenery:
    return Scenery(object_id, "object", block(column, row, 1, 1), frozenset({"explosive"}))


def mage(form: str = "fire", **fields: Any) -> Fighter:
    return fighter("m", (0, 2, 2), schools={"elementalism": 2}, forms=frozenset({form}), **fields)


def kinds(fight_log: list[Any], kind: str) -> list[Any]:
    return [e for e in fight_log if e.kind == kind]


def next_round(fight: Any, *ids: str) -> None:
    for fighter_id in ids:
        fight.begin(fighter_id)
        fight.end_turn()


# --- O raio salta ---------------------------------------------------------------------


def test_lightning_jumps_from_wet_to_wet_with_half_the_power_each_time() -> None:
    wet = (Condition("wet", 1),)
    first = foe("x", (0, 8, 2), conditions=(Condition("wet", 2),))
    second = foe("y", (0, 12, 2), conditions=wet)
    third = foe("z", (0, 16, 2), conditions=wet)
    dry = foe("w", (0, 12, 6))
    # Crítico de 2 de Poder: 4, +2 do Molhado = 6 no primeiro. Salta com 3, +1 = 4 no
    # segundo; dele, com 2, +1 = 3 no terceiro. Todos tropeçam na Reação (1 e 1).
    fight = battle(
        mage("lightning"), first, second, third, dry, rng=FixedRng(10, 10, 1, 1, 1, 1, 1, 1)
    )
    fight.begin("m")

    fight.perform(Order("cast", (0, 8, 2), form="lightning", method="po", power=2))

    assert Condition("burn", 6) in first.conditions
    assert Condition("burn", 4) in second.conditions
    assert Condition("burn", 3) in third.conditions
    assert dry.conditions == ()
    assert [(e.fighter, e.value) for e in kinds(fight.log, "jump")] == [("y", 3), ("z", 2)]


def test_ending_the_turn_in_water_makes_wet() -> None:
    water = {square: frozenset({"water"}) for square in block(4, 4)}
    hero = fighter("a", (0, 4, 4))
    fight = battle(hero, foe("x", (0, 15, 8)), rng=Rng(1), grid=ground(zones=water))

    next_round(fight, "a")

    assert Condition("wet", 2) in hero.conditions


# --- O fogo passa de zona em zona -----------------------------------------------------


def test_fire_sets_the_whole_zone_burning_and_spreads_once_per_round() -> None:
    near, touching, far = grass("g1", 8), grass("g2", 10), grass("g3", 15)
    fight = battle(
        mage(), foe("x", (0, 18, 10)), rng=FixedRng(10, 10), grid=ground(near, touching, far)
    )
    fight.begin("m")

    fight.perform(Order("cast", (0, 8, 2), form="fire", method="po", power=2))
    fight.end_turn()

    assert [e.fighter for e in kinds(fight.log, "ignite")] == ["g1"]
    assert "fire" in fight.ground_tags(sorted(near.squares))
    next_round(fight, "x")
    assert [e.fighter for e in kinds(fight.log, "ignite")] == ["g1", "g2"]
    next_round(fight, "m", "x")
    assert "fire" not in fight.ground_tags(sorted(far.squares))


def test_a_zone_burns_out_and_loses_its_fuel() -> None:
    fight = battle(mage(), foe("x", (0, 18, 10)), rng=FixedRng(10, 10), grid=ground(grass("g", 8)))
    fight.begin("m")
    fight.perform(Order("cast", (0, 8, 2), form="fire", method="po", power=2))
    fight.end_turn()

    next_round(fight, "x")
    next_round(fight, "m", "x")
    next_round(fight, "m", "x")

    assert [e.fighter for e in kinds(fight.log, "burnt")] == ["g"]
    assert fight.ground_tags(sorted(block(8, 2))) == frozenset()


def test_water_puts_out_a_burning_zone() -> None:
    zone = grass("g", 8)
    fight = battle(mage(), foe("x", (0, 18, 10)), rng=FixedRng(10, 10, 10, 10), grid=ground(zone))
    fight.fighters["m"].forms = frozenset({"fire", "water"})
    fight.begin("m")
    fight.perform(Order("cast", (0, 8, 2), form="fire", method="po", power=1))

    assert fight.on_fire(fight.pieces["g"])

    fight.perform(Order("cast", (0, 8, 2), form="water", method="po", power=1))

    # A grama apaga; o fogo que a magia deixou no chão dura as rodadas dele.
    assert not fight.on_fire(fight.pieces["g"])


# --- O barril explode -----------------------------------------------------------------


def test_fire_on_a_barrel_bursts_around_it_and_sets_off_the_next_one() -> None:
    first, second = barrel("b1", 10, 4), barrel("b2", 8, 6)
    near = foe("y", (0, 12, 5))
    # Crítico na magia; a explosão é uma Ameaça de 6 sem rolar, e o soldado tropeça.
    # O último dado é o lugar do ferimento: sem lugar.
    fight = battle(mage(), near, rng=FixedRng(10, 10, 1, 1, 3), grid=ground(first, second))
    fight.begin("m")

    fight.perform(Order("cast", (0, 9, 3), form="fire", method="po", power=2))

    assert [e.fighter for e in kinds(fight.log, "burst")] == ["b1", "b2"]
    assert fight.gone == {"b1", "b2"}
    assert Condition("burn", 6) in near.conditions


def test_each_one_is_hit_once_per_action_even_by_the_burst() -> None:
    target = foe("y", (0, 9, 3))
    fight = battle(mage(), target, rng=FixedRng(10, 10, 1, 1), grid=ground(barrel("b", 10, 4)))
    fight.begin("m")

    fight.perform(Order("cast", (0, 9, 3), form="fire", method="po", power=2))

    assert [e.fighter for e in kinds(fight.log, "reaction")] == ["y"]


# --- Quem é atingido entra na luta ----------------------------------------------------


def soldier(fighter_id: str, square: Square) -> Fighter:
    return foe(fighter_id, square, joined=False, band="patrol")


def test_who_is_outside_does_not_act_and_does_not_hold_the_fight() -> None:
    wolf = foe("x", (0, 4, 2), limits={"body": 1})
    fight = battle(
        fighter("a", (0, 2, 2)), wolf, soldier("s", (0, 15, 8)), rng=FixedRng(10, 10, 1, 1, 1)
    )
    fight.begin("a")
    fight.perform(Order("slash", (0, 4, 2)))

    assert fight.winner == "party"


def test_the_one_hit_joins_against_the_attacker_with_its_band_next_round() -> None:
    hit, friend = soldier("s1", (0, 4, 2)), soldier("s2", (0, 15, 8))
    fight = battle(
        fighter("a", (0, 2, 2)), foe("x", (0, 10, 6)), hit, friend, rng=FixedRng(10, 10, 1, 1, 1)
    )
    fight.begin("a")

    fight.perform(Order("slash", (0, 4, 2)))
    fight.end_turn()

    assert (hit.joined, hit.side, friend.joined, friend.side) == (True, "foes", True, "foes")
    assert fight.choosable() == ["x"]
    assert [e.fighter for e in kinds(fight.log, "join")] == ["s1", "s2"]


def test_hit_by_an_enemy_it_joins_the_party() -> None:
    hit = soldier("s", (0, 6, 2))
    fight = battle(
        fighter("a", (0, 15, 8)), foe("x", (0, 4, 2)), hit, rng=FixedRng(10, 10, 1, 1, 1)
    )
    fight.begin("a")
    fight.end_turn()
    fight.begin("x")

    fight.perform(Order("slash", (0, 6, 2)))

    assert (hit.joined, hit.side) == (True, "party")
