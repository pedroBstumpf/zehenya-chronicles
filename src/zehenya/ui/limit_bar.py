"""LimitBar: Corpo, Mente e Espírito de um personagem, quanto ainda resta (docs/04; docs/09).

A barra começa cheia e desce. Ao lado, o número, para não depender só da cor. Recebe
os valores prontos; quem sabe as Condições sob o cursor é quem usa (`hit` diz qual
barra está sob o ponto, e o `Tooltip` mostra a lista).
"""

from collections.abc import Sequence
from dataclasses import dataclass

from zehenya.engine.canvas import Area
from zehenya.ui.label import Label
from zehenya.ui.theme import Theme

BAR_HEIGHT = 12
GAP = 6


@dataclass(frozen=True)
class BarValue:
    """Uma barra: a letra (C, M, E), quanto resta e o teto."""

    letter: str
    left: int
    top: int


class LimitBar:
    def __init__(self, theme: Theme, width: float) -> None:
        self._theme = theme
        self._width = width
        self._name = Label(theme, "", role="reading")
        self._numbers = [Label(theme, "", role="measure") for _ in range(3)]
        self._rects: list[Area] = []

    def draw(self, x: float, y: float, name: str, bars: Sequence[BarValue], color: str) -> float:
        """Desenha e devolve a altura usada. `color`: a cor do nome (o ativo, em ouro)."""
        canvas, theme = self._theme.canvas, self._theme
        self._name.set(name, color)
        self._name.draw(x, y)
        top = y + self._name.size[1] + GAP
        self._rects = []
        for bar, number in zip(bars, self._numbers, strict=False):
            number.set(f"{bar.letter} {bar.left}/{bar.top}", "parchment_200")
            text_h = number.size[1]
            number.draw(x, top)
            track = (x + 150, top + (text_h - BAR_HEIGHT) / 2, self._width - 150, BAR_HEIGHT)
            canvas.fill_rect(track, theme.color("leather_700"))
            share = max(bar.left, 0) / bar.top if bar.top else 0
            fill = (track[0], track[1], track[2] * min(share, 1.0), track[3])
            canvas.fill_rect(fill, theme.color("seal_light" if share < 1 else "moss"))
            self._rects.append((x, top, self._width, text_h))
            top += text_h + GAP
        return top - y

    def hit(self, point: tuple[int, int]) -> int | None:
        """Qual barra (0, 1, 2) está sob o ponto, no último desenho."""
        for index, (x, y, w, h) in enumerate(self._rects):
            if x <= point[0] < x + w and y <= point[1] < y + h:
                return index
        return None
