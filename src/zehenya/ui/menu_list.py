"""MenuList: lista com foco, teclado e mouse (docs/04).

Uma opção indisponível continua na lista e pode receber o foco: aparece apagada,
e o motivo aparece embaixo. Assim o jogador sabe que ela existe e por que não pode usá-la.

Uma opção escolhida (`chosen`) ganha a marca • e o ouro; a nota vai à direita. Com
`per_column`, a lista quebra em colunas, e as setas para os lados passam de uma à outra.
"""

from collections.abc import Sequence
from dataclasses import dataclass

from zehenya.engine.canvas import Area
from zehenya.engine.input import POINT, Action
from zehenya.ui.label import Label
from zehenya.ui.theme import Theme

MARKER = "›"  # noqa: RUF001 — o sinal tipográfico, de propósito
CHOSEN = "•"  # a marca existe em todas as fontes do jogo
COLUMN_GAP = 24
# Cores da paleta para cada estado.
AVAILABLE, FOCUSED, UNAVAILABLE, REASON = "text", "gold_300", "leather_600", "parchment_400"
PICKED, NOTE = "gold_400", "moss"


@dataclass(frozen=True)
class MenuItem:
    key: str
    """O que `handle` devolve quando a opção é escolhida."""
    text: str
    unavailable: str | None = None
    """O motivo de não poder ser escolhida. None: disponível."""
    chosen: bool = False
    note: str = ""


class MenuList:
    def __init__(
        self,
        theme: Theme,
        items: Sequence[MenuItem],
        *,
        x: float,
        y: float,
        width: float,
        line_height: float,
        role: str = "ui",
        per_column: int | None = None,
        reason: bool = True,
    ) -> None:
        """`role`: a fonte do `Theme`; o editor usa uma menor, para caberem mais opções.
        `width`: de cada coluna. `reason` falso: quem usa mostra o motivo em outro lugar."""
        self._theme, self._role = theme, role
        self._x, self._y = x, y
        self._width, self._line_height = width, line_height
        self._per_column = per_column
        self._show_reason = reason
        self._items: tuple[MenuItem, ...] = ()
        self._labels: list[tuple[Label, Label]] = []
        self._marker = Label(theme, MARKER, role=role, color=FOCUSED)
        self._reason = Label(theme, "", role="reading", color=REASON, wrap_width=int(width))
        self.focus = 0
        self.active = True
        """Falso: outra parte da tela tem o foco, e a marca não aparece."""
        self.set_items(items)

    def move_to(self, x: float, y: float) -> None:
        """Muda onde a lista começa, para quem só sabe a posição na hora de desenhar."""
        self._x, self._y = x, y

    def set_items(self, items: Sequence[MenuItem]) -> None:
        """Troca as opções e mantém o foco, se ainda cabe."""
        self._items = tuple(items)
        while len(self._labels) < len(self._items):
            self._labels.append(
                (
                    Label(self._theme, "", role=self._role),
                    Label(self._theme, "", role="measure", color=NOTE),
                )
            )
        self.focus = min(self.focus, max(len(self._items) - 1, 0))

    @property
    def focused(self) -> MenuItem:
        return self._items[self.focus]

    @property
    def items(self) -> tuple[MenuItem, ...]:
        return self._items

    @property
    def height(self) -> float:
        """Altura das opções mais uma linha para o motivo."""
        rows = min(len(self._items), self._per_column or len(self._items))
        return (rows + 1) * self._line_height

    def item_rect(self, index: int) -> Area:
        column, row = divmod(index, self._per_column) if self._per_column else (0, index)
        x = self._x + column * (self._width + COLUMN_GAP)
        return (x, self._y + row * self._line_height, self._width, self._line_height)

    def handle(self, action: Action) -> str | None:
        """Move o foco ou escolhe. Devolve a `key` da opção escolhida, se houver."""
        if not self._items:
            return None
        if action.name in ("move_up", "move_down"):
            step = -1 if action.name == "move_up" else 1
            self.focus = (self.focus + step) % len(self._items)
        elif action.name in ("move_left", "move_right") and self._per_column:
            step = -self._per_column if action.name == "move_left" else self._per_column
            if 0 <= self.focus + step < len(self._items):
                self.focus += step
        elif action.name in (POINT, "confirm") and action.pos is not None:
            index = self._index_at(action.pos)
            if index is None:
                return None
            self.focus = index
        if action.name == "confirm" and self.focused.unavailable is None:
            return self.focused.key
        return None

    def draw(self) -> None:
        for index, (item, (label, note)) in enumerate(zip(self._items, self._labels, strict=False)):
            x, y, w, h = self.item_rect(index)
            focused = index == self.focus and self.active
            if item.unavailable is not None:
                color = UNAVAILABLE
            elif focused:
                color = FOCUSED
            else:
                color = PICKED if item.chosen else AVAILABLE
            label.set(f"{CHOSEN} {item.text}" if item.chosen else item.text, color)
            text_y = y + (h - label.size[1]) / 2
            if focused:
                self._marker.draw(x, text_y)
            label.draw(x + self._marker.size[0] * 2, text_y)
            note.set(item.note)
            note.draw(x + w - note.size[0], y + (h - note.size[1]) / 2)
        if self._show_reason and self._items:
            self._reason.set(self.focused.unavailable or "")
            self._reason.draw(self._x, self._y + self.height - self._line_height)

    def _index_at(self, pos: tuple[int, int]) -> int | None:
        for index in range(len(self._items)):
            x, y, w, h = self.item_rect(index)
            if x <= pos[0] < x + w and y <= pos[1] < y + h:
                return index
        return None
