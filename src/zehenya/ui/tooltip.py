"""Tooltip: a explicação do que está sob o foco, num painel perto do cursor (docs/04).

Nunca sai da tela: perto da borda, abre para o outro lado.
"""

from zehenya.ui.label import Label
from zehenya.ui.panel import Panel
from zehenya.ui.theme import Theme

PADDING = 14
OFFSET = 24


class Tooltip:
    def __init__(self, theme: Theme, panel: Panel, wrap_width: int = 520) -> None:
        self._theme = theme
        self._panel = panel
        self._label = Label(theme, "", role="reading", color="parchment_50", wrap_width=wrap_width)
        self._at: tuple[int, int] | None = None

    def show(self, text: str, at: tuple[int, int]) -> None:
        self._label.set(text)
        self._at = at if text else None

    def hide(self) -> None:
        self._at = None

    def draw(self) -> None:
        if self._at is None:
            return
        screen_w, screen_h = self._theme.canvas.size
        width, height = self._label.size
        width, height = width + 2 * PADDING, height + 2 * PADDING
        x, y = self._at[0] + OFFSET, self._at[1] + OFFSET
        if x + width > screen_w:
            x = self._at[0] - OFFSET - width
        if y + height > screen_h:
            y = self._at[1] - OFFSET - height
        self._panel.draw(self._theme.canvas, (x, y, width, height))
        self._label.draw(x + PADDING, y + PADDING)
