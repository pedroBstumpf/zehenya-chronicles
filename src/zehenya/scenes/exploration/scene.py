"""Exploração: o mapa local. Por enquanto, câmera livre e troca do andar em foco.

Os tokens, o movimento e a visão chegam na F1-03 e na F1-04. Aberta com `--map <id>`,
ou pelo F5 do editor, com o mapa ainda não gravado e o ponto que ele mostrava.
"""

import math

from zehenya.domain.maps import MapDef, Place
from zehenya.engine.camera import Camera
from zehenya.engine.canvas import Canvas
from zehenya.engine.input import Action
from zehenya.presentation.context import GameContext
from zehenya.presentation.map_view import MapView
from zehenya.ui.label import Label
from zehenya.ui.panel import Panel

MARGIN = 32
PADDING = 24
LINE_GAP = 8
HELP_WIDTH = 720


class ExplorationScene:
    def __init__(self, context: GameContext, game_map: MapDef, start: Place | None = None) -> None:
        """Começa em `start` ou, sem ele, na primeira entrada do mapa."""
        self._context = context
        content, theme = context.content, context.theme
        self._view = MapView(game_map, content, theme.assets, theme.canvas)
        rules = content.document("rules/camera")
        low, high = rules["zoom_range"]
        self.camera = Camera(theme.canvas.size, game_map.size, zoom_range=(low, high))
        self._zoom_step: float = rules["zoom_step"]
        self._pan_speed: float = rules["pan_speed"]
        start = start or next(iter(game_map.entries.values()), None)
        self.focus = start.floor if start else 0
        if start:
            self.camera.look_at(start.at)
        self._floor_names = [context.text(floor.name_key) for floor in game_map.floors]
        frame = content.document("ui/exploration")["panel"]
        self._panel = Panel(theme.assets.image(frame["image"]), frame["slice"], frame["border"])
        self._floor_label = Label(theme, "", color="gold_300")
        self._help = Label(
            theme, context.text("exploration.help"), color="parchment_200", wrap_width=HELP_WIDTH
        )
        # Cobre a cena de baixo: com o foco no alto, o chão encolhido não chega às bordas.
        self._background = theme.color("leather_950")
        self._show_floor()

    def handle(self, action: Action) -> None:
        match action.name:
            case "zoom_in":
                self.camera.zoom_by(self._zoom_step)
            case "zoom_out":
                self.camera.zoom_by(1 / self._zoom_step)
            case "look_up":
                self.focus = min(self.focus + 1, self._view.floor_count - 1)
                self._show_floor()
            case "look_down":
                self.focus = max(self.focus - 1, 0)
                self._show_floor()
            case "cancel":
                self._context.scenes.pop()

    def update(self, dt: float) -> None:
        self._view.update(dt)
        held = self._context.inputs.held
        dx = held("move_right") - held("move_left")
        dy = held("move_down") - held("move_up")
        if dx or dy:
            # Mesma velocidade na diagonal, e na tela, com qualquer zoom.
            step = self._pan_speed * dt / (math.hypot(dx, dy) * self.camera.zoom)
            self.camera.move(dx * step, dy * step)

    def draw(self, canvas: Canvas) -> None:
        canvas.clear(self._background)
        self._view.draw(canvas, self.camera, self.focus)
        (floor_w, floor_h), (help_w, help_h) = self._floor_label.size, self._help.size
        width = max(floor_w, help_w) + 2 * PADDING
        height = floor_h + LINE_GAP + help_h + 2 * PADDING
        self._panel.draw(canvas, (MARGIN, MARGIN, width, height))
        self._floor_label.draw(MARGIN + PADDING, MARGIN + PADDING)
        self._help.draw(MARGIN + PADDING, MARGIN + PADDING + floor_h + LINE_GAP)

    def _show_floor(self) -> None:
        text = self._context.text("exploration.floor").format(
            name=self._floor_names[self.focus],
            number=self.focus + 1,
            count=len(self._floor_names),
        )
        self._floor_label.set(text)
