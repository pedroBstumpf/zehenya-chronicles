"""Visão e memória (docs/14 §3 e §5). Os primeiros casos vêm do `visibility.spec.ts` do VTT."""

import json
import math
import time
from typing import Any

import numpy as np
import pytest
from movement_fakes import PROPS, ROOT, SIZE, game_map, upper

from zehenya.domain import vision
from zehenya.domain.maps import MapDef, Place, PropDef
from zehenya.domain.movement import CELL, Ground
from zehenya.domain.vision import Explored, Sight, VisionRules, visibility_polygon

ORIGIN = (5.0, 10.0)
FLOOR = Place(floor=0, at=ORIGIN)
EYE = 1.6
HEIGHT = 3.0


def wall(wall_id: str, a: tuple[float, float], b: tuple[float, float], **fields: Any) -> dict:
    return {"id": wall_id, "kind": "wall", "shape": "line", "points": [a, b], **fields}


def ground(**fields: Any) -> dict[str, Any]:
    return {"name_key": "map.test.ground", "base": {"texture": "textures/grass"}, **fields}


def strip(y0: float, y1: float) -> Ground:
    """Andar de cima com chão só na faixa de y0 a y1, de ponta a ponta."""
    solid = np.zeros((int(SIZE[1] / CELL), int(SIZE[0] / CELL)), dtype=bool)
    solid[int(y0 / CELL) : int(y1 / CELL), :] = True
    return Ground(SIZE, solid)


def sight(test_map: MapDef, *uppers: Ground, props: dict[str, PropDef] = PROPS) -> Sight:
    return Sight(test_map, props, [Ground(SIZE), *uppers], eye_height=EYE, floor_height=HEIGHT)


def sees(view: Sight, at: tuple[float, float], floor: int = 0, reach: float = 15) -> bool:
    """O ponto `at` do andar `floor` aparece na visão de quem está em ORIGIN, no térreo."""
    grid = view.visible([(FLOOR, reach)])[floor]
    return bool(grid[int(at[1] / CELL), int(at[0] / CELL)])


# No mesmo andar.


def test_empty_room_sees_all_around_up_to_the_reach() -> None:
    view = sight(game_map())

    assert sees(view, (11, 10)) and sees(view, (1, 6)) and sees(view, (5, 19))
    assert sees(view, (8.9, 10), reach=4)
    assert not sees(view, (9.6, 10), reach=4)


def test_polygon_of_an_empty_room_is_a_circle_of_the_reach() -> None:
    points = visibility_polygon(ORIGIN, 4, np.zeros((0, 4))).points()

    assert all(math.dist(ORIGIN, p) == pytest.approx(4) for p in points)


def test_a_wall_hides_what_is_behind_it() -> None:
    view = sight(game_map(floors=[ground(walls=[wall("w", (10, 0), (10, 20))])]))

    assert sees(view, (8, 10))
    assert not sees(view, (12, 10))
    assert sees(view, (1, 10))


def test_a_gap_in_the_wall_lets_the_sight_through() -> None:
    walls = [wall("a", (10, 0), (10, 9)), wall("b", (10, 11), (10, 20))]
    view = sight(game_map(floors=[ground(walls=walls)]))

    assert sees(view, (14, 10))
    assert not sees(view, (14, 16))


def test_a_round_pillar_casts_a_shadow() -> None:
    pillar = {"id": "p", "kind": "wall", "shape": "circle", "center": [8, 10], "radius": 1}
    view = sight(game_map(floors=[ground(walls=[pillar])]))

    assert not sees(view, (12, 10))
    assert sees(view, (5, 15))
    assert sees(view, (6.5, 10))


def test_closed_door_hides_and_open_door_shows() -> None:
    def door(is_open: bool) -> Sight:
        door_wall = wall("d", (10, 0), (10, 20), kind="door", open=is_open)
        return sight(game_map(floors=[ground(walls=[door_wall])]))

    assert not sees(door(False), (12, 10))
    assert sees(door(True), (12, 10))


@pytest.mark.parametrize(("kind", "hides"), [("foliage", True), ("window", False), ("low", False)])
def test_what_each_kind_of_wall_does_to_the_sight(kind: str, hides: bool) -> None:
    view = sight(game_map(floors=[ground(walls=[wall("w", (10, 0), (10, 20), kind=kind)])]))

    assert sees(view, (12, 10)) is not hides


def test_a_rock_from_the_props_hides_and_a_bush_too() -> None:
    props = {
        **PROPS,
        "bush": PropDef(id="bush", image="props/bush", size=(2, 2), wall="foliage"),
    }
    rock = ground(stamps=[{"prop": "rock", "at": [8, 10]}])
    bush = ground(props=[{"id": "b", "prop": "bush", "at": [8, 10]}])

    assert not sees(sight(game_map(floors=[rock]), props=props), (12, 10))
    assert not sees(sight(game_map(floors=[bush]), props=props), (12, 10))


# Entre andares: a linha do olho.

BRIDGE = (10.0, 5.0)  # sobre a ponte, que tem chão de y = 4 a y = 6


def from_bridge(view: Sight, at: tuple[float, float], floor: int = 0) -> bool:
    grid = view.visible([(Place(floor=1, at=BRIDGE), 15)])[floor]
    return bool(grid[int(at[1] / CELL), int(at[0] / CELL)])


def test_from_the_bridge_one_sees_the_river_but_not_right_below() -> None:
    view = sight(game_map(upper=[upper()]), strip(4, 6))

    assert from_bridge(view, (10, 12))  # a reta cruza o piso em y = 7,4: abertura
    assert from_bridge(view, (10, 9))
    assert not from_bridge(view, BRIDGE)  # logo embaixo
    assert not from_bridge(view, (10, 6.5))  # a reta cruza o piso em y = 5,5: tábua


def test_walls_down_there_still_hide() -> None:
    floors = [ground(walls=[wall("w", (0, 10), (20, 10))]), upper()]
    view = sight(game_map(floors=floors), strip(4, 6))

    assert from_bridge(view, (10, 9))
    assert not from_bridge(view, (10, 12))


def test_a_wall_up_here_hides_the_hole_it_stands_before() -> None:
    railing = upper(walls=[wall("r", (0, 6.2), (20, 6.2))])
    view = sight(game_map(upper=[railing]), strip(4, 6))

    assert not from_bridge(view, (10, 12))


def test_a_floor_without_holes_hides_everything_below() -> None:
    view = sight(game_map(upper=[upper()]), Ground(SIZE))

    assert not from_bridge(view, (10, 12))


def test_two_floors_down_the_line_crosses_both_holes() -> None:
    view = sight(game_map(upper=[upper(), upper()]), strip(9, 11), strip(4, 6))
    top = Place(floor=2, at=BRIDGE)

    def seen(at: tuple[float, float]) -> bool:
        grid = view.visible([(top, 15)])[0]
        return bool(grid[int(at[1] / CELL), int(at[0] / CELL)])

    assert seen((10, 18))  # cruza o andar 2 em y = 7,7 e o 1 em y = 12,9: aberturas
    assert not seen((10, 14))  # cruza o andar 1 em y = 10,4: tábua
    assert not seen((10, 7))  # cruza o andar 2 em y = 5,4: tábua


def test_whoever_is_below_does_not_reveal_the_floor_above() -> None:
    view = sight(game_map(upper=[upper()]), strip(4, 6))

    grid = view.visible([(Place(floor=0, at=(10, 12)), 15)])[1]

    assert not grid.any()


# Tokens.


def test_a_token_shows_when_any_part_of_it_is_in_sight() -> None:
    view = sight(game_map(floors=[ground(walls=[wall("w", (10, 0), (10, 10))])]))
    watcher = [(Place(floor=0, at=(5, 5)), 15.0)]
    target = Place(floor=0, at=(12, 11.5))  # o centro fica atrás da quina, a borda não

    assert view.sees(watcher, target, radius=0.7)
    assert not view.sees(watcher, target, radius=0.1)


def test_asking_again_from_the_same_cell_does_not_redo_the_polygon(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    # A luta pergunta a cada quadro quem o grupo vê: o polígono de cada célula sai uma vez.
    view = sight(game_map(floors=[ground(walls=[wall("w", (10, 0), (10, 10))])]))
    calls = []
    real = vision.visibility_polygon
    monkeypatch.setattr(vision, "visibility_polygon", lambda *a: calls.append(a) or real(*a))
    watcher = [(Place(floor=0, at=(5, 5)), 15.0)]

    for target in ((12, 11.5), (3, 3), (12, 11.5)):
        view.sees(watcher, Place(floor=0, at=target), radius=0.7)

    assert len(calls) == 1


def test_sight_between_floors_is_symmetric() -> None:
    view = sight(game_map(upper=[upper()]), strip(4, 6))
    on_bridge, below, under = (
        Place(floor=1, at=BRIDGE),
        Place(floor=0, at=(10, 12)),
        Place(floor=0, at=BRIDGE),
    )

    assert view.sees([(on_bridge, 15)], below, radius=0.7)
    assert view.sees([(below, 15)], on_bridge, radius=0.7)
    assert not view.sees([(on_bridge, 15)], under, radius=0.7)
    assert not view.sees([(under, 15)], on_bridge, radius=0.7)


# O grupo e a memória.


def test_the_party_sight_is_the_sum_of_everyone() -> None:
    view = sight(game_map(floors=[ground(walls=[wall("w", (10, 0), (10, 20))])]))
    both = view.visible([(FLOOR, 15), (Place(floor=0, at=(15, 10)), 15)])[0]

    assert both[int(10 / CELL), int(2 / CELL)] and both[int(10 / CELL), int(18 / CELL)]


def test_the_same_cells_give_back_the_same_grids() -> None:
    view = sight(game_map())
    first = view.visible([(FLOOR, 15)])

    assert view.visible([(Place(floor=0, at=(5.05, 10.05)), 15)]) is first
    assert view.visible([(Place(floor=0, at=(7, 10)), 15)]) is not first


def test_memory_keeps_what_was_seen() -> None:
    view = sight(game_map())
    explored = Explored(view.shape, floors=1)

    explored.mark(view.visible([(FLOOR, 4)]))
    explored.mark(view.visible([(Place(floor=0, at=(15, 10)), 4)]))

    seen = explored.cells[0]
    assert seen[int(10 / CELL), int(5 / CELL)] and seen[int(10 / CELL), int(15 / CELL)]
    assert not seen[int(10 / CELL), int(10 / CELL)]


def test_rules_come_from_the_data() -> None:
    raw = json.loads((ROOT / "data" / "rules" / "vision.json").read_text(encoding="utf-8"))
    rules = VisionRules.model_validate(raw)

    assert rules.sight_range == 15
    assert rules.eye_height == EYE


def test_many_walls_are_still_fast() -> None:
    # 150 tocos de parede espalhados numa grade, como colunas e móveis.
    walls = [
        wall(
            f"w{i}",
            (1 + i % 15 * 1.25, 1 + i // 15 * 1.8),
            (1.5 + i % 15 * 1.25, 1.4 + i // 15 * 1.8),
        )
        for i in range(150)
    ]
    view = sight(game_map(floors=[ground(walls=walls)]))

    start = time.perf_counter()
    for step in range(10):
        view.visible([(Place(floor=0, at=(2 + step, 10)), 15)])
    assert (time.perf_counter() - start) / 10 < 0.02


def test_memory_goes_to_text_and_back() -> None:
    view = sight(game_map())
    explored = Explored(view.shape, floors=2)
    explored.mark([view.visible([(FLOOR, 4)])[0], np.ones(view.shape, dtype=bool)])

    restored = Explored.restore(view.shape, 2, explored.dump())

    assert all((a == b).all() for a, b in zip(restored.cells, explored.cells, strict=True))


def test_memory_of_a_map_that_changed_size_starts_covered() -> None:
    explored = Explored((8, 8), floors=1)
    explored.cells[0][:] = True

    restored = Explored.restore((8, 12), 2, explored.dump())

    assert not any(cells.any() for cells in restored.cells)


def test_broken_memory_starts_covered() -> None:
    restored = Explored.restore((8, 8), 1, ["8x8:não é base64"])

    assert not restored.cells[0].any()
