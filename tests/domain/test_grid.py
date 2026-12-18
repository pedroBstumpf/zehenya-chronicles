import numpy as np
import pytest
from movement_fakes import PROPS, SIZE, bridge_ground

from zehenya.domain.grid import (
    CELLS,
    CombatGrid,
    Layer,
    area,
    distance,
    footprint,
    side_of,
)
from zehenya.domain.maps import MapDef
from zehenya.domain.movement import Ground


def walled(columns: int = 10, rows: int = 10, floors: int = 1) -> CombatGrid:
    return CombatGrid.open(columns, rows, floors)


def with_cells(grid: CombatGrid, floor: int, **marks: list[tuple[slice, slice]]) -> CombatGrid:
    """Marca células de `step`, `sight`, `low` ou tira `ground` (com `hole`)."""
    old = grid.layers[floor]
    arrays = {name: getattr(old, name).copy() for name in ("step", "sight", "low", "ground")}
    for name, regions in marks.items():
        for rows, columns in regions:
            if name == "hole":
                arrays["ground"][rows, columns] = False
            elif name == "wall":
                arrays["step"][rows, columns] = True
                arrays["sight"][rows, columns] = True
            else:
                arrays[name][rows, columns] = True
    layers = list(grid.layers)
    layers[floor] = Layer(**arrays)
    return CombatGrid(grid.columns, grid.rows, layers)


def column_line(column: int) -> tuple[slice, slice]:
    """Uma parede fina na divisa à esquerda da coluna `column`, de cima a baixo."""
    x = column * CELLS
    return slice(None), slice(x - 1, x + 1)


def test_the_space_follows_the_size_step() -> None:
    assert [side_of(size) for size in range(1, 8)] == [1, 1, 2, 3, 4, 6, 8]
    assert footprint((0, 3, 4), 2) == [(0, 3, 4), (0, 4, 4), (0, 3, 5), (0, 4, 5)]


def test_distance_counts_squares_between_spaces_and_four_per_floor() -> None:
    # H em (1, 1) e o golpe em (3, 1): o quadrado mais longe do golpe fica a 2, como no
    # desenho do docs/09. Colado é 1.
    assert distance((0, 1, 1), 2, (0, 3, 2), 1, 4) == 1
    assert distance((0, 1, 1), 2, (0, 4, 2), 1, 4) == 2
    assert distance((0, 1, 1), 2, (0, 6, 6), 1, 4) == 4
    assert distance((0, 0, 0), 2, (1, 0, 0), 2, 4) == 4


def test_the_four_area_shapes() -> None:
    assert len(area("square", 2, (0, 5, 5))) == 4
    assert area("line", 3, (0, 0, 0), toward=(10.5, 0.5)) == [(0, 1, 0), (0, 2, 0), (0, 3, 0)]
    cone = area("cone", 2, (0, 0, 5), toward=(10.5, 5.5))
    assert cone == [(0, 1, 5), (0, 2, 4), (0, 2, 5), (0, 2, 6)]
    assert len(area("ring", 1, (0, 5, 5))) == 8


def test_a_diagonal_step_costs_one() -> None:
    reach = walled().search((0, 0, 0), 2, 3)

    assert reach[(0, 3, 3)][0] == 3
    assert (0, 4, 0) not in reach


def test_a_thin_wall_stops_the_step_and_the_sight() -> None:
    grid = with_cells(walled(), 0, wall=[column_line(5)])

    reach = grid.search((0, 2, 2), 2, 10)
    assert (0, 3, 2) in reach
    assert not any(square[1] >= 5 for square in reach)
    assert grid.sight((2.5, 2.5), 0, (7.5, 2.5), 0) == "blocked"
    # Os quadrados dos dois lados continuam de pé: a parede não ocupa um quadrado.
    assert grid.standable((0, 4, 2))
    assert grid.standable((0, 5, 2))


def test_a_low_wall_slows_and_gives_cover_but_lets_see() -> None:
    grid = with_cells(walled(), 0, low=[column_line(5)])

    reach = grid.search((0, 3, 2), 1, 10, low_extra=3)
    assert reach[(0, 5, 2)][0] == 2 + 3
    assert grid.sight((2.5, 2.5), 0, (7.5, 2.5), 0) == "cover"


def test_the_search_skips_blocked_places_and_adds_extra_costs() -> None:
    grid = walled()

    reach = grid.search(
        (0, 0, 0),
        1,
        4,
        blocked=lambda square: square[1] == 1 and square[2] < 3,
        extra=lambda square: 1 if square[2] == 3 else 0,
    )

    assert (0, 1, 0) not in reach
    assert reach[(0, 1, 3)][0] == 4


def test_a_space_needs_ground_under_every_square() -> None:
    grid = with_cells(walled(), 0, hole=[(slice(3 * CELLS, 4 * CELLS), slice(None))])

    assert grid.fits((0, 0, 1), 2)
    assert not grid.fits((0, 0, 2), 2)


def test_the_line_between_floors_passes_only_through_an_opening() -> None:
    open_floor = walled(floors=2)
    # Andar de cima com chão só nas colunas 0 a 4.
    grid = with_cells(open_floor, 1, hole=[(slice(None), slice(5 * CELLS, None))])

    # De cima, na beira, para baixo, longe: a linha cruza o piso onde já não há chão.
    assert grid.sight((4.5, 5.5), 1, (9.5, 5.5), 0) == "clear"
    # Logo embaixo de quem está em cima: o piso tapa.
    assert grid.sight((1.5, 5.5), 1, (2.5, 5.5), 0) == "blocked"


def test_a_wall_on_the_lower_floor_still_hides_from_above() -> None:
    grid = with_cells(walled(floors=2), 1, hole=[(slice(None), slice(5 * CELLS, None))])
    grid = with_cells(grid, 0, wall=[column_line(8)])

    assert grid.sight((4.5, 5.5), 1, (9.5, 5.5), 0) == "blocked"


def test_the_grid_of_a_map_has_its_walls_zones_links_and_exits() -> None:
    wall = {"id": "wall", "kind": "wall", "shape": "line", "points": [[7.5, 0], [7.5, 20]]}
    pond = {"id": "pond", "shape": "circle", "center": [3, 15], "radius": 1.5, "tags": ["water"]}
    stairs = {
        "id": "stairs",
        "kind": "stairs",
        "from": {"floor": 0, "at": [1, 4]},
        "to": {"floor": 1, "at": [1, 5]},
    }
    test_map = MapDef.model_validate(
        {
            "id": "test",
            "size": SIZE,
            "floors": [
                {"name_key": "map.test.ground", "walls": [wall], "zones": [pond]},
                {"name_key": "map.test.bridge"},
            ],
            "links": [stairs],
            "entries": {"south": {"floor": 0, "at": [10, 19]}},
        }
    )

    grid = CombatGrid.from_map(test_map, PROPS, [Ground(SIZE), bridge_ground()])

    assert (grid.columns, grid.rows, grid.floors) == (26, 26, 2)
    assert grid.sight((5.5, 2.5), 0, (12.5, 2.5), 0) == "blocked"
    assert grid.tags([(0, 4, 20)]) == {"water"}
    assert (grid.links[0].a, grid.links[0].b) == ((0, 1, 5), (1, 1, 6))
    assert grid.exits == {(0, 13, 25)}
    # Em cima, só há chão na faixa da ponte (y de 4 a 6 m).
    assert grid.standable((1, 3, 6))
    assert not grid.standable((1, 3, 12))


@pytest.mark.parametrize("floors", [1, 3])
def test_an_open_field_has_ground_everywhere(floors: int) -> None:
    grid = CombatGrid.open(4, 3, floors)

    assert all(bool(np.all(layer.ground)) for layer in grid.layers)
    assert grid.fits((floors - 1, 2, 1), 2)
    assert not grid.fits((0, 3, 2), 2)
