import math
import time

from movement_fakes import game_map, navigator, upper

from zehenya.domain.maps import Place
from zehenya.domain.movement import Ground
from zehenya.domain.navigation import Navigator

WALL_WITH_GAP = {
    "walls": [
        # Parede em x = 10, com um vão de y = 15 a y = 18.
        {"id": "w1", "kind": "wall", "shape": "line", "points": [[10, 0], [10, 15]]},
        {"id": "w2", "kind": "wall", "shape": "line", "points": [[10, 18], [10, 20]]},
    ]
}


def ground_with(**fields: object) -> dict[str, object]:
    return {"name_key": "map.test.ground", "base": {"texture": "textures/grass"}, **fields}


def test_cells_near_a_wall_are_not_free() -> None:
    nav = navigator(game_map(floors=[ground_with(**WALL_WITH_GAP)]))

    assert not nav.is_free(0, (10.2, 5))
    assert not nav.is_free(0, (9.5, 5))  # a menos de um raio (0,7 m)
    assert nav.is_free(0, (8.9, 5))
    assert nav.is_free(0, (10, 16.5))  # o vão


def test_upper_floor_is_free_only_on_its_ground() -> None:
    nav = navigator(game_map(upper=[upper()]))

    assert nav.is_free(1, (5, 5))
    assert not nav.is_free(1, (5, 8))
    assert nav.is_free(0, (5, 8))


def test_path_goes_around_the_wall_through_the_gap() -> None:
    nav = navigator(game_map(floors=[ground_with(**WALL_WITH_GAP)]))

    path = nav.path(Place(floor=0, at=(5, 5)), Place(floor=0, at=(15, 5)))

    assert path is not None
    assert path[-1].at == (15, 5)
    assert any(14 < point.at[1] < 19 and 9 < point.at[0] < 11 for point in path)
    assert len(path) <= 4  # em linha reta onde dá, sem zigue-zague


def test_open_ground_is_a_single_straight_step() -> None:
    nav = navigator(game_map())

    path = nav.path(Place(floor=0, at=(2, 2)), Place(floor=0, at=(18, 12)))

    assert path is not None and len(path) == 1


def test_blocked_goal_becomes_the_nearest_free_point() -> None:
    nav = navigator(game_map(floors=[ground_with(**WALL_WITH_GAP)]))

    path = nav.path(Place(floor=0, at=(5, 5)), Place(floor=0, at=(10, 5)))

    assert path is not None
    assert math.dist(path[-1].at, (10, 5)) < 1


def test_no_path_to_a_closed_room() -> None:
    room = ground_with(
        walls=[
            {
                "id": "w1",
                "kind": "wall",
                "shape": "line",
                "points": [[12, 12], [18, 12], [18, 18], [12, 18], [12, 12]],
            }
        ]
    )
    nav = navigator(game_map(floors=[room]))

    assert nav.path(Place(floor=0, at=(2, 2)), Place(floor=0, at=(15, 15))) is None


def test_path_climbs_by_the_link_and_marks_it() -> None:
    test_map = game_map(
        upper=[upper()],
        links=[
            {
                "id": "l1",
                "kind": "stairs",
                "from": {"floor": 0, "at": [2, 10]},
                "to": {"floor": 1, "at": [2, 5]},
            }
        ],
    )
    nav = navigator(test_map)

    path = nav.path(Place(floor=0, at=(10, 15)), Place(floor=1, at=(15, 5)))

    assert path is not None
    marked = [point for point in path if point.link == "l1"]
    assert len(marked) == 1 and marked[0].floor == 0 and marked[0].at == (2, 10)
    after = path[path.index(marked[0]) + 1]
    assert after.floor == 1 and after.at == (2, 5)
    assert path[-1].floor == 1


def test_landing_is_on_the_first_floor_below_with_ground() -> None:
    test_map = game_map(upper=[upper(), upper()])
    nav = navigator(test_map)

    assert nav.landing(2, (5, 5)) == Place(floor=1, at=(5, 5))
    assert nav.landing(2, (5, 10)) == Place(floor=0, at=(5, 10))


def test_reachable_cells_spread_through_links() -> None:
    test_map = game_map(
        upper=[upper()],
        links=[
            {
                "id": "l1",
                "kind": "ladder",
                "from": {"floor": 0, "at": [2, 10]},
                "to": {"floor": 1, "at": [2, 5]},
            }
        ],
    )
    nav = navigator(test_map)

    seen = nav.reachable(Place(floor=0, at=(10, 15)))

    assert nav.cell_of(Place(floor=1, at=(18, 5))) in seen


def test_a_long_path_is_fast_enough() -> None:
    # Zigue-zague de paredes: o A* precisa visitar boa parte do mapa de 60 por 40 m.
    walls = [
        {
            "id": f"w{i}",
            "kind": "wall",
            "shape": "line",
            "points": [[x, 0 if i % 2 else 5], [x, 35 if i % 2 else 40]],
        }
        for i, x in enumerate(range(5, 60, 5))
    ]
    test_map = game_map(size=(60, 40), floors=[ground_with(walls=walls)])

    nav = Navigator(test_map, {}, [Ground((60, 40))], 0.7)

    started = time.perf_counter()
    path = nav.path(Place(floor=0, at=(2, 20)), Place(floor=0, at=(58, 20)))
    elapsed = time.perf_counter() - started

    assert path is not None
    assert elapsed < 1.0, f"{elapsed:.2f} s"


def test_map_border_is_not_free() -> None:
    nav = navigator(game_map())

    assert not nav.is_free(0, (0.3, 5))
    assert nav.is_free(0, (0.9, 5))
