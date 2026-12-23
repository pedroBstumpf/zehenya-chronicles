"""LimitBar: Corpo, Mente e Espírito de um personagem, quanto ainda resta (docs/04; docs/09).

Uma linha: o nome e, à direita, as três colunas, cada uma com a letra, o que resta e uma
barra fina, que começa cheia e desce. O número fica para não depender só da cor. Recebe
os valores prontos; quem sabe as Condições sob o cursor é quem usa (`hit` diz qual
barra está sob o ponto, e o `Tooltip` mostra a lista).
"""

from collections.abc import Sequence
from dataclasses import dataclass

from zehenya.engine.canvas import Area
from zehenya.ui.label import Label
from zehenya.ui.theme import Theme

BAR_HEIGHT = 6
GAP = 4
# A largura de cada coluna (C, M, E): cabe "C 24".
COLUMN = 84


@dataclass(frozen=True)
class BarValue:
    """Uma barra: a letra (C, M, E), quanto resta e o teto."""

    letter: str
    left: int
    top: int


class LimitBar:
    def __init__(self, theme: Theme, width: float) -> None:
        """`width`: a linha toda, com o nome; as colunas ficam na ponta direita."""
        self._theme = theme
        self._width = width
        self._name = Label(theme, "", role="reading")
        self._numbers = [Label(theme, "", role="measure") for _ in range(3)]
        self._rects: list[Area] = []

    @property
    def row_height(self) -> float:
        """A altura da linha: o nome, ou o número com a barra embaixo, o que for maior."""
        theme = self._theme
        number = theme.font("measure").get_linesize() + GAP + BAR_HEIGHT
        return max(theme.font("reading").get_linesize(), number)

    def draw(self, x: float, y: float, name: str, bars: Sequence[BarValue], color: str) -> float:
        """Desenha e devolve a altura usada. `color`: a cor do nome (o ativo, em ouro)."""
        canvas, theme = self._theme.canvas, self._theme
        height = self.row_height
        self._name.set(name, color)
        self._name.draw(x, y + (height - self._name.size[1]) / 2)
        left = x + self._width - 3 * COLUMN
        self._rects = []
        for bar, number in zip(bars, self._numbers, strict=False):
            share = max(bar.left, 0) / bar.top if bar.top else 0
            number.set(f"{bar.letter} {max(bar.left, 0)}", "parchment_200")
            number.draw(left, y)
            track = (left, y + number.size[1] + GAP, COLUMN - 2 * GAP, BAR_HEIGHT)
            canvas.fill_rect(track, theme.color("leather_700"))
            fill = (track[0], track[1], track[2] * min(share, 1.0), track[3])
            canvas.fill_rect(fill, theme.color("seal_light" if share < 1 else "moss"))
            self._rects.append((left, y, COLUMN, height))
            left += COLUMN
        return height

    def hit(self, point: tuple[int, int]) -> int | None:
        """Qual barra (0, 1, 2) está sob o ponto, no último desenho."""
        for index, (x, y, w, h) in enumerate(self._rects):
            if x <= point[0] < x + w and y <= point[1] < y + h:
                return index
        return None
