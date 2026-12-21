"""ItemCard: a Carta de Item (docs/04; docs/06 §7): imagem, nome, descrição, Rótulos e usos.

Recebe o texto pronto (`CardView`). Os Rótulos são `TagChip`; `explanation_at` dá a
explicação do que está sob o cursor, para o `Tooltip`.
"""

from collections.abc import Sequence
from dataclasses import dataclass

from zehenya.engine.canvas import Area, Image
from zehenya.ui.label import Label
from zehenya.ui.panel import Panel
from zehenya.ui.progress_pips import ProgressPips
from zehenya.ui.tag_chip import TagChip
from zehenya.ui.theme import Theme

PADDING = 24
GAP = 12
ICON = 128


@dataclass(frozen=True)
class ChipView:
    text: str
    explanation: str = ""


@dataclass(frozen=True)
class CardView:
    """`uses`: o que resta e o total, nos Kits."""

    icon: Image
    name: str
    text: str
    labels: Sequence[ChipView] = ()
    uses: tuple[int, int] | None = None
    note: str = ""


class ItemCard:
    def __init__(self, theme: Theme, panel: Panel, width: float) -> None:
        self._theme = theme
        self._panel = panel
        self._width = width
        inner = int(width - 2 * PADDING)
        self._name = Label(theme, "", role="heading", color="gold_300", wrap_width=inner)
        self._text = Label(theme, "", role="reading", color="parchment_200", wrap_width=inner)
        self._note = Label(theme, "", role="measure", color="gold_400", wrap_width=inner)
        self._pips = ProgressPips(theme)
        self._view: CardView | None = None
        self._chips: list[TagChip] = []
        self.rect: Area = (0, 0, 0, 0)

    def show(self, view: CardView | None) -> None:
        if view == self._view:
            return
        self._view = view
        if view is None:
            self._chips = []
            return
        self._name.set(view.name)
        self._text.set(view.text)
        self._note.set(view.note)
        self._chips = [TagChip(self._theme, c.text, explanation=c.explanation) for c in view.labels]

    def draw(self, x: float, y: float) -> float:
        """Desenha e devolve a altura usada. Sem carta, não desenha nada."""
        view = self._view
        if view is None:
            return 0
        inner = self._width - 2 * PADDING
        height = self._height(inner)
        self.rect = (x, y, self._width, height)
        self._panel.draw(self._theme.canvas, self.rect)
        top = y + PADDING
        self._theme.canvas.draw(view.icon, (x + (self._width - ICON) / 2, top, ICON, ICON))
        top += ICON + GAP
        self._name.draw(x + PADDING, top)
        top += self._name.size[1] + GAP
        top = self._draw_chips(x + PADDING, top, inner)
        if view.uses is not None:
            self._pips.draw(x + PADDING, top, *view.uses)
            top += 18 + GAP
        self._text.draw(x + PADDING, top)
        top += self._text.size[1] + GAP
        self._note.draw(x + PADDING, top)
        return height

    def explanation_at(self, point: tuple[int, int]) -> str:
        return next((chip.explanation for chip in self._chips if chip.hit(point)), "")

    def _draw_chips(self, left: float, top: float, inner: float) -> float:
        places, height = self._chip_places(inner)
        for chip, (dx, dy) in zip(self._chips, places, strict=True):
            chip.draw(left + dx, top + dy)
        return top + height

    def _chip_places(self, inner: float) -> tuple[list[tuple[float, float]], float]:
        """Onde fica cada Rótulo, em relação ao canto do primeiro, quebrando a linha
        quando não cabe, e a altura toda, com o espaço de baixo."""
        places: list[tuple[float, float]] = []
        x = y = row_h = 0.0
        for chip in self._chips:
            width, height = chip.size
            if x > 0 and x + width > inner:
                x, y = 0.0, y + row_h + GAP / 2
            places.append((x, y))
            x += width + GAP / 2
            row_h = max(row_h, height)
        return places, (y + row_h + GAP if self._chips else 0.0)

    def _height(self, inner: float) -> float:
        _, chips = self._chip_places(inner)
        uses = 18 + GAP if self._view is not None and self._view.uses is not None else 0
        labels = self._name.size[1] + self._text.size[1] + self._note.size[1]
        return 2 * PADDING + ICON + 3 * GAP + labels + chips + uses
