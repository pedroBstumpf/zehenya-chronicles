"""Edição de mapas: achar o que está sob o cursor, mover, acrescentar, apagar, desfazer.

Funções puras, usadas pelo editor (docs/14 §6). A ideia das alças e da distância para
clicar vem do `walls.ts` do VTT do Pedro (docs/14 §7).

Cada edição devolve um `MapDef` novo, validado, e nunca muda o anterior. Por isso
desfazer é só voltar a uma foto guardada (`History`).
"""

import itertools
import math
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass
from typing import Any, Literal

from zehenya.domain.maps import Floor, LinkKind, MapDef, Place, Point, PropDef, Wall, Zone

Layer = Literal["walls", "zones", "stamps", "props", "points", "links"]
# Alça: índice de um vértice, centro ou raio do círculo, ponta de uma ligação.
Handle = int | Literal["center", "radius", "from", "to"] | None
# Prefixo dos ids novos; os pontos usam o tipo: bed_1, work_2.
ID_PREFIX = {"walls": "w", "zones": "z", "props": "p", "links": "l"}
# Posições em centímetros: o arquivo fica legível e o diff, pequeno.
DECIMALS = 2
MIN_RADIUS = 0.1
HISTORY_LIMIT = 50


@dataclass(frozen=True)
class Target:
    """Um item do mapa: andar, camada e posição na lista. `handle`: só uma alça dele."""

    floor: int
    layer: Layer
    index: int
    handle: Handle = None


def distance_to_segment(p: Point, a: Point, b: Point) -> float:
    """Distância de `p` ao ponto mais perto do segmento de `a` a `b`."""
    dx, dy = b[0] - a[0], b[1] - a[1]
    length = dx * dx + dy * dy
    t = (
        0.0
        if length == 0
        else max(0.0, min(1.0, ((p[0] - a[0]) * dx + (p[1] - a[1]) * dy) / length))
    )
    return math.dist(p, (a[0] + t * dx, a[1] + t * dy))


def inside_polygon(p: Point, points: Sequence[Point]) -> bool:
    """Par ou ímpar: uma reta a partir de `p` cruza a borda um número ímpar de vezes."""
    inside = False
    for (x1, y1), (x2, y2) in zip(points, [*points[1:], points[0]], strict=True):
        if (y1 > p[1]) != (y2 > p[1]) and p[0] < x1 + (p[1] - y1) * (x2 - x1) / (y2 - y1):
            inside = not inside
    return inside


def pick(
    game_map: MapDef, floor: int, props: Mapping[str, PropDef], at: Point, reach: float
) -> Target | None:
    """O que está em `at` no andar, a até `reach` metros. Alças primeiro, depois o de cima."""
    level = game_map.floors[floor]
    for finder in (_pick_handle, _pick_object, _pick_line):
        found = finder(game_map, level, floor, props, at, reach)
        if found is not None:
            return found
    return None


def anchor(game_map: MapDef, target: Target) -> Point:
    """Onde fica o item ou a alça: o ponto que acompanha o cursor ao arrastar."""
    item = _item(game_map.model_dump(by_alias=True, mode="json"), target)
    handle = target.handle
    if isinstance(handle, int):
        return _point(item["points"][handle])
    if handle == "radius":
        return item["center"][0] + item["radius"], item["center"][1]
    if handle in ("from", "to"):
        return _point(item[handle]["at"])
    if "center" in item and item["center"] is not None:
        return _point(item["center"])
    if "at" in item:
        return _point(item["at"])
    return _point(item["points"][0])


def moved(game_map: MapDef, target: Target, delta: Point) -> MapDef:
    """O item inteiro, ou só a alça, andou `delta` metros, sem sair do mapa."""

    def shift(value: list[float]) -> list[float]:
        return [
            _clamp(value[0] + delta[0], game_map.size[0]),
            _clamp(value[1] + delta[1], game_map.size[1]),
        ]

    def change(item: dict[str, Any]) -> None:
        handle = target.handle
        if isinstance(handle, int):
            points = item["points"]
            closed = len(points) > 2 and points[0] == points[-1]
            moved_point = shift(points[handle])
            points[handle] = moved_point
            if closed and handle in (0, len(points) - 1):
                points[0] = points[-1] = moved_point
        elif handle == "radius":
            center = item["center"]
            end = (center[0] + item["radius"] + delta[0], center[1] + delta[1])
            item["radius"] = max(MIN_RADIUS, round(math.dist(center, end), DECIMALS))
        elif handle in ("from", "to"):
            item[handle]["at"] = shift(item[handle]["at"])
        else:
            for key in ("center", "at"):
                if item.get(key) is not None:
                    item[key] = shift(item[key])
            if "points" in item:
                item["points"] = [shift(point) for point in item["points"]]

    return _edit(game_map, lambda data: change(_item(data, target)))


def removed(game_map: MapDef, target: Target) -> MapDef:
    return _edit(game_map, lambda data: _items(data, target).pop(target.index))


def added(
    game_map: MapDef, floor: int, layer: Layer, fields: Mapping[str, Any]
) -> tuple[MapDef, Target]:
    """Acrescenta um item no andar, com id novo se a camada usa ids. Devolve onde ficou."""
    item = dict(fields)
    if layer == "points":
        item["id"] = new_id(game_map, f"{item['kind']}_")
    elif layer in ID_PREFIX:
        item["id"] = new_id(game_map, ID_PREFIX[layer])
    index = len(getattr(game_map.floors[floor], layer))
    target = Target(floor, layer, index)
    return _edit(game_map, lambda data: _items(data, target).append(item)), target


def added_link(game_map: MapDef, kind: LinkKind, start: Place, end: Place) -> MapDef:
    link = {
        "id": new_id(game_map, ID_PREFIX["links"]),
        "kind": kind,
        "from": start.model_dump(),
        "to": end.model_dump(),
    }
    return _edit(game_map, lambda data: data["links"].append(link))


def transformed(
    game_map: MapDef, target: Target, *, turn: float = 0, grow: float = 1, flip: bool = False
) -> MapDef:
    """Gira `turn` graus; carimbo também cresce `grow` vezes e espelha. Objeto vivo só gira."""

    def change(item: dict[str, Any]) -> None:
        item["rotation"] = round((item.get("rotation", 0) + turn) % 360, DECIMALS)
        if target.layer == "stamps":
            item["scale"] = round(item.get("scale", 1) * grow, DECIMALS)
            item["flip"] = item.get("flip", False) != flip

    return _edit(game_map, lambda data: change(_item(data, target)))


def updated(game_map: MapDef, target: Target, fields: Mapping[str, Any]) -> MapDef:
    """Troca campos de um item, como abrir uma porta ou mudar as tags de uma zona."""
    return _edit(game_map, lambda data: _item(data, target).update(fields))


def with_floor(game_map: MapDef, floor: int, **fields: Any) -> MapDef:  # noqa: ANN401
    """Troca camadas inteiras de um andar, como `base` ou `paint`. None apaga."""
    return _edit(game_map, lambda data: data["floors"][floor].update(fields))


def added_floor(game_map: MapDef, name_key: str) -> MapDef:
    """Um andar vazio acima dos outros: aberto em tudo até ser pintado."""
    return _edit(game_map, lambda data: data["floors"].append({"name_key": name_key}))


def new_id(game_map: MapDef, prefix: str) -> str:
    """O prefixo com o número seguinte ao maior já usado: `w7`, `bed_3`."""
    numbers = [
        int(item_id[len(prefix) :])
        for item_id in game_map.ids()
        if item_id.startswith(prefix) and item_id[len(prefix) :].isdigit()
    ]
    return f"{prefix}{max(numbers, default=0) + 1}"


class History[T]:
    """Fotos do que se edita, para desfazer e refazer. Guarda até `limit` fotos."""

    def __init__(self, first: T, limit: int = HISTORY_LIMIT) -> None:
        self._states = [first]
        self._at = 0
        self._limit = limit

    @property
    def present(self) -> T:
        return self._states[self._at]

    def push(self, state: T) -> None:
        """Uma edição nova: o que estava para refazer se perde."""
        self._states[self._at + 1 :] = [state]
        if len(self._states) > self._limit:
            self._states.pop(0)
        self._at = len(self._states) - 1

    def undo(self) -> bool:
        if self._at == 0:
            return False
        self._at -= 1
        return True

    def redo(self) -> bool:
        if self._at == len(self._states) - 1:
            return False
        self._at += 1
        return True


def _pick_handle(
    game_map: MapDef,
    level: Floor,
    floor: int,
    props: Mapping[str, PropDef],
    at: Point,
    reach: float,
) -> Target | None:
    shapes: list[tuple[Layer, Sequence[Wall | Zone]]] = [
        ("walls", level.walls),
        ("zones", level.zones),
    ]
    for layer, items in shapes:
        for index, item in enumerate(items):
            if item.center is not None and item.radius is not None:
                edge = (item.center[0] + item.radius, item.center[1])
                if math.dist(at, edge) <= reach:
                    return Target(floor, layer, index, "radius")
            for vertex, corner in enumerate(item.points):
                if math.dist(at, corner) <= reach:
                    return Target(floor, layer, index, vertex)
    for index, link in enumerate(game_map.links):
        ends: tuple[tuple[Handle, Place], ...] = (("from", link.from_), ("to", link.to))
        for end, place in ends:
            if place.floor == floor and math.dist(at, place.at) <= reach:
                return Target(floor, "links", index, end)
    for index, point in enumerate(level.points):
        if math.dist(at, point.at) <= reach:
            return Target(floor, "points", index)
    return None


def _pick_object(
    game_map: MapDef,
    level: Floor,
    floor: int,
    props: Mapping[str, PropDef],
    at: Point,
    reach: float,
) -> Target | None:
    # De cima para baixo: o objeto vivo é desenhado por cima do carimbo, e o último por cima.
    for index in reversed(range(len(level.props))):
        placed = level.props[index]
        if _inside_box(at, placed.at, props[placed.prop].size, placed.rotation, reach):
            return Target(floor, "props", index)
    for index in reversed(range(len(level.stamps))):
        stamp = level.stamps[index]
        w, h = props[stamp.prop].size
        if _inside_box(at, stamp.at, (w * stamp.scale, h * stamp.scale), stamp.rotation, reach):
            return Target(floor, "stamps", index)
    return None


def _pick_line(
    game_map: MapDef,
    level: Floor,
    floor: int,
    props: Mapping[str, PropDef],
    at: Point,
    reach: float,
) -> Target | None:
    for index, wall in enumerate(level.walls):
        if wall.center is not None and wall.radius is not None:
            if abs(math.dist(at, wall.center) - wall.radius) <= reach:
                return Target(floor, "walls", index)
        elif any(distance_to_segment(at, a, b) <= reach for a, b in _segments(wall.points)):
            return Target(floor, "walls", index)
    for index, zone in enumerate(level.zones):
        if zone.center is not None and zone.radius is not None:
            if math.dist(at, zone.center) <= zone.radius:
                return Target(floor, "zones", index)
        elif inside_polygon(at, zone.points):
            return Target(floor, "zones", index)
    return None


def _inside_box(p: Point, center: Point, size: Point, rotation: float, reach: float) -> bool:
    """Se `p` cai no retângulo girado `rotation` graus em torno do centro, com folga."""
    angle = math.radians(-rotation)
    dx, dy = p[0] - center[0], p[1] - center[1]
    x = dx * math.cos(angle) - dy * math.sin(angle)
    y = dx * math.sin(angle) + dy * math.cos(angle)
    return abs(x) <= size[0] / 2 + reach and abs(y) <= size[1] / 2 + reach


def _segments(points: Sequence[Point]) -> list[tuple[Point, Point]]:
    return list(itertools.pairwise(points))


def _edit(game_map: MapDef, change: Callable[[dict[str, Any]], object]) -> MapDef:
    """Muda uma cópia em JSON e valida de novo: um mapa inválido nunca chega ao editor."""
    data = game_map.model_dump(by_alias=True, mode="json")
    change(data)
    return MapDef.model_validate(data)


def _items(data: dict[str, Any], target: Target) -> list[dict[str, Any]]:
    if target.layer == "links":
        links: list[dict[str, Any]] = data["links"]
        return links
    items: list[dict[str, Any]] = data["floors"][target.floor][target.layer]
    return items


def _item(data: dict[str, Any], target: Target) -> dict[str, Any]:
    return _items(data, target)[target.index]


def _clamp(value: float, limit: float) -> float:
    return round(min(max(value, 0.0), limit), DECIMALS)


def _point(value: Sequence[float]) -> Point:
    return value[0], value[1]
