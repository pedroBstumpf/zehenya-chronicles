"""Caminhos na malha interna de 25 cm, em todos os andares (docs/14 §4).

Uma célula é **livre** se tem chão e nenhuma parede a menos de um raio de token do seu
centro. O caminho do clique é um A*: anda pelas células livres, nas 8 direções, e
troca de andar pelas ligações. Depois, os passos em linha reta viram um só, para o token
não andar em zigue-zague.
"""

import heapq
import math
from collections.abc import Mapping, Sequence
from dataclasses import dataclass

import numpy as np

from zehenya.domain.maps import Link, MapDef, Place, Point, PropDef
from zehenya.domain.movement import BLOCKS_STEP, CELL, Ground, Obstacle, floor_obstacles

Cell = tuple[int, int, int]  # andar, linha, coluna
# Passar por cima de mureta custa o dobro, como no combate custa mais (docs/14 §2).
LOW_WALL_COST = 2.0
DIAGONAL = math.sqrt(2)
NEIGHBORS = (
    (-1, 0, 1.0),
    (1, 0, 1.0),
    (0, -1, 1.0),
    (0, 1, 1.0),
    (-1, -1, DIAGONAL),
    (-1, 1, DIAGONAL),
    (1, -1, DIAGONAL),
    (1, 1, DIAGONAL),
)


@dataclass(frozen=True)
class Waypoint:
    """Um ponto do caminho. Com `link`, ali se toma essa ligação."""

    floor: int
    at: Point
    link: str | None = None


class Navigator:
    def __init__(
        self,
        game_map: MapDef,
        props: Mapping[str, PropDef],
        grounds: Sequence[Ground],
        radius: float,
    ) -> None:
        """`grounds[i]`: o chão do andar `i`. `radius`: o do token."""
        self.map = game_map
        self.radius = radius
        self.grounds = tuple(grounds)
        self.obstacles = tuple(floor_obstacles(floor, props) for floor in game_map.floors)
        self.columns = math.ceil(game_map.size[0] / CELL)
        self.rows = math.ceil(game_map.size[1] / CELL)
        self.free: list[np.ndarray] = []
        self.cost: list[np.ndarray] = []
        for number in range(len(game_map.floors)):
            free, cost = self._grid(number)
            self.free.append(free)
            self.cost.append(cost)
        # As pontas de cada ligação, na célula livre mais perto, e o salto entre elas.
        self._link_cells: dict[str, tuple[Cell, Cell]] = {}
        self._ends: dict[Cell, list[tuple[Cell, float]]] = {}
        for link in game_map.links:
            a, b = self._link_cell(link.from_), self._link_cell(link.to)
            if a is None or b is None:
                continue
            self._link_cells[link.id] = (a, b)
            # O custo nunca é menor que a distância no plano: o A* continua certo.
            jump = max(math.dist(link.from_.at, link.to.at), 1.0) / CELL
            self._ends.setdefault(a, []).append((b, jump))
            self._ends.setdefault(b, []).append((a, jump))

    def is_free(self, floor: int, p: Point) -> bool:
        row, column = self._cell(p)
        return bool(self.free[floor][row, column])

    def nearest_free(self, floor: int, p: Point) -> Point | None:
        """A célula livre mais perto de `p` no andar, ou None se o andar não tem nenhuma."""
        if self.is_free(floor, p):
            return p
        rows, columns = np.nonzero(self.free[floor])
        if len(rows) == 0:
            return None
        centers_x, centers_y = (columns + 0.5) * CELL, (rows + 0.5) * CELL
        best = int(np.argmin((centers_x - p[0]) ** 2 + (centers_y - p[1]) ** 2))
        return float(centers_x[best]), float(centers_y[best])

    def landing(self, floor: int, p: Point) -> Place:
        """Onde cai quem pula de `floor` em `p`: no primeiro andar de baixo com chão ali."""
        below = next(
            (n for n in range(floor - 1, 0, -1) if self.grounds[n].at(p)),
            0,
        )
        return Place(floor=below, at=self.nearest_free(below, p) or p)

    def path(self, start: Place, goal: Place) -> list[Waypoint] | None:
        """O caminho mais curto de `start` a `goal`, ou None se não há.

        Destino bloqueado vira a célula livre mais perto dele, no mesmo andar.
        """
        target = self.nearest_free(goal.floor, goal.at)
        if target is None:
            return None
        origin = self.nearest_free(start.floor, start.at) or start.at
        first = (start.floor, *self._cell(origin))
        last = (goal.floor, *self._cell(target))
        cells = self._search(first, last)
        if cells is None:
            return None
        points = [Waypoint(f, self._center(r, c)) for f, r, c in cells]
        points = self._mark_links(points)
        points[-1] = Waypoint(goal.floor, target)
        return self._straighten(start, points)

    def reachable(self, start: Place) -> set[Cell]:
        """Todas as células que se alcançam de `start`, como confere o check_content."""
        origin = (start.floor, *self._cell(start.at))
        seen = {origin}
        frontier = [origin]
        while frontier:
            cell = frontier.pop()
            for nxt, _ in self._neighbors(cell):
                if nxt not in seen:
                    seen.add(nxt)
                    frontier.append(nxt)
        return seen

    def cell_of(self, place: Place) -> Cell:
        return (place.floor, *self._cell(place.at))

    # Malha.

    def _grid(self, floor: int) -> tuple[np.ndarray, np.ndarray]:
        xs = (np.arange(self.columns) + 0.5) * CELL
        ys = (np.arange(self.rows) + 0.5) * CELL
        x, y = np.meshgrid(xs, ys)
        width, height = self.map.size
        free = (x >= self.radius) & (x <= width - self.radius)
        free &= (y >= self.radius) & (y <= height - self.radius)
        solid = self.grounds[floor].solid
        if solid is not None:
            free &= solid[: self.rows, : self.columns]
        cost = np.ones_like(x)
        for obstacle in self.obstacles[floor]:
            near = _distance(x, y, obstacle) < self.radius
            if obstacle.kind in BLOCKS_STEP:
                free &= ~near
            elif obstacle.kind == "low":
                cost[near] = LOW_WALL_COST
        return free, cost

    def _cell(self, p: Point) -> tuple[int, int]:
        row = min(max(int(p[1] / CELL), 0), self.rows - 1)
        column = min(max(int(p[0] / CELL), 0), self.columns - 1)
        return row, column

    @staticmethod
    def _center(row: int, column: int) -> Point:
        return (column + 0.5) * CELL, (row + 0.5) * CELL

    def _link_cell(self, place: Place) -> Cell | None:
        at = self.nearest_free(place.floor, place.at)
        return None if at is None else (place.floor, *self._cell(at))

    def _neighbors(self, cell: Cell) -> list[tuple[Cell, float]]:
        floor, row, column = cell
        free, cost = self.free[floor], self.cost[floor]
        found = []
        for dr, dc, step in NEIGHBORS:
            r, c = row + dr, column + dc
            if not (0 <= r < self.rows and 0 <= c < self.columns) or not free[r, c]:
                continue
            # Na diagonal, as duas células do lado também precisam estar livres.
            if dr and dc and not (free[row + dr, column] and free[row, column + dc]):
                continue
            found.append(((floor, r, c), step * float(cost[r, c])))
        found += self._ends.get(cell, [])
        return found

    def _search(self, first: Cell, last: Cell) -> list[Cell] | None:
        def guess(cell: Cell) -> float:
            dr, dc = abs(cell[1] - last[1]), abs(cell[2] - last[2])
            return max(dr, dc) + (DIAGONAL - 1) * min(dr, dc)

        best = {first: 0.0}
        came: dict[Cell, Cell] = {}
        queue = [(guess(first), 0.0, first)]
        while queue:
            _, spent, cell = heapq.heappop(queue)
            if cell == last:
                route = [cell]
                while cell in came:
                    cell = came[cell]
                    route.append(cell)
                return route[::-1]
            if spent > best.get(cell, math.inf):
                continue
            for nxt, step in self._neighbors(cell):
                total = spent + step
                if total < best.get(nxt, math.inf):
                    best[nxt] = total
                    came[nxt] = cell
                    heapq.heappush(queue, (total + guess(nxt), total, nxt))
        return None

    def _mark_links(self, points: list[Waypoint]) -> list[Waypoint]:
        """Onde o caminho troca de andar, a ponta de cá vira a da ligação, com o id dela."""
        marked = list(points)
        for index in range(len(points) - 1):
            here, there = points[index], points[index + 1]
            if here.floor == there.floor:
                continue
            link = self._link_between(here, there)
            if link is not None:
                start, end = (
                    (link.from_, link.to)
                    if link.from_.floor == here.floor
                    else (
                        link.to,
                        link.from_,
                    )
                )
                marked[index] = Waypoint(here.floor, start.at, link.id)
                marked[index + 1] = Waypoint(there.floor, end.at)
        return marked

    def _link_between(self, here: Waypoint, there: Waypoint) -> Link | None:
        a, b = (here.floor, *self._cell(here.at)), (there.floor, *self._cell(there.at))
        for link in self.map.links:
            if set(self._link_cells.get(link.id, ())) == {a, b}:
                return link
        return None

    def _straighten(self, start: Place, points: list[Waypoint]) -> list[Waypoint]:
        """Pula os pontos do meio enquanto a reta até o mais longe passa só por células livres."""
        result: list[Waypoint] = []
        anchor = Waypoint(start.floor, start.at)
        index = 0
        while index < len(points):
            if points[index].floor != anchor.floor:
                anchor = points[index]
                result.append(anchor)
                index += 1
                continue
            far = index
            while (
                far + 1 < len(points)
                and points[far + 1].floor == anchor.floor
                and points[far].link is None
                and self._clear(anchor.floor, anchor.at, points[far + 1].at)
            ):
                far += 1
            anchor = points[far]
            result.append(anchor)
            index = far + 1
        return result

    def _clear(self, floor: int, a: Point, b: Point) -> bool:
        steps = max(1, math.ceil(math.dist(a, b) / (CELL / 2)))
        free, cost = self.free[floor], self.cost[floor]
        for i in range(steps + 1):
            t = i / steps
            row, column = self._cell((a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t))
            if not free[row, column] or cost[row, column] > 1:
                return False
        return True


def _distance(x: np.ndarray, y: np.ndarray, obstacle: Obstacle) -> np.ndarray:
    """Distância de cada centro de célula à borda da cápsula, de uma vez (numpy)."""
    (ax, ay), (bx, by) = obstacle.a, obstacle.b
    dx, dy = bx - ax, by - ay
    length = dx * dx + dy * dy
    t = np.zeros_like(x) if length == 0 else np.clip(((x - ax) * dx + (y - ay) * dy) / length, 0, 1)
    return np.hypot(x - (ax + t * dx), y - (ay + t * dy)) - obstacle.radius
