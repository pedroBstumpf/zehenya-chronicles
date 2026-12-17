import math

import numpy as np
import pytest

from zehenya.domain.maps import Floor, PropDef
from zehenya.domain.movement import (
    CELL,
    Ground,
    MovementRules,
    Obstacle,
    capsule,
    fall_threat,
    floor_obstacles,
    inside_box,
    move,
    on_low_wall,
    push_out,
)

RADIUS = 0.7
OPEN = Ground((20, 20))
WALL = Obstacle((10, 0), (10, 20), 0.0, "wall")  # parede vertical em x = 10


def test_walking_into_a_wall_stops_at_one_radius() -> None:
    moved = move((8, 5), (3, 0), RADIUS, [WALL], OPEN)

    assert moved.at[0] == pytest.approx(10 - RADIUS, abs=1e-3)
    assert moved.at[1] == pytest.approx(5)
    assert not moved.at_edge


def test_walking_diagonally_into_a_wall_slides_along_it() -> None:
    moved = move((9, 5), (2, 2), RADIUS, [WALL], OPEN)

    assert moved.at[0] < 10 - RADIUS + 1e-3
    assert moved.at[1] == pytest.approx(7, abs=1e-3)  # o passo ao longo da parede inteiro


def test_a_long_step_does_not_cross_a_thin_wall() -> None:
    moved = move((9, 5), (5, 0), RADIUS, [WALL], OPEN)

    assert moved.at[0] < 10


def test_window_blocks_the_step_but_foliage_and_low_walls_do_not() -> None:
    for kind, blocks in (("window", True), ("door", True), ("foliage", False), ("low", False)):
        wall = Obstacle((10, 0), (10, 20), 0.0, kind)
        moved = move((9, 5), (2, 0), RADIUS, [wall], OPEN)
        assert (moved.at[0] < 10) is blocks, kind


def test_round_wall_pushes_out_along_the_radius() -> None:
    rock = Obstacle((5, 5), (5, 5), 1.0, "wall")

    x, y = push_out((5.5, 5), RADIUS, [rock])

    assert math.dist((x, y), (5, 5)) == pytest.approx(1.0 + RADIUS, abs=1e-3)
    assert y == pytest.approx(5)


def test_the_token_stays_inside_the_map() -> None:
    moved = move((1, 1), (-5, -5), RADIUS, [], OPEN)

    assert moved.at == pytest.approx((RADIUS, RADIUS))


def bridge() -> Ground:
    """Andar de cima: só uma faixa de chão de y = 4 a y = 6."""
    solid = np.zeros((80, 80), dtype=bool)
    solid[int(4 / CELL) : int(6 / CELL), :] = True
    return Ground((20, 20), solid)


def test_nobody_falls_by_accident_the_token_stops_at_the_edge() -> None:
    moved = move((5, 5), (0, 3), RADIUS, [], bridge())

    assert 4 <= moved.at[1] < 6
    assert moved.at_edge


def test_at_the_edge_the_token_slides_along_it() -> None:
    moved = move((5, 5.9), (2, 2), RADIUS, [], bridge())

    assert moved.at[0] == pytest.approx(7, abs=1e-3)
    assert 4 <= moved.at[1] < 6
    assert not moved.at_edge


def test_ground_without_grid_is_solid_inside_the_map_only() -> None:
    assert OPEN.at((0, 0)) and OPEN.at((19.9, 19.9))
    assert not OPEN.at((20, 5)) and not OPEN.at((-0.1, 5))


def test_capsule_follows_the_long_side_and_the_rotation() -> None:
    log = capsule((5, 5), (3, 0.8), 90, "low")

    assert log.radius == pytest.approx(0.4)
    assert log.a == pytest.approx((5, 3.9))
    assert log.b == pytest.approx((5, 6.1))
    rock = capsule((5, 5), (1, 1), 30, "wall", scale=2)
    assert rock.a == pytest.approx(rock.b)
    assert rock.radius == pytest.approx(1)


def test_floor_obstacles_come_from_walls_and_props_with_wall() -> None:
    props = {
        "rock": PropDef(id="rock", image="props/rock", size=(2, 2), wall="wall"),
        "rug": PropDef(id="rug", image="props/rug", size=(2, 2)),
        "barrel": PropDef(id="barrel", image="props/barrel", size=(1, 1), wall="wall"),
    }
    floor = Floor.model_validate(
        {
            "name_key": "map.test.ground",
            "walls": [
                {"id": "w1", "kind": "wall", "shape": "line", "points": [[0, 0], [5, 0], [5, 5]]},
                {"id": "w2", "kind": "wall", "shape": "circle", "center": [9, 9], "radius": 1},
                {"id": "d1", "kind": "door", "shape": "line", "points": [[1, 1], [2, 1]]},
                {
                    "id": "d2",
                    "kind": "door",
                    "shape": "line",
                    "points": [[3, 3], [4, 3]],
                    "open": True,
                },
            ],
            "stamps": [{"prop": "rock", "at": [3, 8]}, {"prop": "rug", "at": [1, 8]}],
            "props": [{"id": "p1", "prop": "barrel", "at": [6, 6]}],
        }
    )

    found = floor_obstacles(floor, props)

    assert len(found) == 6  # 2 trechos, 1 círculo, 1 porta fechada, a pedra e o barril
    assert Obstacle((9, 9), (9, 9), 1, "wall") in found


def test_low_wall_is_noticed_while_crossing_it() -> None:
    fence = Obstacle((10, 0), (10, 20), 0.0, "low")

    assert on_low_wall((10.3, 5), RADIUS, [fence])
    assert not on_low_wall((12, 5), RADIUS, [fence])


def test_inside_box_respects_the_rotation() -> None:
    assert inside_box((5, 7), (5, 5), (2, 6), 0)
    assert not inside_box((7, 5), (5, 5), (2, 6), 0)
    assert inside_box((7, 5), (5, 5), (2, 6), 90)


def test_fall_is_a_threat_of_4_per_floor() -> None:
    assert fall_threat(1, 4) == 4
    assert fall_threat(2, 4) == 8


def test_speeds_are_given_in_squares_of_75_cm() -> None:
    rules = MovementRules.model_validate(
        {
            "walk_squares_per_second": 7,
            "run_squares_per_second": 12.5,
            "token_radius": 0.7,
            "follow_spacing": 1.6,
            "link_reach": 0.5,
            "floor_height": 3,
            "climb_speed": {"stairs": 0.6},
            "low_wall_speed": 0.5,
            "edge_push_seconds": 0.5,
            "fall_seconds": 0.8,
            "fall_power_per_floor": 4,
        }
    )

    assert rules.walk_speed == pytest.approx(5.25)
    assert rules.run_speed == pytest.approx(9.375)
