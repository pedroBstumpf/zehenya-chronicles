from typing import Any

import pytest

from zehenya.domain import map_editing as edit
from zehenya.domain.map_editing import History, Target
from zehenya.domain.maps import MapDef, Place, PropDef

PROPS = {
    "rock": PropDef(id="rock", image="props/forest/rock", size=(2, 1)),
    "barrel": PropDef(id="barrel", image="props/forest/barrel", size=(1, 1)),
}


def make_map(**floor: Any) -> MapDef:
    return MapDef.model_validate(
        {
            "id": "test",
            "size": [20, 10],
            "floors": [{"name_key": "map.test.f0", **floor}, {"name_key": "map.test.f1"}],
        }
    )


WALLS = {
    "walls": [
        {"id": "w1", "kind": "wall", "shape": "line", "points": [[1, 1], [5, 1], [5, 5]]},
        {"id": "w2", "kind": "door", "shape": "line", "points": [[10, 2], [10, 4]]},
        {"id": "w3", "kind": "wall", "shape": "circle", "center": [15, 5], "radius": 2},
    ]
}


def test_distance_to_a_segment_is_to_its_nearest_point() -> None:
    assert edit.distance_to_segment((2, 3), (0, 0), (4, 0)) == 3
    assert edit.distance_to_segment((7, 4), (0, 0), (4, 0)) == 5  # além da ponta
    assert edit.distance_to_segment((1, 1), (2, 2), (2, 2)) == pytest.approx(2**0.5)


def test_point_in_polygon_works_for_concave_shapes() -> None:
    shape = [(0, 0), (4, 0), (4, 4), (2, 1), (0, 4)]  # um "M" achatado

    assert edit.inside_polygon((1, 1), shape)
    assert not edit.inside_polygon((2, 3), shape)


def test_pick_prefers_a_handle_then_the_line() -> None:
    game_map = make_map(**WALLS)

    assert edit.pick(game_map, 0, PROPS, (5.1, 1.1), 0.3) == Target(0, "walls", 0, 1)
    assert edit.pick(game_map, 0, PROPS, (3, 1.2), 0.3) == Target(0, "walls", 0)
    assert edit.pick(game_map, 0, PROPS, (17.1, 5), 0.3) == Target(0, "walls", 2, "radius")
    assert edit.pick(game_map, 0, PROPS, (15, 3.1), 0.3) == Target(0, "walls", 2)
    assert edit.pick(game_map, 0, PROPS, (8, 8), 0.3) is None
    assert edit.pick(game_map, 1, PROPS, (3, 1), 0.3) is None  # outro andar


def test_pick_finds_objects_by_their_rotated_shape_topmost_first() -> None:
    game_map = make_map(
        stamps=[{"prop": "rock", "at": [5, 5], "rotation": 90}],
        props=[{"id": "p1", "prop": "barrel", "at": [5, 5.8]}],
        zones=[{"id": "z1", "shape": "polygon", "points": [[10, 0], [20, 0], [20, 10]]}],
        points=[{"id": "bed_1", "kind": "bed", "at": [2, 8]}],
    )

    assert edit.pick(game_map, 0, PROPS, (5, 5.9), 0.1) == Target(0, "props", 0)
    assert edit.pick(game_map, 0, PROPS, (5, 4.2), 0.1) == Target(0, "stamps", 0)  # girada
    assert edit.pick(game_map, 0, PROPS, (5.8, 5), 0.1) is None
    assert edit.pick(game_map, 0, PROPS, (18, 3), 0.1) == Target(0, "zones", 0)
    assert edit.pick(game_map, 0, PROPS, (2.1, 8), 0.3) == Target(0, "points", 0)


def test_pick_finds_link_ends_on_their_floor() -> None:
    game_map = edit.added_link(
        make_map(), "ladder", Place(floor=0, at=(3, 3)), Place(floor=1, at=(4, 3))
    )

    assert edit.pick(game_map, 0, PROPS, (3, 3), 0.3) == Target(0, "links", 0, "from")
    assert edit.pick(game_map, 1, PROPS, (4, 3), 0.3) == Target(1, "links", 0, "to")


def test_moving_a_whole_line_a_vertex_or_a_radius() -> None:
    game_map = make_map(**WALLS)

    whole = edit.moved(game_map, Target(0, "walls", 0), (1, 2))
    vertex = edit.moved(game_map, Target(0, "walls", 0, 2), (0.123, 0))
    radius = edit.moved(game_map, Target(0, "walls", 2, "radius"), (1, 0))

    assert whole.floors[0].walls[0].points == ((2, 3), (6, 3), (6, 7))
    assert vertex.floors[0].walls[0].points == ((1, 1), (5, 1), (5.12, 5))  # em centímetros
    assert radius.floors[0].walls[2].radius == 3
    assert game_map.floors[0].walls[0].points[0] == (1, 1)  # o original não muda


def test_moving_the_end_of_a_closed_line_keeps_it_closed() -> None:
    game_map = make_map(
        walls=[
            {
                "id": "w1",
                "kind": "window",
                "shape": "line",
                "points": [[0, 0], [2, 0], [2, 2], [0, 0]],
            }
        ]
    )

    moved = edit.moved(game_map, Target(0, "walls", 0, 0), (1, 1))

    assert moved.floors[0].walls[0].points == ((1, 1), (2, 0), (2, 2), (1, 1))


def test_moving_stays_inside_the_map() -> None:
    game_map = make_map(points=[{"id": "bed_1", "kind": "bed", "at": [19, 9]}])

    moved = edit.moved(game_map, Target(0, "points", 0), (5, 5))

    assert moved.floors[0].points[0].at == (20, 10)


def test_added_items_get_new_ids_by_kind() -> None:
    game_map = make_map(**WALLS)

    game_map, wall = edit.added(
        game_map, 0, "walls", {"kind": "low", "shape": "line", "points": [[0, 0], [1, 1]]}
    )
    game_map, point = edit.added(game_map, 1, "points", {"kind": "bed", "at": [1, 1]})
    game_map, other = edit.added(game_map, 0, "points", {"kind": "bed", "at": [2, 2]})
    game_map, stamp = edit.added(game_map, 0, "stamps", {"prop": "rock", "at": [3, 3]})

    assert game_map.floors[0].walls[3].id == "w4"
    assert wall == Target(0, "walls", 3)
    assert game_map.floors[1].points[0].id == "bed_1"
    assert game_map.floors[0].points[0].id == "bed_2"
    assert point == Target(1, "points", 0) and other == Target(0, "points", 0)
    assert stamp == Target(0, "stamps", 0)


def test_removed_takes_the_item_out() -> None:
    game_map = edit.removed(make_map(**WALLS), Target(0, "walls", 1))

    assert [wall.id for wall in game_map.floors[0].walls] == ["w1", "w3"]


def test_transformed_turns_scales_and_flips_fixed_assets() -> None:
    game_map = make_map(stamps=[{"prop": "rock", "at": [5, 5], "rotation": 350}])

    turned = edit.transformed(game_map, Target(0, "stamps", 0), turn=15, grow=1.25, flip=True)

    stamp = turned.floors[0].stamps[0]
    assert (stamp.rotation, stamp.scale, stamp.flip) == (5, 1.25, True)


def test_live_objects_only_turn() -> None:
    game_map = make_map(props=[{"id": "p1", "prop": "barrel", "at": [5, 5]}])

    turned = edit.transformed(game_map, Target(0, "props", 0), turn=-30, grow=2, flip=True)

    assert turned.floors[0].props[0].rotation == 330


def test_updated_changes_fields_and_validates() -> None:
    game_map = make_map(**WALLS)

    opened = edit.updated(game_map, Target(0, "walls", 1), {"open": True})

    assert opened.floors[0].walls[1].open
    with pytest.raises(ValueError, match="só porta abre"):
        edit.updated(game_map, Target(0, "walls", 0), {"open": True})


def test_floors_change_their_layers_and_grow_up_to_three() -> None:
    game_map = edit.with_floor(make_map(), 1, base={"texture": "textures/forest/grass"})
    game_map = edit.added_floor(game_map, "map.test.f2")

    assert game_map.floors[1].base is not None
    assert game_map.floors[1].base.texture == "textures/forest/grass"
    assert game_map.floors[2].name_key == "map.test.f2"
    with pytest.raises(ValueError, match="at most 3"):
        edit.added_floor(game_map, "map.test.f3")


def test_history_undoes_and_redoes_until_a_new_change() -> None:
    history = History("a", limit=3)
    for state in ("b", "c", "d"):
        history.push(state)

    assert history.undo() and history.present == "c"
    assert history.undo() and history.present == "b"
    assert not history.undo()  # o limite guarda só 3 fotos: "a" saiu
    assert history.redo() and history.present == "c"
    history.push("e")
    assert not history.redo()
    assert history.present == "e"
