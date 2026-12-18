"""ConfirmDialog: confirma uma ação sem volta (docs/04).

Uma pergunta e duas opções, no meio da tela. O foco começa no "não": um Enter
apressado não apaga nada. Esc também responde não.
"""

from zehenya.engine.canvas import Area
from zehenya.engine.input import Action
from zehenya.ui.label import Label
from zehenya.ui.menu_list import MenuItem, MenuList
from zehenya.ui.panel import Panel
from zehenya.ui.theme import Theme

PADDING = 32
GAP = 16
YES, NO = "yes", "no"


class ConfirmDialog:
    def __init__(
        self,
        theme: Theme,
        panel: Panel,
        question: str,
        *,
        yes: str,
        no: str,
        width: float,
        line_height: float,
    ) -> None:
        self._theme = theme
        self._panel = panel
        inner = width - 2 * PADDING
        self._question = Label(theme, question, role="reading", wrap_width=int(inner))
        items = [MenuItem(YES, yes), MenuItem(NO, no)]
        # A altura do menu inclui a linha do motivo, que aqui fica vazia: vira margem.
        height = 2 * PADDING + self._question.size[1] + GAP + len(items) * line_height
        screen_w, screen_h = theme.canvas.size
        x, y = (screen_w - width) / 2, (screen_h - height) / 2
        self.area: Area = (x, y, width, height)
        self._menu = MenuList(
            theme,
            items,
            x=x + PADDING,
            y=y + PADDING + self._question.size[1] + GAP,
            width=inner,
            line_height=line_height,
        )
        self._menu.focus = 1

    def handle(self, action: Action) -> bool | None:
        """True: sim. False: não, ou Esc. None: ainda não respondeu."""
        if action.name == "cancel":
            return False
        key = self._menu.handle(action)
        return None if key is None else key == YES

    def draw(self) -> None:
        x, y, _, _ = self.area
        self._panel.draw(self._theme.canvas, self.area)
        self._question.draw(x + PADDING, y + PADDING)
        self._menu.draw()
