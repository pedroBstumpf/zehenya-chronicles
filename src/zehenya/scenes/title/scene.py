"""Tela de título: o nome do jogo e o menu principal."""

from collections.abc import Mapping

from zehenya.engine.canvas import Area, Canvas
from zehenya.engine.input import Action
from zehenya.engine.scenes import SceneManager
from zehenya.ui.label import Label
from zehenya.ui.menu_list import MenuItem, MenuList
from zehenya.ui.panel import Panel
from zehenya.ui.theme import Theme

OPTIONS = ("new_game", "continue", "load", "options", "quit")
# O que já funciona. As outras opções aparecem apagadas, com o motivo.
READY = frozenset({"quit"})

# Título no alto à direita e menu embaixo à esquerda, à mesma distância das bordas.
MARGIN = 120
PANEL_WIDTH = 640
PANEL_PADDING = 48
LINE_HEIGHT = 64


class TitleScene:
    def __init__(
        self,
        scenes: SceneManager,
        theme: Theme,
        texts: Mapping[str, str],
        background: str,
        panel: Panel,
    ) -> None:
        self._scenes = scenes
        self._background = theme.assets.image(background)
        self._panel = panel
        self._title = Label(theme, texts["game.name"], role="title", color="gold_400")
        items = [
            MenuItem(
                key,
                texts[f"title.{key}"],
                None if key in READY else texts[f"title.{key}.unavailable"],
            )
            for key in OPTIONS
        ]
        _, screen_h = theme.canvas.size
        panel_h = (len(items) + 1) * LINE_HEIGHT + 2 * PANEL_PADDING  # opções + linha do motivo
        top = screen_h - MARGIN - panel_h
        self._menu = MenuList(
            theme,
            items,
            x=MARGIN + PANEL_PADDING,
            y=top + PANEL_PADDING,
            width=PANEL_WIDTH - 2 * PANEL_PADDING,
            line_height=LINE_HEIGHT,
        )
        self.panel_rect: Area = (MARGIN, top, PANEL_WIDTH, panel_h)

    def handle(self, action: Action) -> None:
        if self._menu.handle(action) == "quit":
            self._scenes.quit()

    def update(self, dt: float) -> None:
        pass

    def draw(self, canvas: Canvas) -> None:
        canvas.draw(self._background)
        title_w, _ = self._title.size
        self._title.draw(canvas.size[0] - MARGIN - title_w, MARGIN)
        self._panel.draw(canvas, self.panel_rect)
        self._menu.draw()
