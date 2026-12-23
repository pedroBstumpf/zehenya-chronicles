"""Portas, baús, alavancas e moradores: o que o líder usa na exploração (docs/14 §2).

**O estado de cada coisa é uma flag** do `GameState`: `"<mapa>.<id>"`, ou a `flag` que
a porta cita. A flag diz que a coisa saiu do estado em que o mapa a pôs: porta fechada
no mapa, com a flag, está aberta; porta aberta no mapa, com a flag, está fechada; baú
e alavanca com a flag estão abertos ou puxados. Assim:

- uma alavanca e um portão com a mesma flag mudam juntos, e um diálogo também pode
  abrir o portão, com `set_flag`;
- os diálogos sabem o que já aconteceu com `has_flag`, sem tipo novo de condição;
- o save (F1-06) guarda tudo isso junto com as outras flags.

Porta trancada (`locked`) não abre com a mão, só pelo que muda a flag dela. Baú
(`use: "open"`) abre uma vez e dá os `items` que guarda, uma vez só; alavanca (`"toggle"`)
vai e volta. Morador também é alvo: usá-lo é conversar, e quem abre o diálogo é a cena.

Tudo em metros. A distância conta da borda do token até a coisa (`reach`).
"""

import math
from collections.abc import Iterator, Mapping, Sequence
from dataclasses import dataclass
from typing import Literal

from zehenya.domain.items import ItemDef
from zehenya.domain.map_editing import distance_to_segment
from zehenya.domain.maps import MapDef, Place, PlacedProp, Point, PropDef, Wall
from zehenya.domain.movement import inside_box
from zehenya.domain.state import GameState
from zehenya.domain.vocabulary import ClearFlag, GiveItem, SetFlag, apply_effects

TargetKind = Literal["door", "prop", "npc"]
Notice = Literal["locked", "blocked"]
# O que usar faz agora: a tela diz isso antes, para o jogador saber o que vai acontecer.
Verb = Literal["door_open", "door_close", "open", "toggle", "talk"]
# Até onde da linha da porta um clique ainda é na porta.
DOOR_CLICK = 0.4
# Quem vai até uma porta para a este tanto além do próprio raio, do seu lado dela.
DOOR_APPROACH = 0.3


@dataclass(frozen=True)
class Npc:
    """Um morador parado neste mapa (até a rotina, na F3-01)."""

    id: str
    place: Place


@dataclass(frozen=True)
class Target:
    """Algo que se usa: a porta (pelo meio dela), o objeto vivo ou o morador."""

    kind: TargetKind
    id: str
    floor: int
    at: Point


@dataclass(frozen=True)
class Used:
    """O que resultou de usar: o estado novo, um aviso e o texto do objeto, se houver.
    `found`: os itens que o baú deu."""

    state: GameState
    notice: Notice | None = None
    text_key: str | None = None
    found: tuple[str, ...] = ()


class Interactions:
    def __init__(
        self,
        game_map: MapDef,
        props: Mapping[str, PropDef],
        npcs: Sequence[Npc] = (),
        *,
        radius: float,
        reach: float,
        items: Mapping[str, ItemDef] | None = None,
    ) -> None:
        """`radius`: o dos tokens. `reach`: metros da borda do token até a coisa. `items`:
        as Cartas de Item, para o que os baús dão."""
        self.map = game_map
        self._props = props
        self._items = items
        self._npcs = tuple(npcs)
        self._radius = radius
        self._reach = reach
        self._doors = {
            wall.id: (number, wall)
            for number, floor in enumerate(game_map.floors)
            for wall in floor.walls
            if wall.kind == "door"
        }
        self._placed = {
            placed.id: (number, placed)
            for number, floor in enumerate(game_map.floors)
            for placed in floor.props
            if props[placed.prop].use is not None
        }

    # Estado.

    def flag(self, item_id: str) -> str:
        """A flag que guarda o estado da coisa: a da porta, se ela cita uma."""
        door = self._doors.get(item_id)
        if door is not None and door[1].flag is not None:
            return door[1].flag
        return f"{self.map.id}.{item_id}"

    def is_open(self, wall: Wall, state: GameState) -> bool:
        return wall.open != (self.flag(wall.id) in state.flags)

    def is_used(self, placed: PlacedProp, state: GameState) -> bool:
        return self.flag(placed.id) in state.flags

    def used_props(self, state: GameState) -> frozenset[str]:
        """Os objetos vivos que se mostram usados: baú aberto, alavanca puxada."""
        return frozenset(
            i for i, (_, placed) in self._placed.items() if self.is_used(placed, state)
        )

    def live_map(self, state: GameState) -> MapDef:
        """O mapa com as portas como o estado diz: é ele que o movimento e a visão usam.
        Sem os objetos que uma luta destruiu, como o barril que explodiu."""
        floors = []
        for floor in self.map.floors:
            walls = tuple(
                wall.model_copy(update={"open": self.is_open(wall, state)})
                if wall.kind == "door"
                else wall
                for wall in floor.walls
            )
            props = tuple(p for p in floor.props if gone_flag(self.map.id, p.id) not in state.flags)
            floors.append(floor.model_copy(update={"walls": walls, "props": props}))
        return self.map.model_copy(update={"floors": tuple(floors)})

    # Alvos.

    def nearest(self, place: Place, state: GameState) -> Target | None:
        """O alvo mais perto do token em `place`, ao alcance, no mesmo andar."""
        found = [
            (gap, target)
            for target in self._targets(state)
            if target.floor == place.floor and (gap := self._gap(target, place.at)) <= self._reach
        ]
        return min(found, key=lambda item: item[0])[1] if found else None

    def in_reach(self, target: Target, place: Place) -> bool:
        return target.floor == place.floor and self._gap(target, place.at) <= self._reach

    def at_point(self, floor: int, point: Point, state: GameState) -> Target | None:
        """O alvo sob um clique: na linha da porta, na caixa do objeto, no token."""
        for target in self._targets(state):
            if target.floor != floor:
                continue
            if target.kind == "door":
                a, b = self._door_line(target.id)
                hit = distance_to_segment(point, a, b) <= DOOR_CLICK
            elif target.kind == "prop":
                placed = self._placed[target.id][1]
                size = self._props[placed.prop].size
                hit = inside_box(point, placed.at, size, placed.rotation)
            else:
                hit = math.dist(point, target.at) <= self._radius
            if hit:
                return target
        return None

    def approach(self, target: Target, start: Point) -> Point:
        """Aonde ir para usar o alvo. Na porta, ao lado dela que fica do lado de `start`."""
        if target.kind != "door":
            return target.at
        (ax, ay), (bx, by) = self._door_line(target.id)
        length = math.hypot(bx - ax, by - ay) or 1.0
        nx, ny = -(by - ay) / length, (bx - ax) / length
        mx, my = target.at
        side = 1.0 if (start[0] - mx) * nx + (start[1] - my) * ny >= 0 else -1.0
        away = (self._radius + DOOR_APPROACH) * side
        return mx + nx * away, my + ny * away

    # Usar.

    def verb(self, target: Target, state: GameState) -> Verb:
        """O que usar o alvo faz agora: abrir ou fechar a porta, abrir, usar, conversar."""
        if target.kind == "door":
            wall = self._doors[target.id][1]
            return "door_close" if self.is_open(wall, state) else "door_open"
        if target.kind == "prop":
            placed = self._placed[target.id][1]
            return self._props[placed.prop].use or "toggle"
        return "talk"

    def use(self, target: Target, state: GameState, tokens: Sequence[Place]) -> Used:
        """Usa a porta ou o objeto. `tokens`: onde estão todos, para a porta não fechar neles.

        Morador não muda nada aqui: a conversa é da cena.
        """
        if target.kind == "door":
            floor, wall = self._doors[target.id]
            if wall.locked:
                return Used(state, "locked")
            a, b = self._door_line(target.id)
            in_doorway = any(
                t.floor == floor and distance_to_segment(t.at, a, b) < self._radius for t in tokens
            )
            if self.is_open(wall, state) and in_doorway:
                return Used(state, "blocked")
            return Used(_toggled(state, self.flag(wall.id)))
        if target.kind == "prop":
            placed = self._placed[target.id][1]
            state = _toggled(state, self.flag(placed.id))
            looted = f"{self.flag(placed.id)}.looted"
            if not placed.items or looted in state.flags:
                return Used(state, text_key=placed.text_key)
            gifts = [GiveItem(type="give_item", item=i) for i in placed.items]
            state = apply_effects(
                [*gifts, SetFlag(type="set_flag", flag=looted)], state, items=self._items
            )
            return Used(state, text_key=placed.text_key, found=placed.items)
        return Used(state)

    # Cálculo.

    def _targets(self, state: GameState) -> Iterator[Target]:
        for door_id, (floor, wall) in self._doors.items():
            if len(wall.points) >= 2:
                a, b = wall.points[0], wall.points[-1]
                yield Target("door", door_id, floor, ((a[0] + b[0]) / 2, (a[1] + b[1]) / 2))
        for placed_id, (floor, placed) in self._placed.items():
            once = self._props[placed.prop].use == "open"
            if not (once and self.is_used(placed, state)):
                yield Target("prop", placed_id, floor, placed.at)
        for npc in self._npcs:
            yield Target("npc", npc.id, npc.place.floor, npc.place.at)

    def _gap(self, target: Target, at: Point) -> float:
        if target.kind == "door":
            a, b = self._door_line(target.id)
            return distance_to_segment(at, a, b) - self._radius
        if target.kind == "prop":
            placed = self._placed[target.id][1]
            size = self._props[placed.prop].size
            return _box_distance(at, placed.at, size, placed.rotation) - self._radius
        return math.dist(at, target.at) - 2 * self._radius

    def _door_line(self, door_id: str) -> tuple[Point, Point]:
        points = self._doors[door_id][1].points
        return points[0], points[-1]


def gone_flag(map_id: str, prop_id: str) -> str:
    """A flag do objeto que uma luta destruiu: ele não volta ao mapa."""
    return f"{map_id}.{prop_id}.gone"


def _toggled(state: GameState, flag: str) -> GameState:
    effect = ClearFlag(type="clear_flag", flag=flag) if flag in state.flags else None
    return apply_effects([effect or SetFlag(type="set_flag", flag=flag)], state)


def _box_distance(p: Point, center: Point, size: Point, rotation: float) -> float:
    """Distância de `p` ao retângulo girado de uma peça; zero dentro dele."""
    angle = math.radians(-rotation)
    dx, dy = p[0] - center[0], p[1] - center[1]
    x = dx * math.cos(angle) - dy * math.sin(angle)
    y = dx * math.sin(angle) + dy * math.cos(angle)
    return math.hypot(max(abs(x) - size[0] / 2, 0.0), max(abs(y) - size[1] / 2, 0.0))
