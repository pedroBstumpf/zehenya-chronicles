"""Visão e memória do grupo, em cada andar (docs/14 §3 e §5).

**No mesmo andar**: o polígono de visão, como no VTT. Lança um raio para cada ponta de
parede (e dois ao lado, para passar pelas quinas), mais 64 em volta, para a borda do
alcance. Cada raio para na parede mais perto. Com numpy, todos de uma vez.

O polígono vira uma grade de células de 25 cm, a mesma malha do movimento. Ele é
**estrelado**: todo ponto dele se vê do centro. Então uma célula está dentro se a
distância dela ao centro é menor que a do polígono no mesmo ângulo: uma conta por
célula, sem percorrer as arestas.

**Nos andares de baixo**: a **linha do olho**. Um ponto lá embaixo é visto se a reta
que sai do olho (1,6 m acima do piso) até ele cruza cada piso do meio numa abertura, e
se as paredes de lá não o escondem. Com 3 m entre andares, a reta cruza o primeiro
piso a 35% do caminho: da ponte não se vê o que está logo embaixo dela.

Quem está embaixo não revela o andar de cima. Entre tokens, a conta parte sempre de
quem está em cima: se A vê B, B vê A.
"""

import base64
import math
import zlib
from collections.abc import Mapping, Sequence
from dataclasses import dataclass

import numpy as np
from pydantic import BaseModel, ConfigDict, Field

from zehenya.domain.maps import MapDef, Place, Point, PropDef, WallKind
from zehenya.domain.movement import CELL, Ground, Obstacle, floor_obstacles

# Tipos que barram a vista (docs/14 §2). Janela e mureta deixam ver; porta aberta nem conta.
BLOCKS_SIGHT: frozenset[WallKind] = frozenset({"wall", "foliage", "door"})
# Raios em volta, para a borda do alcance, e o desvio dos raios ao lado de cada quina.
RANGE_RAYS = 64
EPSILON = 1e-4
# Lados do polígono que imita uma parede redonda ou a ponta de uma peça: com células
# de 25 cm, 16 bastam, e cada lado a menos poupa três raios.
CIRCLE_SIDES = 16
PARALLEL = 1e-12
# Células de onde a visão fica guardada para `sees`; passou disso, recomeça.
ASKED_LIMIT = 256

Watcher = tuple[Place, float]  # onde está e até onde enxerga, em metros


class VisionRules(BaseModel):
    """`data/rules/vision.json`: alcance de dia e altura do olho, em metros."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    sight_range: float = Field(gt=0)
    eye_height: float = Field(gt=0)


@dataclass(frozen=True)
class View:
    """Polígono de visão em coordenadas polares: o ângulo de cada raio e até onde foi."""

    origin: Point
    angles: np.ndarray
    distances: np.ndarray

    def points(self) -> list[Point]:
        xs, ys = self._corners()
        ox, oy = self.origin
        return [(float(ox + x), float(oy + y)) for x, y in zip(xs, ys, strict=True)]

    def contains(self, theta: np.ndarray, distance: np.ndarray) -> np.ndarray:
        """Quais pontos estão dentro, dados o ângulo e a distância de cada um até a origem.

        Serve porque o polígono é estrelado: basta comparar com a borda no mesmo ângulo.
        """
        count = len(self.angles)
        # Os dois raios em volta do ângulo do ponto: a aresta entre eles é a borda ali.
        i = (np.searchsorted(self.angles, theta, side="right") - 1) % count
        j = (i + 1) % count
        xs, ys = self._corners()
        ax, ay = xs[i], ys[i]
        ex, ey = xs[j] - ax, ys[j] - ay
        denom = np.cos(theta) * ey - np.sin(theta) * ex
        parallel = np.abs(denom) <= PARALLEL
        # Até onde o raio do ponto vai antes de cruzar a aresta.
        border = np.where(
            parallel,
            np.maximum(self.distances[i], self.distances[j]),
            (ax * ey - ay * ex) / np.where(parallel, 1.0, denom),
        )
        return np.asarray(distance <= border + 1e-9)

    def _corners(self) -> tuple[np.ndarray, np.ndarray]:
        """As pontas dos raios, a partir da origem."""
        return np.cos(self.angles) * self.distances, np.sin(self.angles) * self.distances


@dataclass(frozen=True)
class Patch:
    """Pedaço visível de um andar: o canto (linha, coluna) e a grade dali em diante."""

    top: int
    left: int
    cells: np.ndarray


def sight_segments(obstacles: Sequence[Obstacle]) -> np.ndarray:
    """As paredes que barram a vista, como segmentos `[ax, ay, bx, by]`.

    Linha de parede é ela mesma; parede redonda e peça com `wall` viram o contorno.
    """
    found: list[tuple[float, float, float, float]] = []
    for obstacle in obstacles:
        if obstacle.kind not in BLOCKS_SIGHT:
            continue
        if obstacle.radius == 0:
            found.append((*obstacle.a, *obstacle.b))
            continue
        outline = _outline(obstacle)
        found += [(*p, *q) for p, q in zip(outline, outline[1:] + outline[:1], strict=True)]
    return np.array(found, dtype=float).reshape(-1, 4)


def visibility_polygon(origin: Point, reach: float, segments: np.ndarray) -> View:
    """Polígono visível a partir de `origin`, até `reach` metros."""
    ox, oy = origin
    near = segments[_distance_to_segments(origin, segments) < reach]
    angles = np.linspace(-math.pi, math.pi, RANGE_RAYS, endpoint=False)
    if len(near):
        ends = near.reshape(-1, 2)
        corners = np.arctan2(ends[:, 1] - oy, ends[:, 0] - ox)
        angles = np.concatenate([angles, corners - EPSILON, corners, corners + EPSILON])
    angles = np.sort((angles + math.pi) % (2 * math.pi) - math.pi)
    distances = np.full(len(angles), float(reach))
    if len(near):
        dx, dy = np.cos(angles)[:, None], np.sin(angles)[:, None]
        sx, sy = near[:, 2] - near[:, 0], near[:, 3] - near[:, 1]
        qx, qy = near[:, 0] - ox, near[:, 1] - oy
        denom = dx * sy - dy * sx
        safe = np.where(np.abs(denom) > PARALLEL, denom, 1.0)
        t = (qx * sy - qy * sx) / safe  # ao longo do raio
        u = (qx * dy - qy * dx) / safe  # ao longo da parede, de 0 a 1
        hit = (np.abs(denom) > PARALLEL) & (t >= 0) & (u >= 0) & (u <= 1)
        distances = np.minimum(distances, np.where(hit, t, np.inf).min(axis=1))
    return View(origin, angles, distances)


class Sight:
    def __init__(
        self,
        game_map: MapDef,
        props: Mapping[str, PropDef],
        grounds: Sequence[Ground],
        *,
        eye_height: float,
        floor_height: float,
    ) -> None:
        """`grounds[i]`: o chão do andar `i`, onde não há abertura."""
        self.rows = math.ceil(game_map.size[1] / CELL)
        self.columns = math.ceil(game_map.size[0] / CELL)
        self._eye = eye_height
        self._height = floor_height
        self._segments = [
            sight_segments(floor_obstacles(floor, props)) for floor in game_map.floors
        ]
        self._open = [self._openings(ground) for ground in grounds]
        self._templates: dict[float, tuple[np.ndarray, ...]] = {}
        self._patches: dict[tuple[int, int, int, float], dict[int, Patch]] = {}
        self._asked: dict[tuple[int, int, int, float], dict[int, Patch]] = {}
        self._keys: tuple[tuple[int, int, int, float], ...] = ()
        self._grids: list[np.ndarray] = []

    @property
    def shape(self) -> tuple[int, int]:
        """Linhas e colunas da grade de cada andar."""
        return self.rows, self.columns

    def visible(self, watchers: Sequence[Watcher]) -> list[np.ndarray]:
        """O que o grupo vê agora, uma grade por andar: a soma de todos (docs/14 §5).

        Devolve a mesma lista enquanto ninguém muda de célula: quem desenha sabe que
        nada mudou sem comparar as grades.
        """
        keys = tuple(self._key(place, reach) for place, reach in watchers)
        if keys == self._keys and self._grids:
            return self._grids
        self._patches = {key: self._patches_of(key) for key in keys}
        grids = [np.zeros(self.shape, dtype=bool) for _ in self._segments]
        for key in keys:
            for floor, patch in self._patches[key].items():
                rows, columns = patch.cells.shape
                area = grids[floor][patch.top : patch.top + rows, patch.left : patch.left + columns]
                area |= patch.cells
        self._keys, self._grids = keys, grids
        return grids

    def sees(self, watchers: Sequence[Watcher], target: Place, radius: float) -> bool:
        """Algum deles vê alguma parte do token em `target`? `radius`: o dos tokens.

        Com o token acima de quem olha, a conta parte do token: a visão é simétrica.
        """
        for place, reach in watchers:
            top, bottom = (place, target) if target.floor <= place.floor else (target, place)
            patch = self._patches_of(self._key(top, reach)).get(bottom.floor)
            if patch is not None and _touches(patch, bottom.at, radius):
                return True
        return False

    # Cálculo.

    def _key(self, place: Place, reach: float) -> tuple[int, int, int, float]:
        row = min(max(int(place.at[1] / CELL), 0), self.rows - 1)
        column = min(max(int(place.at[0] / CELL), 0), self.columns - 1)
        return place.floor, row, column, reach

    def _patches_of(self, key: tuple[int, int, int, float]) -> dict[int, Patch]:
        """O que se vê de uma célula, guardado: o mapa não muda enquanto o `Sight` existe,
        e a luta pergunta a cada quadro quem o grupo vê."""
        found = self._patches.get(key) or self._asked.get(key)
        if found is None:
            if len(self._asked) >= ASKED_LIMIT:
                self._asked.clear()
            found = self._asked[key] = self._watch(key)
        return found

    def _watch(self, key: tuple[int, int, int, float]) -> dict[int, Patch]:
        """O que se vê do centro de uma célula: no próprio andar e nos de baixo."""
        floor, row, column, reach = key
        origin = ((column + 0.5) * CELL, (row + 0.5) * CELL)
        span = math.ceil(reach / CELL)
        top, left = max(row - span, 0), max(column - span, 0)
        bottom, right = min(row + span + 1, self.rows), min(column + span + 1, self.columns)
        # O molde em volta da célula, recortado onde passa da borda do mapa.
        window = np.s_[
            top - row + span : bottom - row + span, left - column + span : right - column + span
        ]
        dx, dy, theta, distance = (part[window] for part in self._template(reach))
        in_reach = distance <= reach

        def seen_on(number: int) -> np.ndarray:
            view = visibility_polygon(origin, reach, self._segments[number])
            return np.asarray(in_reach & view.contains(theta, distance))

        own = seen_on(floor)
        patches = {floor: Patch(top, left, own)}
        for below in range(floor - 1, -1, -1):
            seen = seen_on(below)
            depth = floor - below
            for step in range(1, depth + 1):
                # O piso do andar `floor - step + 1`, cruzado pela reta do olho até a célula.
                holes = self._open[floor - step + 1]
                if holes is None:
                    return patches
                t = (self._eye + (step - 1) * self._height) / (self._eye + depth * self._height)
                hole_rows, hole_columns = self._cells(origin[0] + t * dx, origin[1] + t * dy)
                seen &= holes[hole_rows, hole_columns]
                if step == 1:
                    # As paredes daqui também escondem o buraco atrás delas.
                    seen &= own[hole_rows - top, hole_columns - left]
            if not seen.any():
                break
            patches[below] = Patch(top, left, seen)
        return patches

    def _template(self, reach: float) -> tuple[np.ndarray, ...]:
        """Deslocamento, ângulo e distância de cada célula em volta de uma origem.

        A origem é sempre o centro de uma célula, então o molde é o mesmo para todas:
        é calculado uma vez por alcance.
        """
        if reach not in self._templates:
            span = math.ceil(reach / CELL)
            ys, xs = np.mgrid[-span : span + 1, -span : span + 1] * CELL
            self._templates[reach] = (xs, ys, np.arctan2(ys, xs), np.hypot(xs, ys))
        return self._templates[reach]

    def _cells(self, xs: np.ndarray, ys: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
        rows = np.clip((ys / CELL).astype(int), 0, self.rows - 1)
        columns = np.clip((xs / CELL).astype(int), 0, self.columns - 1)
        return rows, columns

    def _openings(self, ground: Ground) -> np.ndarray | None:
        """Onde o andar é aberto, na grade inteira; None se não tem abertura."""
        if ground.solid is None:
            return None
        solid = np.zeros(self.shape, dtype=bool)
        rows, columns = (
            min(self.rows, ground.solid.shape[0]),
            min(self.columns, ground.solid.shape[1]),
        )
        solid[:rows, :columns] = ground.solid[:rows, :columns]
        holes = ~solid
        return holes if holes.any() else None


class Explored:
    """A memória da névoa: um bit por célula em cada andar, o que o grupo já viu.

    Vai para o save como texto, um por andar: `"<linhas>x<colunas>:<base64>"`, com os
    bits empacotados e comprimidos. Num mapa de 60 por 40 m, poucos kB.
    """

    def __init__(self, shape: tuple[int, int], floors: int) -> None:
        self.cells = [np.zeros(shape, dtype=bool) for _ in range(floors)]

    def mark(self, visible: Sequence[np.ndarray]) -> None:
        for seen, now in zip(self.cells, visible, strict=True):
            seen |= now

    def dump(self) -> tuple[str, ...]:
        return tuple(_pack(cells) for cells in self.cells)

    @classmethod
    def restore(cls, shape: tuple[int, int], floors: int, saved: Sequence[str]) -> "Explored":
        """A memória salva. Andar de outro tamanho, porque o mapa mudou, ou texto
        estragado volta coberto: perde-se a memória, nunca o save.
        """
        explored = cls(shape, floors)
        for cells, text in zip(explored.cells, saved, strict=False):
            bits = _unpack(text, shape)
            if bits is not None:
                cells[:] = bits
        return explored


def _pack(cells: np.ndarray) -> str:
    rows, columns = cells.shape
    data = base64.b64encode(zlib.compress(np.packbits(cells).tobytes())).decode("ascii")
    return f"{rows}x{columns}:{data}"


def _unpack(text: str, shape: tuple[int, int]) -> np.ndarray | None:
    head, _, data = text.partition(":")
    if head != f"{shape[0]}x{shape[1]}":
        return None
    size = shape[0] * shape[1]
    expected = (size + 7) // 8
    try:
        # O teto no tamanho impede que um save malicioso exploda na memória.
        raw = zlib.decompressobj().decompress(base64.b64decode(data, validate=True), expected)
    except (ValueError, zlib.error):
        return None
    if len(raw) != expected:
        return None
    bits = np.unpackbits(np.frombuffer(raw, dtype=np.uint8))[:size]
    return bits.reshape(shape).astype(bool)


def _outline(obstacle: Obstacle) -> list[Point]:
    """Contorno de uma cápsula: meia-volta em cada ponta; volta inteira se for redonda."""
    (ax, ay), (bx, by), radius = obstacle.a, obstacle.b, obstacle.radius
    if (ax, ay) == (bx, by):
        return [
            (
                ax + math.cos(k * 2 * math.pi / CIRCLE_SIDES) * radius,
                ay + math.sin(k * 2 * math.pi / CIRCLE_SIDES) * radius,
            )
            for k in range(CIRCLE_SIDES)
        ]
    heading = math.atan2(by - ay, bx - ax)
    half = CIRCLE_SIDES // 2
    points: list[Point] = []
    for (cx, cy), start in (((bx, by), heading - math.pi / 2), ((ax, ay), heading + math.pi / 2)):
        for k in range(half + 1):
            angle = start + k * math.pi / half
            points.append((cx + math.cos(angle) * radius, cy + math.sin(angle) * radius))
    return points


def _distance_to_segments(p: Point, segments: np.ndarray) -> np.ndarray:
    ax, ay, bx, by = segments.T
    dx, dy = bx - ax, by - ay
    length = dx * dx + dy * dy
    t = np.clip(((p[0] - ax) * dx + (p[1] - ay) * dy) / np.where(length == 0, 1, length), 0, 1)
    return np.asarray(np.hypot(p[0] - (ax + t * dx), p[1] - (ay + t * dy)))


def _touches(patch: Patch, center: Point, radius: float) -> bool:
    """A grade vê alguma célula do token: as de centro dentro dele e a do próprio centro."""
    rows, columns = patch.cells.shape
    ys, xs = np.mgrid[patch.top : patch.top + rows, patch.left : patch.left + columns]
    inside = np.hypot((xs + 0.5) * CELL - center[0], (ys + 0.5) * CELL - center[1]) <= radius
    inside |= (ys == int(center[1] / CELL)) & (xs == int(center[0] / CELL))
    return bool((patch.cells & inside).any())
