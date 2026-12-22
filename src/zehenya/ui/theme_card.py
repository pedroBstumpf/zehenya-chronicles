"""ThemeCard: um Tema (docs/04; docs/06 §3): o nome, os Aspectos e o Defeito, cada um com
o Nível num `LevelDiamond`, e o Objetivo embaixo, numa linha só.

Recebe o texto pronto (`ThemeView`). `row_at` diz que linha está sob o ponto (-1: o nome),
para a criação mexer nela.
"""

from collections.abc import Sequence
from dataclasses import dataclass

from zehenya.engine.canvas import Area
from zehenya.ui.label import Label
from zehenya.ui.level_diamond import Kind, LevelDiamond
from zehenya.ui.panel import Panel
from zehenya.ui.theme import Theme

PADDING = 20
GAP = 12
NAME = -1


@dataclass(frozen=True)
class TraitView:
    """Uma linha: nome, Nível (None: vaga ainda vazia) e o tipo do losango. `note`: um
    texto curto à direita, como "par"."""

    name: str
    level: int | None
    kind: Kind
    note: str = ""


@dataclass(frozen=True)
class ThemeView:
    """`goal`: a linha do Objetivo; vazia, não aparece."""

    name: str
    traits: Sequence[TraitView]
    goal: str = ""


class ThemeCard:
    def __init__(
        self, theme: Theme, panel: Panel, diamond: LevelDiamond, width: float, line: float
    ) -> None:
        self._theme = theme
        self._panel = panel
        self._diamond = diamond
        self.width = width
        self._line = line
        self._name = Label(theme, "", role="heading", color="gold_300")
        self._rows: list[tuple[Label, Label]] = []
        self._goal = Label(theme, "", role="reading", color="parchment_400")
        self._rects: list[Area] = []
        self.rect: Area = (0, 0, 0, 0)

    def height(self, rows: int) -> float:
        return 2 * PADDING + self._line + GAP + rows * self._line

    def name_rect(self) -> Area:
        x, y, w, _ = self.rect
        return x + PADDING, y + PADDING, w - 2 * PADDING, self._line

    def draw(
        self,
        x: float,
        y: float,
        view: ThemeView,
        *,
        focus: int | None = None,
        active: bool = False,
        show_name: bool = True,
    ) -> float:
        """Desenha e devolve a altura. `focus`: a linha com o foco (-1, o nome). `active`:
        o Tema que recebe o próximo Aspecto, com a moldura em ouro. `show_name` falso: quem
        usa desenha um campo de texto em `name_rect`."""
        theme = self._theme
        rows = len(view.traits) + (1 if view.goal else 0)
        self.rect = (x, y, self.width, self.height(rows))
        self._panel.draw(theme.canvas, self.rect)
        if active:
            theme.canvas.lines(_corners(self.rect), theme.color("gold_400"), width=3, closed=True)
        if show_name:
            self._name.set(view.name, "gold_300" if focus == NAME else "parchment_50")
            self._name.draw(x + PADDING, y + PADDING)
        while len(self._rows) < len(view.traits):
            self._rows.append(
                (Label(theme, "", role="reading"), Label(theme, "", role="measure", color="moss"))
            )
        self._rects = []
        top = y + PADDING + self._line + GAP
        side = self._diamond.size
        for index, (trait, (name, note)) in enumerate(zip(view.traits, self._rows, strict=False)):
            row = (x + PADDING, top, self.width - 2 * PADDING, self._line)
            self._rects.append(row)
            if index == focus:
                theme.canvas.fill_rect(row, theme.color("leather_700"))
            self._diamond.draw(row[0], top + (self._line - side) / 2, trait.level, trait.kind)
            color = "gold_300" if index == focus else "text"
            if trait.level is None:
                color = "leather_600"
            name.set(trait.name, color)
            name.draw(row[0] + side + GAP, top + (self._line - name.size[1]) / 2)
            note.set(trait.note)
            note.draw(row[0] + row[2] - note.size[0], top + (self._line - note.size[1]) / 2)
            top += self._line
        if view.goal:
            self._goal.set(view.goal)
            self._goal.draw(x + PADDING, top + (self._line - self._goal.size[1]) / 2)
        return self.rect[3]

    def row_at(self, point: tuple[int, int]) -> int | None:
        """A linha sob o ponto, no último desenho; -1 é o nome."""
        for index, (x, y, w, h) in enumerate(self._rects):
            if x <= point[0] < x + w and y <= point[1] < y + h:
                return index
        x, y, w, h = self.name_rect()
        if x <= point[0] < x + w and y <= point[1] < y + h:
            return NAME
        return None


def _corners(rect: Area) -> list[tuple[float, float]]:
    x, y, w, h = rect
    return [(x, y), (x + w, y), (x + w, y + h), (x, y + h)]
