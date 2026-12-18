"""Editor de mapas: `uv run zehenya --editor <id>` (docs/14 §6).

O mapa aparece exatamente como no jogo, pelo mesmo `MapView`, com as peças invisíveis
(paredes, zonas, pontos, ligações) desenhadas por cima. Cada edição é uma foto no
histórico: Ctrl+Z volta uma foto. Ctrl+S grava o JSON e as máscaras pintadas; F5 abre
a exploração com o mapa da memória, no ponto que o editor mostra. F6 liga e desliga
o "Ver como jogador": a visão e a névoa a partir do mouse, no andar em foco, sem memória.
"""

from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass, field
from pathlib import Path

import numpy as np

from zehenya.content.writer import save_map
from zehenya.domain import map_editing as edit
from zehenya.domain.map_editing import History, Target
from zehenya.domain.maps import MAX_FLOORS, MapDef, Place, Point, PropDef
from zehenya.domain.movement import MovementRules
from zehenya.domain.vision import Sight, VisionRules
from zehenya.engine.brush import Shape, mask_for, paint_on_map
from zehenya.engine.camera import Camera
from zehenya.engine.canvas import Area, Canvas, Color
from zehenya.engine.input import POINT, RELEASE, Action
from zehenya.presentation.context import GameContext
from zehenya.presentation.map_view import MapView
from zehenya.scenes.map_editor import overlay
from zehenya.scenes.map_editor.tools import (
    AssetTool,
    BaseTool,
    BrushTool,
    LinkTool,
    Option,
    PointTool,
    SelectTool,
    Tool,
    WallTool,
    ZoneTool,
)
from zehenya.ui.label import Label
from zehenya.ui.menu_list import MenuItem, MenuList
from zehenya.ui.panel import Panel

TOOLS = ("select", "pan", "wall", "zone", "base", "brush", "asset", "link", "point")
TOOL_KEYS = {f"editor_{name}": name for name in TOOLS}
TOOL_ACTIONS = frozenset(
    {
        "editor_delete",
        "editor_rotate_left",
        "editor_rotate_right",
        "editor_smaller",
        "editor_bigger",
        "editor_flip",
    }
)

MARGIN = 24
PADDING = 20
LINE_HEIGHT = 36
TOOLS_WIDTH = 340
OPTIONS_WIDTH = 440
STATUS_WIDTH = 1180
ROLE = "measure"


@dataclass(frozen=True)
class Snapshot:
    """Uma foto do histórico: o mapa e as máscaras pintadas até ali."""

    game_map: MapDef
    masks: Mapping[str, bytes] = field(default_factory=dict)


class MapEditorScene:
    def __init__(self, context: GameContext, map_id: str, data: Path) -> None:
        """Abre `data/maps/<map_id>.json`, ou começa um mapa novo com esse id."""
        self._context = context
        self._data = data
        content, theme = context.content, context.theme
        self._assets = theme.assets
        self._canvas = theme.canvas
        layout = content.document("ui/map_editor")
        self._colors: dict[str, Color] = {
            name: theme.color(color) for name, color in layout["colors"].items()
        }
        self._reach_pixels: float = layout["click_reach"]
        self._ghost_alpha: int = layout["ghost_alpha"]
        self._new_texts: dict[str, str] = {}
        game_map = content.maps.get(map_id) or self._new_map(map_id, layout["new_map"])
        self._history = History(Snapshot(game_map))
        self._saved = self._history.present
        self._map = game_map
        self.focus = 0
        self.selected: Target | None = None
        self._view = MapView(game_map, content, self._assets, self._canvas)
        rules = content.document("rules/camera")
        low, high = rules["zoom_range"]
        self.camera = Camera(self._canvas.size, game_map.size, zoom_range=(low, high))
        self._zoom_step: float = rules["zoom_step"]
        brush = layout["brush"]
        self._tools: dict[str, Tool] = {
            "select": SelectTool(self),
            "pan": Tool(self),
            "wall": WallTool(self),
            "zone": ZoneTool(self),
            "base": BaseTool(self),
            "brush": BrushTool(self, brush["size"], brush["strength"], tuple(brush["size_range"])),
            "asset": AssetTool(self),
            "link": LinkTool(self),
            "point": PointTool(self),
        }
        self.tool = self._tools["select"]
        frame = layout["panel"]
        self._panel = Panel(theme.assets.image(frame["image"]), frame["slice"], frame["border"])
        self._title = Label(theme, context.text("editor.title"), color="gold_300")
        self._tool_menu = MenuList(
            theme,
            [MenuItem(name, context.text(f"editor.tool.{name}")) for name in TOOLS],
            x=MARGIN + PADDING,
            y=MARGIN + PADDING + LINE_HEIGHT,
            width=TOOLS_WIDTH - 2 * PADDING,
            line_height=LINE_HEIGHT,
            role=ROLE,
        )
        self._options: list[Option] = []
        self._option_menu: MenuList | None = None
        self._status = Label(theme, "", role=ROLE, color="gold_300")
        self._hint = Label(theme, "", role=ROLE, color="parchment_200", wrap_width=STATUS_WIDTH)
        self._help = Label(
            theme,
            context.text("editor.help"),
            role=ROLE,
            color="parchment_400",
            wrap_width=STATUS_WIDTH,
        )
        self._message = Label(theme, "", role=ROLE, color="seal_light", wrap_width=STATUS_WIDTH)
        self._point_labels = {
            kind: Label(theme, context.text(f"editor.point.{kind}"), role=ROLE, color="gold_300")
            for kind in ("bed", "work", "tavern", "temple", "square", "patrol")
        }
        self._background = theme.color("leather_950")
        self._pressed = False
        self._panning: Point | None = None
        self._leaving = False
        self._vision = VisionRules.model_validate(content.document("rules/vision"))
        self._floor_height = MovementRules.model_validate(
            content.document("rules/movement")
        ).floor_height
        self._sight: Sight | None = None
        self._sight_map: MapDef | None = None
        self._eye: Point = self.camera.center
        self._seen: list[np.ndarray] = []

    # O que as ferramentas pedem (tools.Editor).

    @property
    def map(self) -> MapDef:
        return self._map

    @property
    def props(self) -> Mapping[str, PropDef]:
        return self._context.content.props

    @property
    def reach(self) -> float:
        return self._reach_pixels / self.camera.pixels_per_meter()

    @property
    def dirty(self) -> bool:
        return self._history.present is not self._saved

    def text(self, key: str) -> str:
        return self._context.text(key)

    def tag_names(self) -> Mapping[str, str]:
        content = self._context.content
        return {tag_id: content.texts[tag.name_key] for tag_id, tag in content.tags.items()}

    def textures(self) -> Sequence[str]:
        return self._assets.available("textures")

    def illustrations(self) -> Sequence[str]:
        """Ilustrações de andar deste mapa: o que há em `maps/<id>/`, menos as máscaras."""
        return [
            asset_id
            for asset_id in self._assets.available(f"maps/{self._map.id}")
            if not asset_id.rsplit("/", 1)[-1].startswith("paint_")
        ]

    def preview(self, game_map: MapDef, lifted: tuple[int, int] | None = None) -> None:
        """Mostra o mapa sem guardar no histórico, como durante um arraste."""
        self._map = game_map
        self._view.set_map(game_map, lifted)

    def commit(self, game_map: MapDef, masks: Sequence[str] = ()) -> None:
        """Uma edição pronta: vira foto do histórico, com as máscaras que mudaram."""
        frozen = dict(self._history.present.masks)
        frozen.update({mask: self._assets.freeze(mask) for mask in masks})
        self._history.push(Snapshot(game_map, frozen))
        self.preview(game_map)
        self._leaving = False

    def tell(self, text: str) -> None:
        self._message.set(text)

    def paint(
        self,
        mask: str,
        start: Point,
        end: Point,
        radius: float,
        channel: int,
        strength: float,
        shape: Shape,
    ) -> None:
        surface = self._assets.edited(mask)
        if surface is None:
            # Primeira pincelada nesta máscara: parte do arquivo, ou vazia se ele não existe.
            # Desfazer até antes dela volta a valer o arquivo (`_travel`).
            known = self._assets.available(mask.rsplit("/", 1)[0])
            surface = self._assets.surface(mask) if mask in known else mask_for(self._map.size)
            self._assets.put(mask, surface)
        area = paint_on_map(
            surface,
            self._map.size,
            start,
            end,
            radius,
            channel=channel,
            strength=strength,
            shape=shape,
        )
        if area is not None:
            for index, floor in enumerate(self._map.floors):
                if floor.paint is not None and floor.paint.mask == mask:
                    self._view.refresh(index, area)

    # Cena.

    def handle(self, action: Action) -> None:
        name, pos = action.name, action.pos
        if name == POINT and pos is not None:
            self._point(pos)
        elif name == RELEASE and pos is not None:
            self._release(pos)
        elif name == "confirm" and pos is not None:
            self._click(pos)
        elif name == "confirm":
            self.tool.finish()
        elif name == "cancel" and pos is not None:
            self.tool.finish()  # clique direito termina a linha ou o polígono
        elif name == "cancel":
            self._escape()
        elif name == "editor_pan" and pos is not None:
            self._panning = self.camera.to_map(pos)
        elif name in TOOL_KEYS:
            self._use(TOOL_KEYS[name])
        elif name in TOOL_ACTIONS:
            self.tool.key(name)
        elif name in ("zoom_in", "zoom_out"):
            self.camera.zoom_by(self._zoom_step if name == "zoom_in" else 1 / self._zoom_step)
        elif name in ("look_up", "look_down"):
            step = 1 if name == "look_up" else -1
            self.focus = min(max(self.focus + step, 0), len(self._map.floors) - 1)
            self.selected = None
            self.tool.floor_changed()
        else:
            self._command(name)

    @property
    def player_view(self) -> bool:
        return self._sight is not None

    def update(self, dt: float) -> None:
        self._view.update(dt)
        if self._sight is not None:
            self._look()

    def draw(self, canvas: Canvas) -> None:
        canvas.clear(self._background)
        self._view.draw(canvas, self.camera, self.focus)
        shapes, marks = overlay.map_overlay(self._map, self.focus, self.props, self.selected)
        tool_shapes, tool_marks = self.tool.overlay()
        overlay.draw(canvas, self.camera, shapes + tool_shapes, marks + tool_marks, self._colors)
        for point in self._map.floors[self.focus].points:
            x, y = self.camera.to_screen(point.at)
            self._point_labels[point.kind].draw(x + overlay.MARK_SIZE, y - LINE_HEIGHT / 2)
        self._draw_ghost(canvas)
        self._draw_panels(canvas)

    # Entrada.

    def _point(self, pos: tuple[int, int]) -> None:
        if self._panning is not None:
            here = self.camera.to_map(pos)
            self.camera.move(self._panning[0] - here[0], self._panning[1] - here[1])
            return
        self._tool_menu.handle(Action(POINT, pos))
        if self._option_menu is not None:
            self._option_menu.handle(Action(POINT, pos))
        at = self._eye = self.camera.to_map(pos)
        if self._pressed:
            self.tool.drag(at)
        else:
            self.tool.hover(at)

    def _click(self, pos: tuple[int, int]) -> None:
        if _inside(pos, self._tools_rect()):
            chosen = self._tool_menu.handle(Action("confirm", pos))
            if chosen is not None:
                self._use(chosen)
            return
        if self._option_menu is not None and _inside(pos, self._options_rect()):
            chosen = self._option_menu.handle(Action("confirm", pos))
            if chosen is not None:
                self.tool.choose(chosen)
            return
        if self.tool.name == "":
            self._panning = self.camera.to_map(pos)
            return
        self._pressed = True
        self.tool.press(self.camera.to_map(pos))

    def _release(self, pos: tuple[int, int]) -> None:
        if self._panning is not None:
            self._panning = None
        elif self._pressed:
            self._pressed = False
            self.tool.release(self.camera.to_map(pos))

    def _escape(self) -> None:
        if self.tool.cancel():
            return
        if self.dirty and not self._leaving:
            self._leaving = True
            self.tell(self.text("editor.unsaved_exit"))
            return
        self._context.scenes.pop()

    def _use(self, name: str) -> None:
        self.tool.cancel()
        self.tool = self._tools[name]
        self._tool_menu.focus = TOOLS.index(name)

    def _command(self, name: str) -> None:
        commands: dict[str, Callable[[], None]] = {
            "editor_undo": lambda: self._travel(self._history.undo),
            "editor_redo": lambda: self._travel(self._history.redo),
            "editor_save": self._save,
            "editor_test": self._test,
            "editor_add_floor": self._add_floor,
            "editor_player_view": self._toggle_player_view,
        }
        if name in commands:
            commands[name]()

    def _travel(self, step: Callable[[], bool]) -> None:
        """Desfaz ou refaz: volta o mapa e as máscaras à foto, e refunde o que mudou."""
        before = self._history.present
        if not step():
            return
        after = self._history.present
        self.tool.cancel()
        self.selected = None
        self.preview(after.game_map)
        for mask in set(before.masks) | set(after.masks):
            if before.masks.get(mask) is after.masks.get(mask):
                continue
            if mask in after.masks:
                self._assets.thaw(mask, after.masks[mask])
            else:
                self._assets.discard(mask)  # antes da primeira pincelada: vale o arquivo
            for index, floor in enumerate(self._map.floors):
                if floor.paint is not None and floor.paint.mask == mask:
                    self._view.refresh(index)
        self.focus = min(self.focus, len(self._map.floors) - 1)

    def _save(self) -> None:
        for floor in self._map.floors:
            if floor.paint is not None and self._assets.edited(floor.paint.mask) is not None:
                self._assets.save(floor.paint.mask)
        texts = {floor.name_key: self._floor_name(floor.name_key) for floor in self._map.floors}
        save_map(self._data, self._map, texts)
        self._saved = self._history.present
        self._leaving = False
        self.tell(self.text("editor.saved"))

    def _test(self) -> None:
        start = Place(floor=self.focus, at=self.camera.center)
        self._context.scenes.push("exploration", self._map, start)

    def _add_floor(self) -> None:
        number = len(self._map.floors)
        if number >= MAX_FLOORS:
            self.tell(self.text("editor.max_floors"))
            return
        key = f"map.{self._map.id}.floor_{number}"
        self._new_texts[key] = self.text("editor.new_floor").format(number=number + 1)
        self.commit(edit.added_floor(self._map, key))
        self.focus = number
        self.tell(self.text("editor.floor_added"))

    def _toggle_player_view(self) -> None:
        if self._sight is None:
            self._sight_map = None
            self._look()
        else:
            self._sight = None
            self._view.set_fog(None)

    def _look(self) -> None:
        """Visão a partir do mouse. O mapa editado ganha paredes e chão novos na hora."""
        if self._sight is None or self._sight_map is not self._map:
            self._sight_map = self._map
            self._sight = Sight(
                self._map,
                self.props,
                self._view.grounds(),
                eye_height=self._vision.eye_height,
                floor_height=self._floor_height,
            )
            self._seen = []
        seen = self._sight.visible(
            [(Place(floor=self.focus, at=self._eye), self._vision.sight_range)]
        )
        if seen is not self._seen:
            self._seen = seen
            self._view.set_fog(seen)

    # Desenho.

    def _draw_ghost(self, canvas: Canvas) -> None:
        ghost = self.tool.ghost()
        if ghost is None:
            return
        image = self._assets.animation(ghost.image).at(0)
        corner = (ghost.at[0] - ghost.size[0] / 2, ghost.at[1] - ghost.size[1] / 2)
        dst = self.camera.rect(corner, ghost.size)
        canvas.draw(image, dst, alpha=self._ghost_alpha, angle=ghost.rotation, flip=ghost.flip)

    def _draw_panels(self, canvas: Canvas) -> None:
        self._panel.draw(canvas, self._tools_rect())
        self._title.draw(MARGIN + PADDING, MARGIN + PADDING)
        self._tool_menu.draw()
        options = self.tool.options()
        if options != self._options:
            self._options = options
            self._option_menu = self._menu(options) if options else None
        if self._option_menu is not None:
            self._panel.draw(canvas, self._options_rect())
            self._option_menu.draw()
        self._draw_status(canvas)

    def _draw_status(self, canvas: Canvas) -> None:
        floor = self._map.floors[self.focus]
        self._status.set(
            self.text("editor.status").format(
                map=self._map.id,
                floor=self._floor_name(floor.name_key),
                number=self.focus + 1,
                count=len(self._map.floors),
                dirty=self.text("editor.dirty") if self.dirty else "",
            )
        )
        self._hint.set(self.text(f"editor.hint.{self.tool.name or 'pan'}"))
        labels = [self._status, self._hint, self._help, self._message]
        height = sum(label.size[1] for label in labels) + 2 * PADDING + 3 * PADDING / 2
        top = canvas.size[1] - MARGIN - height
        self._panel.draw(canvas, (MARGIN, top, STATUS_WIDTH + 2 * PADDING, height))
        y = top + PADDING
        for label in labels:
            label.draw(MARGIN + PADDING, y)
            y += label.size[1] + PADDING / 2

    def _menu(self, options: list[Option]) -> MenuList:
        items = [MenuItem(option.key or "", option.text) for option in options]
        x, y, w, _ = self._options_rect()
        return MenuList(
            self._context.theme,
            items,
            x=x + PADDING,
            y=y + PADDING,
            width=w - 2 * PADDING,
            line_height=LINE_HEIGHT,
            role=ROLE,
        )

    def _tools_rect(self) -> Area:
        return MARGIN, MARGIN, TOOLS_WIDTH, (len(TOOLS) + 2) * LINE_HEIGHT + 2 * PADDING

    def _options_rect(self) -> Area:
        height = (len(self._options) + 1) * LINE_HEIGHT + 2 * PADDING
        return self._canvas.size[0] - MARGIN - OPTIONS_WIDTH, MARGIN, OPTIONS_WIDTH, height

    def _floor_name(self, key: str) -> str:
        return self._context.content.texts.get(key) or self._new_texts.get(key, key)

    def _new_map(self, map_id: str, spec: Mapping[str, object]) -> MapDef:
        key = f"map.{map_id}.floor_0"
        self._new_texts[key] = self.text("editor.new_floor").format(number=1)
        return MapDef.model_validate(
            {
                "id": map_id,
                "size": spec["size"],
                "floors": [{"name_key": key, "base": {"texture": spec["base"]}}],
            }
        )


def _inside(pos: tuple[int, int], rect: Area) -> bool:
    x, y, w, h = rect
    return x <= pos[0] < x + w and y <= pos[1] < y + h
