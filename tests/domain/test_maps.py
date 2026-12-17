from typing import Any

import pytest
from pydantic import ValidationError

from zehenya.domain.maps import MapDef, PropDef


def floor(**fields: Any) -> dict[str, Any]:
    return {"name_key": "map.test.ground", "base": {"texture": "textures/forest/grass"}, **fields}


def map_data(**fields: Any) -> dict[str, Any]:
    return {"id": "test", "size": [60, 40], "floors": [floor()], **fields}


def test_minimal_map_has_empty_layers() -> None:
    parsed = MapDef.model_validate(map_data())

    ground = parsed.floors[0]
    assert ground.walls == ground.zones == ground.stamps == ground.props == ()
    assert ground.paint is None
    assert parsed.links == () and dict(parsed.entries) == {}


def test_the_example_of_docs_07_is_valid() -> None:
    parsed = MapDef.model_validate(
        map_data(
            floors=[
                floor(
                    base={"image": "maps/test/floor_0"},
                    walls=[
                        {"id": "w1", "kind": "wall", "shape": "line", "points": [[1, 0], [2, 8]]}
                    ],
                    zones=[{"id": "z1", "shape": "circle", "center": [10, 30], "radius": 5}],
                    props=[{"id": "p1", "prop": "barrel", "at": [22, 30], "rotation": 15}],
                ),
                floor(
                    base=None,
                    paint={"mask": "maps/test/paint_1", "textures": ["textures/forest/dirt"]},
                    walls=[
                        {
                            "id": "d1",
                            "kind": "door",
                            "shape": "line",
                            "points": [[41, 17], [41, 20]],
                            "open": True,
                        }
                    ],
                    stamps=[{"prop": "rock", "at": [12, 8], "rotation": 40, "tint": "#A0B0C0"}],
                ),
            ],
            links=[
                {
                    "id": "l1",
                    "kind": "ladder",
                    "from": {"floor": 1, "at": [24, 24]},
                    "to": {"floor": 0, "at": [25, 24]},
                }
            ],
            entries={"road": {"floor": 1, "at": [2, 20]}},
        )
    )

    assert parsed.links[0].from_.floor == 1
    assert parsed.floors[1].stamps[0].scale == 1


def test_a_floor_without_base_is_open_where_nothing_is_painted() -> None:
    assert (
        MapDef.model_validate(map_data(floors=[floor(), floor(base=None)])).floors[1].base is None
    )


@pytest.mark.parametrize(
    ("fields", "message"),
    [
        ({"floors": []}, "at least 1"),
        ({"floors": [floor()] * 4}, "at most 3"),
        ({"size": [86, 40]}, "4096 px"),
        ({"size": [0, 40]}, "greater than 0"),
        ({"floors": [floor(base={})]}, "image ou texture"),
        ({"floors": [floor(base={"image": "a", "texture": "b"})]}, "image ou texture"),
        (
            {"floors": [floor(paint={"mask": "m", "textures": ["a", "b", "c", "d", "e"]})]},
            "at most 4",
        ),
        ({"entries": {"road": {"floor": 1, "at": [2, 2]}}}, "andar 1 não existe"),
        (
            {
                "links": [
                    {
                        "id": "l1",
                        "kind": "rope",
                        "from": {"floor": 0, "at": [1, 1]},
                        "to": {"floor": 2, "at": [1, 1]},
                    }
                ]
            },
            "andar 2 não existe",
        ),
        ({"entries": {"road": {"floor": 0, "at": [61, 2]}}}, "fora do mapa"),
        (
            {"floors": [floor(points=[{"id": "bed_1", "kind": "bed", "at": [2, 41]}])]},
            "ponto 'bed_1'.*fora do mapa",
        ),
        ({"floors": [floor(points=[{"id": "x", "kind": "inn", "at": [2, 2]}])]}, "bed"),
        (
            {
                "floors": [
                    floor(walls=[{"id": "w", "kind": "wall", "shape": "line", "points": [[1, 1]]}])
                ]
            },
            "dois pontos",
        ),
        (
            {
                "floors": [
                    floor(walls=[{"id": "w", "kind": "wall", "shape": "circle", "center": [1, 1]}])
                ]
            },
            "center e radius",
        ),
        (
            {
                "floors": [
                    floor(
                        walls=[
                            {
                                "id": "w",
                                "kind": "wall",
                                "shape": "line",
                                "points": [[1, 1], [2, 2]],
                                "open": True,
                            }
                        ]
                    )
                ]
            },
            "só porta abre",
        ),
        (
            {
                "floors": [
                    floor(zones=[{"id": "z", "shape": "polygon", "points": [[1, 1], [2, 2]]}])
                ]
            },
            "três pontos",
        ),
        (
            {"floors": [floor(stamps=[{"prop": "rock", "at": [1, 1], "tint": "azul"}])]},
            "should match pattern",
        ),
        (
            {
                "floors": [
                    floor(
                        walls=[
                            {
                                "id": "x",
                                "kind": "wall",
                                "shape": "circle",
                                "center": [1, 1],
                                "radius": 1,
                            }
                        ],
                        zones=[{"id": "x", "shape": "circle", "center": [1, 1], "radius": 1}],
                    )
                ]
            },
            "id 'x' repetido",
        ),
    ],
)
def test_invalid_maps_say_why(fields: dict[str, Any], message: str) -> None:
    with pytest.raises(ValidationError, match=message):
        MapDef.model_validate(map_data(**fields))


def test_prop_has_size_in_meters_and_optional_wall() -> None:
    prop = PropDef.model_validate({"id": "rock", "image": "props/forest/rock", "size": [1.5, 1.2]})

    assert prop.size == (1.5, 1.2)
    assert prop.wall is None and prop.tags == ()

    with pytest.raises(ValidationError):
        PropDef.model_validate({"id": "rock", "image": "props/forest/rock", "size": [0, 1]})
