"""O que o editor desenha por cima do mapa: paredes, zonas, pontos, ligações e alças.

Tudo é descrito em metros (`Shape`, `Mark`) e só vira tela na hora de desenhar, pela
câmera. As cores são nomes de `data/ui/map_editor.json`, que apontam para a paleta.
"""

import math
from collections.abc import Iterator, Mapping
from dataclasses import dataclass

from zehenya.domain.map_editing import Target
from zehenya.domain.maps import MapDef, Point, PropDef
from zehenya.engine.camera import Camera
from zehenya.engine.canvas import Canvas, Color

CIRCLE_SEGMENTS = 32
LINE_WIDTH = 3
SELECTED_WIDTH = 5
MARK_SIZE = 12


@dataclass(frozen=True)
class Shape:
    """Linha por pontos em metros. `closed` volta ao primeiro."""

    points: tuple[Point, ...]
    color: str
    closed: bool = False
    width: float = LINE_WIDTH


@dataclass(frozen=True)
class Mark:
    """Quadradinho numa posição do mapa: alça, ponto, ponta de ligação."""

    at: Point
    color: str
    size: float = MARK_SIZE


def circle(center: Point, radius: float) -> tuple[Point, ...]:
    return tuple(
        (
            center[0] + radius * math.cos(2 * math.pi * i / CIRCLE_SEGMENTS),
            center[1] + radius * math.sin(2 * math.pi * i / CIRCLE_SEGMENTS),
        )
        for i in range(CIRCLE_SEGMENTS)
    )


def box(center: Point, size: Point, rotation: float) -> tuple[Point, ...]:
    """Os cantos de um retângulo girado `rotation` graus em torno do centro."""
    angle = math.radians(rotation)
    cos, sin = math.cos(angle), math.sin(angle)
    corners = ((-1, -1), (1, -1), (1, 1), (-1, 1))
    return tuple(
        (
            center[0] + sx * size[0] / 2 * cos - sy * size[1] / 2 * sin,
            center[1] + sx * size[0] / 2 * sin + sy * size[1] / 2 * cos,
        )
        for sx, sy in corners
    )


def map_overlay(
    game_map: MapDef, focus: int, props: Mapping[str, PropDef], selected: Target | None
) -> tuple[list[Shape], list[Mark]]:
    """As peças invisíveis do andar em foco, com o item escolhido em destaque."""
    floor = game_map.floors[focus]
    shapes: list[Shape] = []
    marks: list[Mark] = []

    def chosen(layer: str, index: int) -> bool:
        return selected is not None and (selected.layer, selected.index) == (layer, index)

    for index, wall in enumerate(floor.walls):
        color: str = "door_open" if wall.open else wall.kind
        points = circle(wall.center, wall.radius) if wall.center and wall.radius else wall.points
        closed = wall.shape == "circle"
        shapes.append(_shape(points, color, closed, chosen("walls", index)))
        if chosen("walls", index):
            marks += _handles(wall.points, wall.center, wall.radius)
    for index, zone in enumerate(floor.zones):
        points = circle(zone.center, zone.radius) if zone.center and zone.radius else zone.points
        shapes.append(_shape(points, "zone", True, chosen("zones", index)))
        if chosen("zones", index):
            marks += _handles(zone.points, zone.center, zone.radius)
    for index, point in enumerate(floor.points):
        marks.append(Mark(point.at, "selected" if chosen("points", index) else "point"))
    for index, link in enumerate(game_map.links):
        for here, there in ((link.from_, link.to), (link.to, link.from_)):
            if here.floor == focus:
                color = "selected" if chosen("links", index) else "link"
                shapes.append(Shape((here.at, there.at), color, width=1))
                marks.append(Mark(here.at, color))
    if selected is not None and selected.layer in ("stamps", "props"):
        shapes += _outline(game_map, selected, props)
    return shapes, marks


def draw(
    canvas: Canvas,
    camera: Camera,
    shapes: list[Shape],
    marks: list[Mark],
    colors: Mapping[str, Color],
) -> None:
    for shape in shapes:
        points = [camera.to_screen(point) for point in shape.points]
        canvas.lines(points, colors[shape.color], width=shape.width, closed=shape.closed)
    for mark in marks:
        x, y = camera.to_screen(mark.at)
        half = mark.size / 2
        canvas.fill_rect((x - half - 2, y - half - 2, mark.size + 4, mark.size + 4), (0, 0, 0))
        canvas.fill_rect((x - half, y - half, mark.size, mark.size), colors[mark.color])


def _shape(points: tuple[Point, ...], color: str, closed: bool, chosen: bool) -> Shape:
    return Shape(
        points,
        "selected" if chosen else color,
        closed,
        SELECTED_WIDTH if chosen else LINE_WIDTH,
    )


def _handles(
    points: tuple[Point, ...], center: Point | None, radius: float | None
) -> Iterator[Mark]:
    yield from (Mark(point, "selected") for point in points)
    if center is not None and radius is not None:
        yield Mark(center, "selected")
        yield Mark((center[0] + radius, center[1]), "selected")


def _outline(game_map: MapDef, target: Target, props: Mapping[str, PropDef]) -> list[Shape]:
    floor = game_map.floors[target.floor]
    if target.layer == "stamps":
        stamp = floor.stamps[target.index]
        w, h = props[stamp.prop].size
        corners = box(stamp.at, (w * stamp.scale, h * stamp.scale), stamp.rotation)
    else:
        placed = floor.props[target.index]
        corners = box(placed.at, props[placed.prop].size, placed.rotation)
    return [Shape(corners, "selected", closed=True, width=SELECTED_WIDTH)]
