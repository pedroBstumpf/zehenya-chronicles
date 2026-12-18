"""As ferramentas do editor (docs/14 §6). Cada uma recebe cliques em metros do mapa.

A ferramenta não guarda o mapa: pede ao editor (`Editor`) o mapa da vez, mostra uma
prévia enquanto o mouse arrasta (`preview`) e entrega o resultado (`commit`), que vira
uma foto do histórico. As regras de editar são as funções puras de `map_editing`.
"""

import math
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass
from typing import Any, Protocol, get_args

from zehenya.domain import map_editing as edit
from zehenya.domain.map_editing import Layer, Target
from zehenya.domain.maps import (
    MAX_PAINT_TEXTURES,
    LinkKind,
    MapDef,
    Place,
    Point,
    PointKind,
    PropDef,
    WallKind,
)
from zehenya.engine.brush import SHAPES, Shape
from zehenya.scenes.map_editor.overlay import Mark, circle
from zehenya.scenes.map_editor.overlay import Shape as Line

WALL_KINDS: tuple[WallKind, ...] = get_args(WallKind)
LINK_KINDS: tuple[LinkKind, ...] = get_args(LinkKind)
POINT_KINDS: tuple[PointKind, ...] = get_args(PointKind)
TURN_STEP = 15  # graus por toque em , ou .
GROW_STEP = 1.25  # vezes por toque em [ ou ]
STRENGTH_STEP = 0.1
# O "○" não existe na fonte do editor: o desmarcado é só o espaço.
CHECKED, UNCHECKED = "● ", "  "


@dataclass(frozen=True)
class Option:
    """Uma linha do painel da direita: `key` volta em `choose`; None só informa."""

    key: str | None
    text: str


@dataclass(frozen=True)
class Ghost:
    """O asset que vai ser posto, desenhado sob o cursor."""

    image: str
    at: Point
    size: Point
    rotation: float
    flip: bool


class Editor(Protocol):
    """O que as ferramentas pedem ao editor."""

    @property
    def map(self) -> MapDef: ...
    @property
    def focus(self) -> int: ...
    @property
    def props(self) -> Mapping[str, PropDef]: ...
    @property
    def reach(self) -> float: ...

    selected: Target | None

    def text(self, key: str) -> str: ...
    def tag_names(self) -> Mapping[str, str]: ...
    def textures(self) -> Sequence[str]: ...
    def illustrations(self) -> Sequence[str]: ...
    def preview(self, game_map: MapDef, lifted: tuple[int, int] | None = None) -> None: ...
    def commit(self, game_map: MapDef, masks: Sequence[str] = ()) -> None: ...
    def tell(self, text: str) -> None: ...
    def paint(
        self,
        mask: str,
        start: Point,
        end: Point,
        radius: float,
        channel: int,
        strength: float,
        shape: Shape,
    ) -> None: ...


class Tool:
    """Ferramenta que não faz nada: as outras trocam só o que usam."""

    name = ""

    def __init__(self, editor: Editor) -> None:
        self.editor = editor
        self.cursor: Point | None = None

    def options(self) -> list[Option]:
        return []

    def choose(self, key: str) -> None:
        pass

    def press(self, at: Point) -> None:
        pass

    def drag(self, at: Point) -> None:
        self.cursor = at

    def hover(self, at: Point) -> None:
        self.cursor = at

    def release(self, at: Point) -> None:
        pass

    def finish(self) -> None:
        """Clique direito ou Enter: termina o que está sendo desenhado."""

    def cancel(self) -> bool:
        """Esc: desiste do que está sendo desenhado. False se não havia nada."""
        return False

    def floor_changed(self) -> None:
        self.cancel()

    def key(self, action: str) -> None:
        """As teclas de girar, tamanho e espelhar."""

    def overlay(self) -> tuple[list[Line], list[Mark]]:
        return [], []

    def ghost(self) -> Ghost | None:
        return None


def _check(text: str, on: bool) -> str:
    return (CHECKED if on else UNCHECKED) + text


class SelectTool(Tool):
    name = "select"

    def __init__(self, editor: Editor) -> None:
        super().__init__(editor)
        self._origin: MapDef | None = None
        self._grab: Target | None = None
        self._start: Point = (0, 0)
        self._lifted: tuple[int, int] | None = None

    def press(self, at: Point) -> None:
        e = self.editor
        found = edit.pick(e.map, e.focus, e.props, at, e.reach)
        e.selected = None if found is None else Target(found.floor, found.layer, found.index)
        if found is None:
            return
        self._origin, self._grab, self._start = e.map, found, at
        if found.layer == "stamps":
            # Solto do andar enquanto anda: o andar só é refundido ao soltar.
            self._lifted = (found.floor, found.index)
            e.preview(e.map, self._lifted)

    def drag(self, at: Point) -> None:
        super().drag(at)
        if self._origin is not None and self._grab is not None:
            delta = (at[0] - self._start[0], at[1] - self._start[1])
            self.editor.preview(edit.moved(self._origin, self._grab, delta), self._lifted)

    def release(self, at: Point) -> None:
        if self._origin is None:
            return
        result, origin = self.editor.map, self._origin
        self._origin = self._grab = self._lifted = None
        self.editor.preview(result)
        if result != origin:
            self.editor.commit(result)

    def key(self, action: str) -> None:
        e = self.editor
        if e.selected is None:
            return
        if action == "editor_delete":
            target, e.selected = e.selected, None
            e.commit(edit.removed(e.map, target))
            return
        selected = e.selected
        if selected.layer not in ("stamps", "props"):
            return
        changes: dict[str, Callable[[MapDef], MapDef]] = {
            "editor_rotate_left": lambda m: edit.transformed(m, selected, turn=-TURN_STEP),
            "editor_rotate_right": lambda m: edit.transformed(m, selected, turn=TURN_STEP),
            "editor_smaller": lambda m: edit.transformed(m, selected, grow=1 / GROW_STEP),
            "editor_bigger": lambda m: edit.transformed(m, selected, grow=GROW_STEP),
            "editor_flip": lambda m: edit.transformed(m, selected, flip=True),
        }
        if action in changes:
            e.commit(changes[action](e.map))

    def options(self) -> list[Option]:
        e, selected = self.editor, self.editor.selected
        if selected is None:
            return []
        if selected.layer == "walls":
            wall = e.map.floors[selected.floor].walls[selected.index]
            lines = [
                Option(f"kind:{kind}", _check(e.text(f"editor.wall.{kind}"), kind == wall.kind))
                for kind in WALL_KINDS
            ]
            if wall.kind == "door":
                lines.append(Option("open", _check(e.text("editor.door.open"), wall.open)))
                lines.append(Option("locked", _check(e.text("editor.door.locked"), wall.locked)))
                # Ligar a uma alavanca é dividir a flag dela (domain/interaction.py).
                for placed in (p for f in e.map.floors for p in f.props):
                    if e.props[placed.prop].use == "toggle":
                        flag = f"{e.map.id}.{placed.id}"
                        text = e.text("editor.door.lever").format(id=placed.id)
                        lines.append(Option(f"flag:{flag}", _check(text, wall.flag == flag)))
            return lines
        if selected.layer == "zones":
            zone = e.map.floors[selected.floor].zones[selected.index]
            names = e.tag_names()
            return [Option(f"tag:{tag}", _check(names[tag], tag in zone.tags)) for tag in names]
        if selected.layer == "points":
            point = e.map.floors[selected.floor].points[selected.index]
            return [
                Option(f"point:{kind}", _check(e.text(f"editor.point.{kind}"), kind == point.kind))
                for kind in POINT_KINDS
            ]
        if selected.layer == "links":
            link = e.map.links[selected.index]
            return [
                Option(f"link:{kind}", _check(e.text(f"editor.link.{kind}"), kind == link.kind))
                for kind in LINK_KINDS
            ]
        return []

    def choose(self, key: str) -> None:
        e, selected = self.editor, self.editor.selected
        if selected is None:
            return
        name, _, value = key.partition(":")
        fields: dict[str, Any]
        if name == "kind":
            fields = {"kind": value}
            if value != "door":
                fields |= {"open": False, "locked": False, "flag": None}
        elif name in ("open", "locked"):
            wall = e.map.floors[selected.floor].walls[selected.index]
            # O valor final, nunca "alternar" (docs/14 §7).
            fields = {name: not getattr(wall, name)}
        elif name == "flag":
            wall = e.map.floors[selected.floor].walls[selected.index]
            fields = {"flag": None if wall.flag == value else value}
        elif name == "tag":
            tags = e.map.floors[selected.floor].zones[selected.index].tags
            fields = {"tags": [t for t in tags if t != value] if value in tags else [*tags, value]}
        elif name == "point":
            fields = {"kind": value, "id": edit.new_id(e.map, f"{value}_")}
        else:
            fields = {"kind": value}
        e.commit(edit.updated(e.map, selected, fields))


class _ShapeTool(Tool):
    """Parede e zona: linha ou polígono ponto a ponto, ou círculo arrastado."""

    layer: Layer = "walls"
    minimum = 2

    def __init__(self, editor: Editor) -> None:
        super().__init__(editor)
        self.shape = "line"
        self.points: list[Point] = []
        self.center: Point | None = None

    @property
    def round(self) -> bool:
        return self.shape == "circle"

    def press(self, at: Point) -> None:
        if self.round:
            self.center = at
            return
        if len(self.points) >= self.minimum and math.dist(at, self.points[0]) <= self.editor.reach:
            self.points.append(self.points[0])  # clicar no primeiro ponto fecha
            self.finish()
            return
        self.points.append(at)
        if self._full():
            self.finish()

    def release(self, at: Point) -> None:
        if self.center is None:
            return
        radius = round(math.dist(self.center, at), edit.DECIMALS)
        center, self.center = self.center, None
        if radius >= edit.MIN_RADIUS:
            self._add({"shape": "circle", "center": list(center), "radius": radius})

    def finish(self) -> None:
        points, self.points = self.points, []
        if len(points) > self.minimum or (len(points) == self.minimum and points[0] != points[-1]):
            self._add({"shape": self._line_shape(), "points": [list(p) for p in points]})

    def cancel(self) -> bool:
        busy = bool(self.points) or self.center is not None
        self.points, self.center = [], None
        return busy

    def overlay(self) -> tuple[list[Line], list[Mark]]:
        if self.center is not None and self.cursor is not None:
            ring = circle(self.center, max(math.dist(self.center, self.cursor), 0.01))
            return [Line(ring, "drawing", closed=True)], [Mark(self.center, "drawing")]
        if not self.points:
            return [], []
        path = (*self.points, self.cursor) if self.cursor else tuple(self.points)
        return [Line(path, "drawing")], [Mark(p, "drawing") for p in self.points]

    def _add(self, fields: dict[str, Any]) -> None:
        e = self.editor
        game_map, target = edit.added(e.map, e.focus, self.layer, {**self._fields(), **fields})
        e.selected = target
        e.commit(game_map)

    def _full(self) -> bool:
        return False

    def _line_shape(self) -> str:
        return "line"

    def _fields(self) -> dict[str, Any]:
        return {}


class WallTool(_ShapeTool):
    name = "wall"
    layer = "walls"

    def __init__(self, editor: Editor) -> None:
        super().__init__(editor)
        self.kind: WallKind = "wall"

    @property
    def round(self) -> bool:
        return self.shape == "circle" and self.kind != "door"  # porta é sempre um segmento

    def options(self) -> list[Option]:
        text = self.editor.text
        return [
            *(
                Option(f"kind:{kind}", _check(text(f"editor.wall.{kind}"), kind == self.kind))
                for kind in WALL_KINDS
            ),
            *(
                Option(f"shape:{shape}", _check(text(f"editor.shape.{shape}"), shape == self.shape))
                for shape in ("line", "circle")
            ),
        ]

    def choose(self, key: str) -> None:
        name, _, value = key.partition(":")
        if name == "kind":
            self.kind = _one_of(value, WALL_KINDS)
        else:
            self.shape = value
        self.cancel()

    def _full(self) -> bool:
        return self.kind == "door" and len(self.points) == 2

    def _fields(self) -> dict[str, Any]:
        return {"kind": self.kind}


class ZoneTool(_ShapeTool):
    name = "zone"
    layer = "zones"
    minimum = 3

    def __init__(self, editor: Editor) -> None:
        super().__init__(editor)
        self.shape = "polygon"
        self.tags: list[str] = []

    def options(self) -> list[Option]:
        text, names = self.editor.text, self.editor.tag_names()
        return [
            *(
                Option(f"shape:{shape}", _check(text(f"editor.shape.{shape}"), shape == self.shape))
                for shape in ("polygon", "circle")
            ),
            *(Option(f"tag:{tag}", _check(names[tag], tag in self.tags)) for tag in names),
        ]

    def choose(self, key: str) -> None:
        name, _, value = key.partition(":")
        if name == "shape":
            self.shape = value
            self.cancel()
        elif value in self.tags:
            self.tags.remove(value)
        else:
            self.tags.append(value)

    def finish(self) -> None:
        # O polígono fechado no primeiro ponto não repete o ponto: a zona já é fechada.
        if len(self.points) > 1 and self.points[0] == self.points[-1]:
            self.points.pop()
        super().finish()

    def _line_shape(self) -> str:
        return "polygon"

    def _fields(self) -> dict[str, Any]:
        return {"tags": list(self.tags)} if self.tags else {}


class BaseTool(Tool):
    name = "base"

    def options(self) -> list[Option]:
        e = self.editor
        base = e.map.floors[e.focus].base
        current = None if base is None else base.texture or base.image
        return [
            Option("none", _check(e.text("editor.base.none"), current is None)),
            *(Option(f"texture:{t}", _check(_short(t), t == current)) for t in e.textures()),
            *(Option(f"image:{i}", _check(_short(i), i == current)) for i in e.illustrations()),
        ]

    def choose(self, key: str) -> None:
        e = self.editor
        name, _, value = key.partition(":")
        base = None if name == "none" else {name: value}
        e.commit(edit.with_floor(e.map, e.focus, base=base))


class BrushTool(Tool):
    name = "brush"

    def __init__(self, editor: Editor, size: float, strength: float, sizes: Point) -> None:
        super().__init__(editor)
        textures = editor.textures()
        self.texture = textures[0] if textures else ""
        self.shape: Shape = "soft"
        self.size = size
        self.strength = strength
        self._sizes = sizes
        self._last: Point | None = None
        self._mask: str | None = None
        self._channel = 0

    def options(self) -> list[Option]:
        text = self.editor.text
        return [
            *(
                Option(f"texture:{t}", _check(_short(t), t == self.texture))
                for t in self.editor.textures()
            ),
            *(
                Option(f"shape:{s}", _check(text(f"editor.brush.{s}"), s == self.shape))
                for s in SHAPES
            ),
            Option(None, text("editor.brush.size").format(value=_number(self.size))),
            Option(None, text("editor.brush.strength").format(value=round(self.strength * 100))),
        ]

    def choose(self, key: str) -> None:
        name, _, value = key.partition(":")
        if name == "texture":
            self.texture = value
        else:
            self.shape = _one_of(value, SHAPES)

    def key(self, action: str) -> None:
        low, high = self._sizes
        if action == "editor_smaller":
            self.size = max(low, round(self.size / GROW_STEP, 2))
        elif action == "editor_bigger":
            self.size = min(high, round(self.size * GROW_STEP, 2))
        elif action == "editor_rotate_left":
            self.strength = max(STRENGTH_STEP, round(self.strength - STRENGTH_STEP, 2))
        elif action == "editor_rotate_right":
            self.strength = min(1.0, round(self.strength + STRENGTH_STEP, 2))

    def press(self, at: Point) -> None:
        e = self.editor
        floor = e.map.floors[e.focus]
        paint = floor.paint
        if self.shape == "eraser":
            if paint is None:
                return
            self._mask, self._channel = paint.mask, 0
        else:
            textures = list(paint.textures) if paint else []
            mask = paint.mask if paint else f"maps/{e.map.id}/paint_{e.focus}"
            if self.texture not in textures:
                if len(textures) >= MAX_PAINT_TEXTURES:
                    e.tell(e.text("editor.max_textures"))
                    return
                textures.append(self.texture)
                paint_fields = {"mask": mask, "textures": textures}
                e.preview(edit.with_floor(e.map, e.focus, paint=paint_fields))
            self._mask, self._channel = mask, textures.index(self.texture)
        self._last = at
        self._dab(at)

    def drag(self, at: Point) -> None:
        super().drag(at)
        if self._mask is not None:
            self._dab(at)

    def release(self, at: Point) -> None:
        if self._mask is not None:
            mask, self._mask = self._mask, None
            self.editor.commit(self.editor.map, [mask])

    def cancel(self) -> bool:
        return False

    def overlay(self) -> tuple[list[Line], list[Mark]]:
        if self.cursor is None:
            return [], []
        return [Line(circle(self.cursor, self.size / 2), "drawing", closed=True)], []

    def _dab(self, at: Point) -> None:
        assert self._mask is not None and self._last is not None  # noqa: S101
        self.editor.paint(
            self._mask, self._last, at, self.size / 2, self._channel, self.strength, self.shape
        )
        self._last = at


class AssetTool(Tool):
    name = "asset"

    def __init__(self, editor: Editor) -> None:
        super().__init__(editor)
        self.prop = next(iter(editor.props), "")
        self.live = False
        self.rotation = 0.0
        self.scale = 1.0
        self.flip = False

    def options(self) -> list[Option]:
        text = self.editor.text
        return [
            Option("mode:stamp", _check(text("editor.asset.stamp"), not self.live)),
            Option("mode:live", _check(text("editor.asset.live"), self.live)),
            *(Option(f"prop:{p}", _check(p, p == self.prop)) for p in self.editor.props),
        ]

    def choose(self, key: str) -> None:
        name, _, value = key.partition(":")
        if name == "mode":
            self.live = value == "live"
        else:
            self.prop = value

    def key(self, action: str) -> None:
        if action == "editor_rotate_left":
            self.rotation = (self.rotation - TURN_STEP) % 360
        elif action == "editor_rotate_right":
            self.rotation = (self.rotation + TURN_STEP) % 360
        elif action == "editor_smaller":
            self.scale = round(self.scale / GROW_STEP, 2)
        elif action == "editor_bigger":
            self.scale = round(self.scale * GROW_STEP, 2)
        elif action == "editor_flip":
            self.flip = not self.flip

    def press(self, at: Point) -> None:
        if not self.prop:
            return
        e = self.editor
        live = self._live()
        fields: dict[str, Any] = {"prop": self.prop, "at": [round(at[0], 2), round(at[1], 2)]}
        if self.rotation:
            fields["rotation"] = self.rotation
        if not live:
            fields |= {"scale": self.scale, "flip": self.flip}
        game_map, target = edit.added(e.map, e.focus, "props" if live else "stamps", fields)
        e.selected = target
        e.commit(game_map)

    def ghost(self) -> Ghost | None:
        if self.cursor is None or not self.prop:
            return None
        prop = self.editor.props[self.prop]
        live = self._live()
        scale = 1.0 if live else self.scale
        size = (prop.size[0] * scale, prop.size[1] * scale)
        return Ghost(prop.image, self.cursor, size, self.rotation, self.flip and not live)

    def _live(self) -> bool:
        """Cobertura é sempre objeto vivo: fundida no andar, ficaria sob os tokens."""
        return self.live or self.editor.props[self.prop].cover


class LinkTool(Tool):
    name = "link"

    def __init__(self, editor: Editor) -> None:
        super().__init__(editor)
        self.kind: LinkKind = "stairs"
        self.start: Place | None = None

    def options(self) -> list[Option]:
        text = self.editor.text
        return [
            Option(f"link:{k}", _check(text(f"editor.link.{k}"), k == self.kind))
            for k in LINK_KINDS
        ]

    def choose(self, key: str) -> None:
        self.kind = _one_of(key.partition(":")[2], LINK_KINDS)

    def press(self, at: Point) -> None:
        e = self.editor
        here = Place(floor=e.focus, at=(round(at[0], 2), round(at[1], 2)))
        if self.start is None:
            self.start = here
            e.tell(e.text("editor.link_start"))
        elif self.start.floor == here.floor:
            e.tell(e.text("editor.link_same_floor"))
        else:
            start, self.start = self.start, None
            e.commit(edit.added_link(e.map, self.kind, start, here))

    def cancel(self) -> bool:
        busy, self.start = self.start is not None, None
        return busy

    def floor_changed(self) -> None:
        pass  # a ligação começa num andar e termina no outro

    def overlay(self) -> tuple[list[Line], list[Mark]]:
        if self.start is None:
            return [], []
        lines = [Line((self.start.at, self.cursor), "drawing", width=1)] if self.cursor else []
        return lines, [Mark(self.start.at, "drawing")]


class PointTool(Tool):
    name = "point"

    def __init__(self, editor: Editor) -> None:
        super().__init__(editor)
        self.kind: PointKind = "bed"

    def options(self) -> list[Option]:
        text = self.editor.text
        return [
            Option(f"point:{k}", _check(text(f"editor.point.{k}"), k == self.kind))
            for k in POINT_KINDS
        ]

    def choose(self, key: str) -> None:
        self.kind = _one_of(key.partition(":")[2], POINT_KINDS)

    def press(self, at: Point) -> None:
        e = self.editor
        fields = {"kind": self.kind, "at": [round(at[0], 2), round(at[1], 2)]}
        game_map, target = edit.added(e.map, e.focus, "points", fields)
        e.selected = target
        e.commit(game_map)


def _one_of[T: str](value: str, choices: Sequence[T]) -> T:
    """`value` como um dos `choices`, com o tipo deles. Fora da lista é erro."""
    return next(choice for choice in choices if choice == value)


def _short(asset_id: str) -> str:
    """O id sem a pasta do tipo: `textures/forest/grass` vira `forest/grass`."""
    return asset_id.split("/", 1)[1]


def _number(value: float) -> str:
    return f"{value:g}".replace(".", ",")
