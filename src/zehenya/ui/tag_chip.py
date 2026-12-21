"""TagChip: uma tag ou Rótulo numa pílula, com ícone (se houver), nome e explicação (docs/04).

O nome está sempre escrito, para não depender da cor nem do ícone. A explicação aparece
no `Tooltip` de quem usa: `hit` diz se o ponto está sobre a pílula.
"""

from zehenya.engine.canvas import Area, Image
from zehenya.ui.label import Label
from zehenya.ui.theme import Theme

PADDING = 10
GAP = 6


class TagChip:
    def __init__(
        self,
        theme: Theme,
        text: str,
        *,
        explanation: str = "",
        icon: Image | None = None,
        color: str = "parchment_200",
        fill: str = "leather_700",
    ) -> None:
        self._theme = theme
        self._label = Label(theme, text, role="measure", color=color)
        self._icon = icon
        self._fill = fill
        self.explanation = explanation
        self.rect: Area = (0, 0, 0, 0)

    @property
    def size(self) -> tuple[float, float]:
        width, height = self._label.size
        icon = height + GAP if self._icon is not None else 0
        return width + icon + 2 * PADDING, height + PADDING

    def draw(self, x: float, y: float) -> None:
        width, height = self.size
        self.rect = (x, y, width, height)
        self._theme.canvas.fill_rect(self.rect, self._theme.color(self._fill))
        left = x + PADDING
        text_h = self._label.size[1]
        if self._icon is not None:
            self._theme.canvas.draw(self._icon, (left, y + PADDING / 2, text_h, text_h))
            left += text_h + GAP
        self._label.draw(left, y + PADDING / 2)

    def hit(self, point: tuple[int, int]) -> bool:
        x, y, w, h = self.rect
        return x <= point[0] < x + w and y <= point[1] < y + h
