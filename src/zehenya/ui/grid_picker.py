"""GridPicker: uma grade de ícones com foco, escolha e busca (docs/04).

Setas movem o foco na grade; Enter ou clique escolhe e devolve a chave. A célula
escolhida tem moldura de ouro; a marcada (`badge`, como "sugerido") ganha um selo no
canto e o texto ao lado, para não depender da cor. `set_query` deixa só as células cujo
nome contém o texto. Recebe os dados prontos.
"""

from collections.abc import Sequence
from dataclasses import dataclass

from zehenya.engine.canvas import Area, Image
from zehenya.engine.input import Action
from zehenya.ui.theme import Theme

GAP = 12
FRAME = 3
BADGE = 14


@dataclass(frozen=True)
class Cell:
    key: str
    icon: Image
    name: str
    chosen: bool = False
    badge: bool = False
    unavailable: str | None = None


class GridPicker:
    def __init__(self, theme: Theme, x: float, y: float, cell: float, columns: int) -> None:
        self._theme = theme
        self._x, self._y = x, y
        self._cell = cell
        self._columns = columns
        self._all: tuple[Cell, ...] = ()
        self._cells: tuple[Cell, ...] = ()
        self._query = ""
        self.focus = 0
        self.focused_here = True

    def set(self, cells: Sequence[Cell]) -> None:
        self._all = tuple(cells)
        self._filter()

    def set_query(self, query: str) -> None:
        self._query = query.casefold()
        self._filter()

    @property
    def focused(self) -> Cell | None:
        return self._cells[self.focus] if self._cells else None

    @property
    def height(self) -> float:
        rows = -(-len(self._cells) // self._columns)
        return rows * (self._cell + GAP)

    def cell_rect(self, index: int) -> Area:
        row, column = divmod(index, self._columns)
        step = self._cell + GAP
        return self._x + column * step, self._y + row * step, self._cell, self._cell

    def handle(self, action: Action) -> str | None:
        count = len(self._cells)
        if not count:
            return None
        steps = {"move_left": -1, "move_right": 1, "move_up": -self._columns}
        steps["move_down"] = self._columns
        if action.name in steps:
            self.focus = min(max(self.focus + steps[action.name], 0), count - 1)
        elif action.name in ("point", "confirm") and action.pos is not None:
            index = self._index_at(action.pos)
            if index is None:
                return None
            self.focus = index
        if action.name == "confirm":
            cell = self._cells[self.focus]
            return cell.key if cell.unavailable is None else None
        return None

    def draw(self) -> None:
        canvas, theme = self._theme.canvas, self._theme
        for index, cell in enumerate(self._cells):
            x, y, w, h = self.cell_rect(index)
            canvas.fill_rect((x, y, w, h), theme.color("leather_800"))
            tint = theme.color("leather_600") if cell.unavailable else (255, 255, 255)
            inset = w * 0.12
            canvas.draw(cell.icon, (x + inset, y + inset, w - 2 * inset, h - 2 * inset), tint=tint)
            if cell.badge:
                canvas.fill_rect((x + w - BADGE - 4, y + 4, BADGE, BADGE), theme.color("moss"))
            if cell.chosen:
                canvas.lines(
                    _corners(x, y, w, h), theme.color("gold_400"), width=FRAME, closed=True
                )
            if index == self.focus and self.focused_here:
                ring = (x - 4, y - 4, w + 8, h + 8)
                canvas.lines(_corners(*ring), theme.color("parchment_50"), width=2, closed=True)

    def _filter(self) -> None:
        self._cells = tuple(c for c in self._all if self._query in c.name.casefold())
        self.focus = min(self.focus, max(len(self._cells) - 1, 0))

    def _index_at(self, pos: tuple[int, int]) -> int | None:
        for index in range(len(self._cells)):
            x, y, w, h = self.cell_rect(index)
            if x <= pos[0] < x + w and y <= pos[1] < y + h:
                return index
        return None


def _corners(x: float, y: float, w: float, h: float) -> list[tuple[float, float]]:
    return [(x, y), (x + w, y), (x + w, y + h), (x, y + h)]
