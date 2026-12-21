"""Tela de título: o nome do jogo e o menu principal.

Novo jogo abre a criação de personagem. Continuar carrega o save mais recente, de qualquer
espaço; Carregar abre a lista. Sem saves, os dois aparecem apagados, com o motivo.
"""

from zehenya.engine.canvas import Area, Canvas
from zehenya.engine.input import Action
from zehenya.presentation.context import GameContext
from zehenya.ui.label import Label
from zehenya.ui.menu_list import MenuItem, MenuList
from zehenya.ui.panel import Panel

OPTIONS = ("new_game", "continue", "load", "options", "quit")
# As opções chegam na F5-02.
LATER = frozenset({"options"})

# Título no alto à direita e menu embaixo à esquerda, à mesma distância das bordas.
MARGIN = 120
PANEL_WIDTH = 640
PANEL_PADDING = 48
LINE_HEIGHT = 64


class TitleScene:
    def __init__(self, context: GameContext) -> None:
        self._context = context
        self._scenes = context.scenes
        latest = context.saves.latest()
        self._latest = latest if latest is not None and context.playable(latest) else None
        any_save = any(s.save or s.problem for s in context.saves.slots())
        missing = {
            "continue": self._latest is None,
            "load": not any_save,
            **dict.fromkeys(LATER, True),
        }
        theme = context.theme
        layout = context.content.document("ui/title")
        frame = layout["panel"]
        self._background = theme.assets.image(layout["background"])
        self._panel = Panel(theme.assets.image(frame["image"]), frame["slice"], frame["border"])
        self._title = Label(theme, context.text("game.name"), role="title", color="gold_400")
        items = [
            MenuItem(
                key,
                context.text(f"title.{key}"),
                context.text(f"title.{key}.unavailable") if missing.get(key) else None,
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
        match self._menu.handle(action):
            case "new_game":
                self._scenes.push("character_creation")
            case "continue" if self._latest is not None:
                self._context.load(self._latest)
            case "load":
                self._scenes.push("saves", "load")
            case "quit":
                self._scenes.quit()

    def update(self, dt: float) -> None:
        pass

    def draw(self, canvas: Canvas) -> None:
        canvas.draw(self._background)
        title_w, _ = self._title.size
        self._title.draw(canvas.size[0] - MARGIN - title_w, MARGIN)
        self._panel.draw(canvas, self.panel_rect)
        self._menu.draw()
