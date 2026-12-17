"""MenuList: lista com foco, teclado e mouse (docs/04).

Uma opção indisponível continua na lista e pode receber o foco: aparece apagada,
e o motivo aparece embaixo. Assim o jogador sabe que ela existe e por que não pode usá-la.
"""

from collections.abc import Sequence
from dataclasses import dataclass

from zehenya.engine.canvas import Area
from zehenya.engine.input import POINT, Action
from zehenya.ui.label import Label
from zehenya.ui.theme import Theme

MARKER = "›"  # noqa: RUF001 — o sinal tipográfico, de propósito
# Cores da paleta para cada estado.
AVAILABLE, FOCUSED, UNAVAILABLE, REASON = "text", "gold_300", "leather_600", "parchment_400"


@dataclass(frozen=True)
class MenuItem:
    key: str
    """O que `handle` devolve quando a opção é escolhida."""
    text: str
    unavailable: str | None = None
    """O motivo de não poder ser escolhida. None: disponível."""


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
    ) -> None:
        """`role`: a fonte do `Theme`; o editor usa uma menor, para caberem mais opções."""
        self._items = tuple(items)
        self._x, self._y = x, y
        self._width, self._line_height = width, line_height
        self._labels = [Label(theme, item.text, role=role) for item in self._items]
        self._marker = Label(theme, MARKER, role=role, color=FOCUSED)
        self._reason = Label(theme, "", role="reading", color=REASON, wrap_width=int(width))
        self.focus = 0

    @property
    def focused(self) -> MenuItem:
        return self._items[self.focus]

    @property
    def height(self) -> float:
        """Altura das opções mais uma linha para o motivo."""
        return (len(self._items) + 1) * self._line_height

    def item_rect(self, index: int) -> Area:
        return (self._x, self._y + index * self._line_height, self._width, self._line_height)

    def handle(self, action: Action) -> str | None:
        """Move o foco ou escolhe. Devolve a `key` da opção escolhida, se houver."""
        if action.name in ("move_up", "move_down"):
            step = -1 if action.name == "move_up" else 1
            self.focus = (self.focus + step) % len(self._items)
        elif action.name in (POINT, "confirm") and action.pos is not None:
            index = self._index_at(action.pos)
            if index is None:
                return None
            self.focus = index
        if action.name == "confirm" and self.focused.unavailable is None:
            return self.focused.key
        return None

    def draw(self) -> None:
        for index, (item, label) in enumerate(zip(self._items, self._labels, strict=True)):
            x, y, _, h = self.item_rect(index)
            focused = index == self.focus
            if item.unavailable is not None:
                color = UNAVAILABLE
            else:
                color = FOCUSED if focused else AVAILABLE
            label.set(item.text, color)
            text_y = y + (h - label.size[1]) / 2
            if focused:
                self._marker.draw(x, text_y)
            label.draw(x + self._marker.size[0] * 2, text_y)
        self._reason.set(self.focused.unavailable or "")
        self._reason.draw(self._x, self._y + len(self._items) * self._line_height)

    def _index_at(self, pos: tuple[int, int]) -> int | None:
        for index in range(len(self._items)):
            x, y, w, h = self.item_rect(index)
            if x <= pos[0] < x + w and y <= pos[1] < y + h:
                return index
        return None
