import pytest
from combat_fakes import fighter, foe
from pydantic import ValidationError

from zehenya.domain.encounters import EncounterDef, corner_at, enlist, snap
from zehenya.domain.grid import CELLS, CombatGrid, Layer, footprint
from zehenya.domain.maps import Place


def test_a_band_needs_someone() -> None:
    with pytest.raises(ValidationError):
        EncounterDef.model_validate({"id": "empty", "map": "sandbox", "members": []})


def test_the_corner_puts_the_space_centered_on_the_point() -> None:
    # Um Médio (2 por 2) com o centro em (3 m, 3 m): 4 quadrados de 75 cm à esquerda e acima.
    assert corner_at(0, (3.0, 3.0), 2) == (0, 3, 3)


def test_a_point_inside_a_square_names_that_square() -> None:
    # 29,6 m está no quadrado 39 (de 29,25 a 30 m): sem arredondar para o par.
    assert corner_at(0, (29.6, 29.6), 1) == (0, 39, 39)
    assert corner_at(0, (29.25, 29.25), 1) == (0, 39, 39)


def test_each_token_snaps_to_the_nearest_free_space() -> None:
    grid = CombatGrid.open(10, 10)

    first = snap(grid, (0, 4, 4), 2, set())
    second = snap(grid, (0, 4, 4), 2, set(footprint((0, 4, 4), 2)))

    assert first == (0, 4, 4)
    assert second is not None and abs(second[1] - 4) + abs(second[2] - 4) == 2


def test_snapping_skips_walls() -> None:
    grid = CombatGrid.open(10, 10)
    layer = grid.layers[0]
    step = layer.step.copy()
    step[4 * CELLS : 6 * CELLS, 4 * CELLS : 6 * CELLS] = True
    walled = CombatGrid(10, 10, [Layer(step, layer.sight, layer.low, layer.ground)])

    square = snap(walled, (0, 4, 4), 2, set())

    assert square is not None
    assert not set(footprint(square, 2)) & set(footprint((0, 4, 4), 2))


def test_everyone_enlisted_gets_a_free_space_of_their_own() -> None:
    grid = CombatGrid.open(10, 10)
    first = fighter("a", (0, 0, 0))
    second = foe("x", (0, 0, 0))
    spot = Place(floor=0, at=(3.0, 3.0))

    placed = enlist(grid, [(first, spot), (second, spot)])

    assert placed == [first, second]
    assert first.square == (0, 3, 3)
    assert not set(first.spot) & set(second.spot)
