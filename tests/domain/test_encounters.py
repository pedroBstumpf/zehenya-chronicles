import pytest
from pydantic import ValidationError

from zehenya.domain.encounters import EncounterDef, corner_at, snap
from zehenya.domain.grid import CELLS, CombatGrid, Layer, footprint


def test_a_band_needs_someone() -> None:
    with pytest.raises(ValidationError):
        EncounterDef.model_validate({"id": "empty", "map": "sandbox", "members": []})


def test_the_corner_puts_the_space_centered_on_the_point() -> None:
    # Um Médio (2 por 2) com o centro em (3 m, 3 m): 4 quadrados de 75 cm à esquerda e acima.
    assert corner_at(0, (3.0, 3.0), 2) == (0, 3, 3)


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
