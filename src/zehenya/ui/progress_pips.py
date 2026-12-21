"""ProgressPips: quadradinhos cheios e vazios, como os 5 usos de um Kit (docs/04).

Ao lado, o número ("3/5"), para não depender só da cor.
"""

from zehenya.ui.label import Label
from zehenya.ui.theme import Theme

GAP = 6


class ProgressPips:
    def __init__(self, theme: Theme, size: float = 18) -> None:
        self._theme = theme
        self._size = size
        self._number = Label(theme, "", role="measure", color="parchment_200")

    def draw(self, x: float, y: float, filled: int, total: int) -> float:
        """Desenha e devolve a largura usada."""
        canvas, side = self._theme.canvas, self._size
        for index in range(total):
            color = "gold_400" if index < filled else "leather_700"
            canvas.fill_rect((x + index * (side + GAP), y, side, side), self._theme.color(color))
        left = x + total * (side + GAP) + GAP
        self._number.set(f"{filled}/{total}")
        self._number.draw(left, y + (side - self._number.size[1]) / 2)
        return left + self._number.size[0] - x
