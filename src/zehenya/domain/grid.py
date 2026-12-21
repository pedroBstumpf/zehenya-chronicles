"""A grade do combate: quadrados de 75 cm, por andar (ADR-0003, docs/09 "Grade dinâmica").

Cada quadrado tem 3 por 3 células da malha de 25 cm. Paredes, muretas e chão vêm em
células: uma parede fina corta a linha e o passo sem ocupar o quadrado inteiro, e uma
parede torta funciona sem conta a mais.

Coordenadas em quadrados. `Square` é (andar, coluna, linha); o espaço de uma criatura é
dado pelo quadrado do canto de cima à esquerda e pelo lado (`FOOTPRINT`). Um ponto é
(coluna, linha) com decimais: o centro do quadrado (2, 4) é (2.5, 4.5).
"""

import heapq
import math
from collections.abc import Callable, Iterable, Iterator, Mapping, Sequence
from dataclasses import dataclass, field
from functools import cached_property
from itertools import pairwise
from typing import Literal

import numpy as np

from zehenya.domain.map_editing import inside_polygon
from zehenya.domain.maps import MapDef, PlacedProp, Point, PropDef, Zone
from zehenya.domain.movement import BLOCKS_STEP, CELL, SQUARE, Ground, floor_obstacles, inside_box
from zehenya.domain.vision import BLOCKS_SIGHT

Square = tuple[int, int, int]
Sight = Literal["clear", "cover", "blocked"]
Shape = Literal["square", "line", "cone", "ring"]

CELLS = round(SQUARE / CELL)
# Lado do espaço por passo de Tamanho (docs/09): o Ínfimo divide o quadrado, mas ocupa um.
FOOTPRINT = {1: 1, 2: 1, 3: 2, 4: 3, 5: 4, 6: 6, 7: 8}
# Os oito vizinhos; a diagonal custa 1, como o reto (docs/09).
STEPS = ((-1, -1), (0, -1), (1, -1), (-1, 0), (1, 0), (-1, 1), (0, 1), (1, 1))
# O olho fica a meio andar: entre dois andares, a linha cruza o piso no meio do caminho.
EYE = 0.5
# Passo da amostra ao longo de uma linha, em células: menor que uma, para não pular parede.
SAMPLE = 0.25


def side_of(size: int) -> int:
    return FOOTPRINT[size]


def footprint(top_left: Square, side: int) -> list[Square]:
    floor, column, row = top_left
    return [(floor, column + dx, row + dy) for dy in range(side) for dx in range(side)]


def center(top_left: Square, side: int) -> Point:
    return top_left[1] + side / 2, top_left[2] + side / 2


def distance(a: Square, a_side: int, b: Square, b_side: int, floor_squares: int) -> int:
    """Entre dois espaços: quadrados no plano (a diagonal custa 1) e mais por andar."""
    gap_x = max(b[1] - (a[1] + a_side - 1), a[1] - (b[1] + b_side - 1), 0)
    gap_y = max(b[2] - (a[2] + a_side - 1), a[2] - (b[2] + b_side - 1), 0)
    return max(gap_x, gap_y) + floor_squares * abs(a[0] - b[0])


def area(shape: Shape, size: int, origin: Square, toward: Point | None = None) -> list[Square]:
    """Os quadrados de uma área (docs/09: quadrado, linha, cone em degraus e anel).

    `square`: `size` por `size`, com `origin` no canto. `line`, `cone` e `ring` partem de
    `origin`, o quadrado de quem age: a linha tem `size` de comprimento, o cone abre um
    quadrado para cada lado a cada passo, o anel é a volta a até `size` de distância.
    """
    floor, column, row = origin
    if shape == "square":
        return footprint(origin, size)
    if shape == "ring":
        return [
            (floor, column + dx, row + dy)
            for dy in range(-size, size + 1)
            for dx in range(-size, size + 1)
            if (dx, dy) != (0, 0)
        ]
    if toward is None:
        raise ValueError(f"a área {shape} precisa de uma direção")
    dx, dy = direction((column + 0.5, row + 0.5), toward)
    found: list[Square] = []
    for step in range(1, size + 1):
        mid = (column + dx * step, row + dy * step)
        spread = range(-(step - 1), step) if shape == "cone" else range(1)
        # A largura corre de lado: na diagonal, ao longo da outra diagonal.
        side = (-dy, dx) if dx == 0 or dy == 0 else (dx, -dy)
        for k in spread:
            found.append((floor, mid[0] + side[0] * k, mid[1] + side[1] * k))
    return list(dict.fromkeys(found))


def direction(start: Point, end: Point) -> tuple[int, int]:
    """Uma das oito direções, a mais perto da reta de `start` a `end`. No mesmo ponto, a direita."""
    if start == end:
        return 1, 0
    angle = math.atan2(end[1] - start[1], end[0] - start[0])
    octant = round(angle / (math.pi / 4)) % 8
    return ((1, 0), (1, 1), (0, 1), (-1, 1), (-1, 0), (-1, -1), (0, -1), (1, -1))[octant]


@dataclass(frozen=True)
class Layer:
    """Um andar em células de 25 cm, com o tamanho da grade vezes 3.

    `step`: onde o passo para. `sight`: onde a vista para. `low`: mureta, que atrasa e
    dá cobertura. `ground`: onde há chão.
    """

    step: np.ndarray
    sight: np.ndarray
    low: np.ndarray
    ground: np.ndarray

    @cached_property
    def marked(self) -> dict[str, bool]:
        """Se há alguma célula de cada tipo: num campo aberto, a linha nem precisa de conta."""
        return {
            "step": bool(self.step.any()),
            "sight": bool(self.sight.any()),
            "low": bool(self.low.any()),
        }


@dataclass(frozen=True)
class GridLink:
    """Escada ou corda: liga dois quadrados de andares diferentes, por `cost` quadrados."""

    a: Square
    b: Square
    cost: int


@dataclass(frozen=True)
class Scenery:
    """Uma zona do mapa, ou um objeto vivo com tags, em quadrados (docs/06 §1, "Tags no
    espaço"). Reage inteiro às ações que tocam algum quadrado dele."""

    id: str
    kind: Literal["zone", "object"]
    squares: frozenset[Square]
    tags: frozenset[str]


@dataclass
class CombatGrid:
    """A grade de uma luta. `zones` dá as tags de cada quadrado; `exits`, por onde se foge.

    `scenery`: as zonas e os objetos com tags, que o combate muda (fogo, explosão).
    """

    columns: int
    rows: int
    layers: Sequence[Layer]
    zones: dict[Square, frozenset[str]] = field(default_factory=dict)
    links: tuple[GridLink, ...] = ()
    exits: frozenset[Square] = frozenset()
    scenery: tuple[Scenery, ...] = ()
    _fits: dict[int, frozenset[Square]] = field(default_factory=dict, init=False, repr=False)
    _lines: dict[tuple[int, str, Point, Point], bool] = field(
        default_factory=dict, init=False, repr=False
    )

    @classmethod
    def open(cls, columns: int, rows: int, floors: int = 1) -> "CombatGrid":
        """Campo aberto, sem paredes, com chão em todo andar: o simulador usa."""
        shape = (rows * CELLS, columns * CELLS)
        empty = np.zeros(shape, dtype=bool)
        layer = Layer(empty, empty, empty, np.ones(shape, dtype=bool))
        return cls(columns, rows, [layer] * floors)

    @classmethod
    def from_map(
        cls, map_def: MapDef, props: Mapping[str, PropDef], grounds: Sequence[Ground]
    ) -> "CombatGrid":
        """A grade de um mapa: paredes do jeito que estão agora, chão, zonas e ligações.

        Uma célula pertence a uma parede se o centro dela está a até meia célula: assim
        uma parede na divisa de dois quadrados marca os dois lados, e nenhum centro.
        """
        columns = int(map_def.size[0] / SQUARE)
        rows = int(map_def.size[1] / SQUARE)
        xs = (np.arange(columns * CELLS) + 0.5) * CELL
        ys = (np.arange(rows * CELLS) + 0.5) * CELL
        x, y = np.meshgrid(xs, ys)
        layers: list[Layer] = []
        zones: dict[Square, frozenset[str]] = {}
        scenery: list[Scenery] = []
        for number, floor in enumerate(map_def.floors):
            step = np.zeros_like(x, dtype=bool)
            sight = np.zeros_like(step)
            low = np.zeros_like(step)
            for obstacle in floor_obstacles(floor, props):
                ax, ay = obstacle.a
                bx, by = obstacle.b
                near = _segment_distance(x, y, ax, ay, bx, by) - obstacle.radius <= CELL / 2
                if obstacle.kind in BLOCKS_STEP:
                    step |= near
                if obstacle.kind in BLOCKS_SIGHT:
                    sight |= near
                if obstacle.kind == "low":
                    low |= near
            layers.append(Layer(step, sight, low, _ground_cells(grounds[number], x, y)))
            for zone in floor.zones:
                squares = frozenset(_zone_squares(zone, number, columns, rows))
                for square in squares:
                    zones[square] = zones.get(square, frozenset()) | frozenset(zone.tags)
                scenery.append(Scenery(zone.id, "zone", squares, frozenset(zone.tags)))
            for placed in floor.props:
                prop = props[placed.prop]
                if prop.tags and not prop.cover:
                    squares = frozenset(_prop_squares(placed, prop, number, columns, rows))
                    scenery.append(Scenery(placed.id, "object", squares, frozenset(prop.tags)))
        links = tuple(
            GridLink(
                _square_at(link.from_.floor, link.from_.at),
                _square_at(link.to.floor, link.to.at),
                1,
            )
            for link in map_def.links
        )
        exits = frozenset(_square_at(place.floor, place.at) for place in map_def.entries.values())
        return cls(columns, rows, layers, zones, links, exits, tuple(scenery))

    @property
    def floors(self) -> int:
        return len(self.layers)

    def inside(self, square: Square) -> bool:
        floor, column, row = square
        return 0 <= floor < self.floors and 0 <= column < self.columns and 0 <= row < self.rows

    def standable(self, square: Square) -> bool:
        """Dá para ficar: dentro, com chão no centro e sem parede no centro."""
        return square in self._fitting(1)

    def ledge(self, top_left: Square, side: int) -> bool:
        """O espaço cai: está dentro, sem parede, mas algum quadrado não tem chão."""
        squares = footprint(top_left, side)
        if not all(self.inside(square) for square in squares):
            return False
        layer = self.layers[top_left[0]]
        centers = [(s[2] * CELLS + CELLS // 2, s[1] * CELLS + CELLS // 2) for s in squares]
        if any(layer.step[cell] for cell in centers):
            return False
        return not all(layer.ground[cell] for cell in centers)

    def fits(self, top_left: Square, side: int) -> bool:
        return top_left in self._fitting(side)

    def _fitting(self, side: int) -> frozenset[Square]:
        """Os cantos onde cabe um espaço de `side`: contados uma vez por tamanho, porque a
        busca de caminho pergunta isso milhares de vezes."""
        if side not in self._fits:
            found: set[Square] = set()
            middle = CELLS // 2
            for floor, layer in enumerate(self.layers):
                centers = (
                    layer.ground[middle::CELLS, middle::CELLS]
                    & ~layer.step[middle::CELLS, middle::CELLS]
                )
                free = np.asarray(centers[: self.rows, : self.columns], dtype=np.int32)
                total = np.pad(free.cumsum(0).cumsum(1), ((1, 0), (1, 0)))
                window = (
                    total[side:, side:]
                    - total[:-side, side:]
                    - total[side:, :-side]
                    + total[:-side, :-side]
                )
                rows, columns = np.nonzero(window == side * side)
                found.update((floor, int(c), int(r)) for r, c in zip(rows, columns, strict=True))
            self._fits[side] = frozenset(found)
        return self._fits[side]

    def tags(self, squares: Iterable[Square]) -> frozenset[str]:
        """As tags das zonas onde estão os quadrados."""
        return frozenset().union(*(self.zones.get(square, frozenset()) for square in squares))

    def step(self, a: Square, b: Square, side: int, low_extra: int = 0) -> int | None:
        """Quanto custa mover um espaço de `a` para o vizinho `b`; None se não passa.

        Custa 1; passar por cima de uma mureta custa `low_extra` a mais.
        """
        if not self.fits(b, side):
            return None
        start, end = center(a, side), center(b, side)
        if self._crosses(a[0], "step", start, end):
            return None
        return 1 + low_extra if self._crosses(a[0], "low", start, end) else 1

    def search(
        self,
        start: Square,
        side: int,
        budget: int,
        *,
        blocked: Callable[[Square], bool] = lambda _: False,
        extra: Callable[[Square], int] = lambda _: 0,
        low_extra: int = 0,
    ) -> dict[Square, tuple[int, Square | None]]:
        """Até onde o espaço chega com `budget` quadrados: custo e de onde veio, por canto.

        `blocked` diz onde não se pode pisar (inimigos); `extra`, o custo a mais de entrar
        num lugar (terreno difícil, vizinho de inimigo). As ligações também valem.
        """
        best: dict[Square, tuple[int, Square | None]] = {start: (0, None)}
        queue: list[tuple[int, Square]] = [(0, start)]
        while queue:
            cost, here = heapq.heappop(queue)
            if cost > best[here][0]:
                continue
            for there, base in self._neighbors(here, side, low_extra):
                if blocked(there):
                    continue
                total = cost + base + extra(there)
                if total <= budget and total < best.get(there, (budget + 1, None))[0]:
                    best[there] = (total, here)
                    heapq.heappush(queue, (total, there))
        return best

    def sight(self, a: Point, a_floor: int, b: Point, b_floor: int) -> Sight:
        """A linha de `a` a `b`. Mureta no caminho dá cobertura; parede barra.

        Entre andares, a linha só passa por uma abertura: cruza cada piso do meio onde
        ele não tem chão, e as paredes de cada andar valem no trecho dele.
        """
        if a_floor == b_floor:
            return self._sight_on(a_floor, a, b)
        (low_floor, low), (high_floor, high) = sorted(((a_floor, a), (b_floor, b)))
        floors = high_floor - low_floor
        points = [low]
        for number in range(low_floor + 1, high_floor + 1):
            t = (number - low_floor - EYE) / floors
            crossing = (low[0] + (high[0] - low[0]) * t, low[1] + (high[1] - low[1]) * t)
            if self._has_ground(number, crossing):
                return "blocked"
            points.append(crossing)
        points.append(high)
        worst: Sight = "clear"
        for offset, (start, end) in enumerate(pairwise(points)):
            seen = self._sight_on(low_floor + offset, start, end)
            if seen == "blocked":
                return "blocked"
            if seen == "cover":
                worst = "cover"
        return worst

    def _sight_on(self, floor: int, a: Point, b: Point) -> Sight:
        if self._crosses(floor, "sight", a, b):
            return "blocked"
        return "cover" if self._crosses(floor, "low", a, b) else "clear"

    def _neighbors(self, here: Square, side: int, low_extra: int) -> Iterator[tuple[Square, int]]:
        floor, column, row = here
        for dx, dy in STEPS:
            there = (floor, column + dx, row + dy)
            cost = self.step(here, there, side, low_extra)
            if cost is not None:
                yield there, cost
        for link in self.links:
            for end, other in ((link.a, link.b), (link.b, link.a)):
                if end == here and self.fits(other, side):
                    yield other, link.cost

    def _has_ground(self, floor: int, p: Point) -> bool:
        ground = self.layers[floor].ground
        row, column = int(p[1] * CELLS), int(p[0] * CELLS)
        if not (0 <= row < ground.shape[0] and 0 <= column < ground.shape[1]):
            return False
        return bool(ground[row, column])

    def _crosses(self, floor: int, kind: str, a: Point, b: Point) -> bool:
        """A reta de `a` a `b`, em quadrados, passa por alguma célula do tipo `kind`
        (`step`, `sight` ou `low`)? As paredes não mudam na luta: cada reta se conta uma vez.
        """
        layer = self.layers[floor]
        if not layer.marked[kind]:
            return False
        key = (floor, kind, a, b) if a <= b else (floor, kind, b, a)
        found = self._lines.get(key)
        if found is None:
            found = _line_hits(getattr(layer, kind), a, b)
            self._lines[key] = found
        return found


def _line_hits(cells: np.ndarray, a: Point, b: Point) -> bool:
    rows, columns = cells.shape
    count = max(int(math.dist(a, b) * CELLS / SAMPLE), 1)
    for i in range(count + 1):
        t = i / count
        row = min(max(int((a[1] + (b[1] - a[1]) * t) * CELLS), 0), rows - 1)
        column = min(max(int((a[0] + (b[0] - a[0]) * t) * CELLS), 0), columns - 1)
        if cells[row, column]:
            return True
    return False


def _segment_distance(
    x: np.ndarray, y: np.ndarray, ax: float, ay: float, bx: float, by: float
) -> np.ndarray:
    dx, dy = bx - ax, by - ay
    length = dx * dx + dy * dy
    t = np.zeros_like(x) if length == 0 else ((x - ax) * dx + (y - ay) * dy) / length
    t = np.clip(t, 0, 1)
    return np.hypot(x - (ax + t * dx), y - (ay + t * dy))


def _ground_cells(ground: Ground, x: np.ndarray, y: np.ndarray) -> np.ndarray:
    if ground.solid is None:
        return np.ones_like(x, dtype=bool)
    rows = np.minimum((y / CELL).astype(int), ground.solid.shape[0] - 1)
    columns = np.minimum((x / CELL).astype(int), ground.solid.shape[1] - 1)
    return np.asarray(ground.solid[rows, columns], dtype=bool)


def _zone_squares(zone: Zone, floor: int, columns: int, rows: int) -> Iterator[Square]:
    """Os quadrados com o centro dentro da zona (docs/06 §1, "Tags no espaço")."""
    for row in range(rows):
        for column in range(columns):
            p = ((column + 0.5) * SQUARE, (row + 0.5) * SQUARE)
            if zone.center is not None and zone.radius is not None:
                inside = math.dist(p, zone.center) <= zone.radius
            else:
                inside = inside_polygon(p, zone.points)
            if inside:
                yield floor, column, row


def _prop_squares(
    placed: PlacedProp, prop: PropDef, floor: int, columns: int, rows: int
) -> Iterator[Square]:
    """O quadrado do centro do objeto e os que têm o centro dentro dele."""
    yield _square_at(floor, placed.at)
    reach = math.ceil(max(prop.size) / SQUARE)
    _, column, row = _square_at(floor, placed.at)
    for r in range(max(row - reach, 0), min(row + reach + 1, rows)):
        for c in range(max(column - reach, 0), min(column + reach + 1, columns)):
            middle = ((c + 0.5) * SQUARE, (r + 0.5) * SQUARE)
            if inside_box(middle, placed.at, prop.size, placed.rotation):
                yield floor, c, r


def _square_at(floor: int, p: Point) -> Square:
    return floor, int(p[0] / SQUARE), int(p[1] / SQUARE)
