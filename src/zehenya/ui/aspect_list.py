"""AspectList: os Aspectos de um arquétipo, com o Nível e a escolha (docs/04; docs/06 §3).

No alto, o arquétipo, trocado com as setas laterais (teclado ou clique). Cada linha tem
o Nível num `LevelDiamond` (apagado se o personagem não tem o Aspecto), o nome e uma
nota curta à direita, como "par". Recebe o texto pronto; devolve a chave escolhida.
Uma linha indisponível pode ter o foco, e o motivo fica com quem usa (`focused`).
"""

from collections.abc import Sequence
from dataclasses import dataclass

from zehenya.engine.canvas import Area
from zehenya.engine.input import Action
from zehenya.ui.label import Label
from zehenya.ui.level_diamond import LevelDiamond
from zehenya.ui.theme import Theme

GAP = 12
CHOSEN = "•"  # a marca existe em todas as fontes do jogo


@dataclass(frozen=True)
class AspectRow:
    key: str
    name: str
    level: int | None = None
    chosen: bool = False
    note: str = ""
    unavailable: str | None = None


@dataclass(frozen=True)
class ArchetypeView:
    name: str
    rows: Sequence[AspectRow]


class AspectList:
    def __init__(self, theme: Theme, diamond: LevelDiamond, area: Area, line: float) -> None:
        self._theme = theme
        self._diamond = diamond
        self._area = area
        self._line = line
        self._archetypes: tuple[ArchetypeView, ...] = ()
        self._header = Label(theme, "", role="heading", color="gold_300")
        self._arrows = (
            Label(theme, "‹", role="heading", color="gold_400"),  # noqa: RUF001
            Label(theme, "›", role="heading", color="gold_400"),  # noqa: RUF001
        )
        self._rows: list[tuple[Label, Label, Label]] = []
        self.active = 0
        self.focus = 0
        self.focused_here = True

    def set(self, archetypes: Sequence[ArchetypeView]) -> None:
        """Troca as linhas e mantém o arquétipo e o foco, se ainda existem."""
        self._archetypes = tuple(archetypes)
        self.active = min(self.active, len(self._archetypes) - 1)
        self.focus = min(self.focus, max(len(self._rows_now()) - 1, 0))

    @property
    def focused(self) -> AspectRow | None:
        rows = self._rows_now()
        return rows[self.focus] if rows else None

    def contains(self, point: tuple[int, int]) -> bool:
        x, y, w, h = self._area
        return x <= point[0] < x + w and y <= point[1] < y + h

    def handle(self, action: Action) -> str | None:
        """Move o foco ou troca o arquétipo. Devolve a chave escolhida, se houver."""
        rows = self._rows_now()
        match action.name:
            case "move_up" | "move_down" if rows:
                step = -1 if action.name == "move_up" else 1
                self.focus = (self.focus + step) % len(rows)
            case "move_left" | "move_right":
                self._turn(-1 if action.name == "move_left" else 1)
            case "confirm" | "point" if action.pos is not None:
                return self._at(action.name, action.pos, rows)
            case "confirm" if rows and rows[self.focus].unavailable is None:
                return rows[self.focus].key
        return None

    def draw(self) -> None:
        theme = self._theme
        x, y, w, _ = self._area
        view = self._archetypes[self.active]
        self._header.set(view.name)
        left, right = self._arrows
        left.draw(x, y)
        right.draw(x + w - right.size[0], y)
        self._header.draw(x + (w - self._header.size[0]) / 2, y)
        rows = view.rows
        while len(self._rows) < len(rows):
            self._rows.append(
                (
                    Label(theme, "", role="reading"),
                    Label(theme, "", role="measure", color="moss"),
                    Label(theme, CHOSEN, role="reading", color="gold_400"),
                )
            )
        side = self._diamond.size
        for index, (row, (name, note, mark)) in enumerate(zip(rows, self._rows, strict=False)):
            rx, ry, rw, rh = self._row_rect(index)
            focused = index == self.focus and self.focused_here
            if focused:
                theme.canvas.fill_rect((rx, ry, rw, rh), theme.color("leather_700"))
            self._diamond.draw(
                rx, ry + (rh - side) / 2, row.level, "aspect" if row.level else "missing"
            )
            color = "gold_300" if focused else "text"
            if row.unavailable is not None:
                color = "leather_600"
            elif row.chosen:
                color = "gold_400"
            name.set(row.name, color)
            name_x = rx + side + GAP
            name.draw(name_x, ry + (rh - name.size[1]) / 2)
            if row.chosen:
                mark.draw(name_x + name.size[0] + GAP, ry + (rh - mark.size[1]) / 2)
            note.set(row.note)
            note.draw(rx + rw - note.size[0], ry + (rh - note.size[1]) / 2)

    def _rows_now(self) -> Sequence[AspectRow]:
        return self._archetypes[self.active].rows if self._archetypes else ()

    def _turn(self, step: int) -> None:
        self.active = (self.active + step) % len(self._archetypes)
        self.focus = 0

    def _row_rect(self, index: int) -> Area:
        x, y, w, _ = self._area
        top = y + self._header.size[1] + GAP
        return x, top + index * self._line, w, self._line

    def _at(self, name: str, pos: tuple[int, int], rows: Sequence[AspectRow]) -> str | None:
        px, py = pos
        x, y, w, _ = self._area
        header_h = self._header.size[1]
        if name == "confirm" and y <= py < y + header_h:
            if x <= px < x + w / 3:
                self._turn(-1)
            elif px >= x + 2 * w / 3:
                self._turn(1)
            return None
        for index in range(len(rows)):
            rx, ry, rw, rh = self._row_rect(index)
            if rx <= px < rx + rw and ry <= py < ry + rh:
                self.focus = index
                if name == "confirm" and rows[index].unavailable is None:
                    return rows[index].key
        return None
