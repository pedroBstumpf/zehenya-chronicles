"""Mapas pequenos para os testes de movimento: um térreo aberto e uma ponte em cima."""

import json
from pathlib import Path
from typing import Any

import numpy as np

from zehenya.domain.maps import MapDef, PropDef
from zehenya.domain.movement import CELL, Ground, MovementRules
from zehenya.domain.navigation import Navigator

ROOT = Path(__file__).resolve().parents[2]
SIZE = (20.0, 20.0)
PROPS = {"rock": PropDef(id="rock", image="props/rock", size=(2, 2), wall="wall")}


def rules(**changes: Any) -> MovementRules:
    raw = json.loads((ROOT / "data" / "rules" / "movement.json").read_text(encoding="utf-8"))
    return MovementRules.model_validate({**raw, **changes})


def game_map(**fields: Any) -> MapDef:
    """Térreo de 20 por 20 m; com `upper`, um andar de cima com chão só na faixa y 4 a 6."""
    floors = [{"name_key": "map.test.ground", "base": {"texture": "textures/grass"}}]
    floors += fields.pop("upper", [])
    return MapDef.model_validate({"id": "test", "size": SIZE, "floors": floors, **fields})


def bridge_ground() -> Ground:
    solid = np.zeros((int(SIZE[1] / CELL), int(SIZE[0] / CELL)), dtype=bool)
    solid[int(4 / CELL) : int(6 / CELL), :] = True
    return Ground(SIZE, solid)


def navigator(test_map: MapDef, radius: float = 0.7) -> Navigator:
    grounds = [Ground(SIZE)] + [bridge_ground() for _ in test_map.floors[1:]]
    return Navigator(test_map, PROPS, grounds, radius)


def upper(**fields: Any) -> dict[str, Any]:
    return {"name_key": "map.test.bridge", **fields}
