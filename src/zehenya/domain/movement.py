"""Movimento na exploração: colisão que desliza, chão firme e queda (docs/14 §2 a §4).

O token é um círculo. Toda peça que bloqueia é uma **cápsula**: um segmento com raio.
Linha de parede é uma cápsula de raio 0; parede redonda, uma de comprimento 0; a pedra
ou o tronco de `data/props/`, uma cápsula do tamanho da peça. Assim uma só conta serve
a todas: a distância do centro do token ao segmento, menos os dois raios.

Deslizar é empurrar o token para fora da parede pela perpendicular: o que sobra do
passo segue ao longo dela.
"""

import math
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass

import numpy as np
from pydantic import BaseModel, ConfigDict, Field

from zehenya.domain.maps import Floor, LinkKind, Point, PropDef, WallKind

# Quadrado do combate (docs/14 §1) e célula da malha interna (docs/14 §4).
SQUARE = 0.75
CELL = 0.25
# Tipos que param o passo (docs/14 §2). `low` só atrasa; `foliage` não para.
BLOCKS_STEP: frozenset[WallKind] = frozenset({"wall", "window", "door"})
# Folga para o token não ficar encostado na parede e dar como colisão na conta seguinte.
SKIN = 1e-4
PUSH_ROUNDS = 4


class MovementRules(BaseModel):
    """`data/rules/movement.json`. Velocidades em quadrados por segundo, como no docs/14."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    walk_squares_per_second: float = Field(gt=0)
    run_squares_per_second: float = Field(gt=0)
    token_radius: float = Field(gt=0)
    follow_spacing: float = Field(gt=0)
    link_reach: float = Field(gt=0)
    floor_height: float = Field(gt=0)
    climb_speed: Mapping[LinkKind, float]
    low_wall_speed: float = Field(gt=0, le=1)
    edge_push_seconds: float = Field(ge=0)
    fall_seconds: float = Field(gt=0)
    fall_power_per_floor: int = Field(gt=0)

    @property
    def walk_speed(self) -> float:
        """Metros por segundo, andando."""
        return self.walk_squares_per_second * SQUARE

    @property
    def run_speed(self) -> float:
        return self.run_squares_per_second * SQUARE


@dataclass(frozen=True)
class Obstacle:
    """Cápsula: os pontos `a` e `b` e o raio em volta do segmento entre eles."""

    a: Point
    b: Point
    radius: float
    kind: WallKind

    def distance(self, p: Point) -> float:
        """Do ponto até a borda da cápsula; negativa se o ponto está dentro."""
        return math.dist(p, closest_on_segment(p, self.a, self.b)) - self.radius


def closest_on_segment(p: Point, a: Point, b: Point) -> Point:
    dx, dy = b[0] - a[0], b[1] - a[1]
    length = dx * dx + dy * dy
    if length == 0:
        return a
    t = max(0.0, min(1.0, ((p[0] - a[0]) * dx + (p[1] - a[1]) * dy) / length))
    return a[0] + t * dx, a[1] + t * dy


def capsule(
    center: Point, size: Point, rotation: float, kind: WallKind, scale: float = 1
) -> Obstacle:
    """A cápsula de uma peça: ao longo do lado maior, com a metade do lado menor de raio.

    Redonda numa pedra quase quadrada, comprida num tronco. `rotation` em graus, no
    sentido do relógio, como no mapa.
    """
    width, height = size[0] * scale, size[1] * scale
    radius = min(width, height) / 2
    half = (max(width, height) - min(width, height)) / 2
    angle = math.radians(rotation) + (0 if width >= height else math.pi / 2)
    dx, dy = math.cos(angle) * half, math.sin(angle) * half
    return Obstacle(
        (center[0] - dx, center[1] - dy), (center[0] + dx, center[1] + dy), radius, kind
    )


def floor_obstacles(floor: Floor, props: Mapping[str, PropDef]) -> tuple[Obstacle, ...]:
    """Paredes do andar e peças com `wall`, fixas ou vivas. Porta aberta não conta."""
    found: list[Obstacle] = []
    for wall in floor.walls:
        if wall.open:
            continue
        if wall.center is not None and wall.radius is not None:
            found.append(Obstacle(wall.center, wall.center, wall.radius, wall.kind))
        else:
            found += [
                Obstacle(a, b, 0.0, wall.kind)
                for a, b in zip(wall.points, wall.points[1:], strict=False)
            ]
    for stamp in floor.stamps:
        prop = props[stamp.prop]
        if prop.wall is not None:
            found.append(capsule(stamp.at, prop.size, stamp.rotation, prop.wall, stamp.scale))
    for placed in floor.props:
        prop = props[placed.prop]
        if prop.wall is not None:
            found.append(capsule(placed.at, prop.size, placed.rotation, prop.wall))
    return tuple(found)


class Ground:
    """Onde o andar tem chão, numa grade de células de 25 cm (docs/14 §1, "Abertura").

    `solid[linha, coluna]` é verdadeiro onde há chão. Sem grade, há chão em todo o mapa,
    como no andar 0. Fora do mapa, nunca há.
    """

    def __init__(self, size: Point, solid: np.ndarray | None = None) -> None:
        self.size = size
        self.solid = solid

    def at(self, p: Point) -> bool:
        if not (0 <= p[0] < self.size[0] and 0 <= p[1] < self.size[1]):
            return False
        if self.solid is None:
            return True
        row, column = int(p[1] / CELL), int(p[0] / CELL)
        rows, columns = self.solid.shape
        return bool(self.solid[min(row, rows - 1), min(column, columns - 1)])


@dataclass(frozen=True)
class Moved:
    """Onde o token parou. `at_edge`: parou na borda de uma abertura que tentou atravessar."""

    at: Point
    at_edge: bool = False


def push_out(p: Point, radius: float, obstacles: Iterable[Obstacle]) -> Point:
    """Tira o círculo de dentro das cápsulas, pela perpendicular: é o que faz deslizar."""
    blocking = [o for o in obstacles if o.kind in BLOCKS_STEP]
    x, y = p
    for _ in range(PUSH_ROUNDS):
        touched = False
        for obstacle in blocking:
            qx, qy = closest_on_segment((x, y), obstacle.a, obstacle.b)
            reach = radius + obstacle.radius
            dx, dy = x - qx, y - qy
            distance = math.hypot(dx, dy)
            if distance >= reach:
                continue
            touched = True
            if distance < 1e-9:
                # Bem em cima do segmento: sai pela perpendicular dele.
                ax, ay = obstacle.b[0] - obstacle.a[0], obstacle.b[1] - obstacle.a[1]
                length = math.hypot(ax, ay) or 1.0
                dx, dy, distance = -ay / length, ax / length, 1.0
            x, y = qx + dx / distance * (reach + SKIN), qy + dy / distance * (reach + SKIN)
        if not touched:
            break
    return x, y


def move(
    p: Point,
    delta: Point,
    radius: float,
    obstacles: Sequence[Obstacle],
    ground: Ground,
) -> Moved:
    """Anda `delta` metros, deslizando nas paredes e parando na borda das aberturas.

    O passo é dividido em pedaços menores que meio raio, para não atravessar parede fina.
    Ninguém cai por acidente: se o centro iria para uma abertura, tenta cada eixo sozinho
    (desliza pela borda) e, se nada servir, fica.
    """
    length = math.hypot(*delta)
    if length == 0:
        return Moved(p)
    pieces = max(1, math.ceil(length / (radius / 2)))
    step = (delta[0] / pieces, delta[1] / pieces)
    width, height = ground.size
    for _ in range(pieces):
        for dx, dy in (step, (step[0], 0.0), (0.0, step[1])):
            if dx == 0 and dy == 0:
                continue
            nxt = push_out((p[0] + dx, p[1] + dy), radius, obstacles)
            nxt = (
                min(max(nxt[0], radius), width - radius),
                min(max(nxt[1], radius), height - radius),
            )
            if ground.at(nxt):
                p = nxt
                break
        else:
            # Nenhum jeito de seguir sem pisar no vazio: parou na borda.
            return Moved(p, at_edge=True)
    return Moved(p)


def on_low_wall(p: Point, radius: float, obstacles: Iterable[Obstacle]) -> bool:
    """Está passando por cima de uma mureta, um tronco ou uma cerca (`low`)?"""
    return any(o.kind == "low" and o.distance(p) < radius for o in obstacles)


def inside_box(p: Point, center: Point, size: Point, rotation: float) -> bool:
    """`p` está dentro do retângulo de uma peça girada? Serve às coberturas."""
    angle = math.radians(-rotation)
    dx, dy = p[0] - center[0], p[1] - center[1]
    x = dx * math.cos(angle) - dy * math.sin(angle)
    y = dx * math.sin(angle) + dy * math.cos(angle)
    return abs(x) <= size[0] / 2 and abs(y) <= size[1] / 2


def fall_threat(floors: int, power_per_floor: int) -> int:
    """Queda (docs/14 §3): uma Ameaça de 4 de Poder por andar."""
    return floors * power_per_floor
