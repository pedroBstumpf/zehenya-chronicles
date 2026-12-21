"""TextField: um campo de texto de uma linha, como o nome do personagem (docs/04).

Quem usa liga a digitação no `InputMap` quando o campo ganha o foco (`editing`) e
desliga quando `handle` devolve `done` (Enter) ou `cancel` (Esc, que volta ao texto de
antes). Vazio, mostra a dica apagada.
"""

from typing import Literal

from zehenya.engine.canvas import Area
from zehenya.engine.input import TEXT, TEXT_BACK, Action
from zehenya.ui.label import Label
from zehenya.ui.theme import Theme

PADDING = 12
CURSOR = "|"


class TextField:
    def __init__(
        self, theme: Theme, area: Area, *, hint: str = "", limit: int = 24, role: str = "reading"
    ) -> None:
        self._theme = theme
        self.area = area
        self._hint = hint
        self._limit = limit
        self._label = Label(theme, "", role=role)
        self.value = ""
        self.editing = False
        self._before = ""

    def start(self) -> None:
        self.editing, self._before = True, self.value

    def handle(self, action: Action) -> Literal["done", "cancel"] | None:
        """Digitando: acrescenta, apaga ou termina. Fora da edição, não faz nada."""
        if not self.editing:
            return None
        if action.name == TEXT:
            self.value = (self.value + action.text)[: self._limit]
        elif action.name == TEXT_BACK:
            self.value = self.value[:-1]
        elif action.name == "confirm":
            self.editing = False
            return "done"
        elif action.name == "cancel":
            self.editing, self.value = False, self._before
            return "cancel"
        return None

    def hit(self, point: tuple[int, int]) -> bool:
        x, y, w, h = self.area
        return x <= point[0] < x + w and y <= point[1] < y + h

    def draw(self, focused: bool = False) -> None:
        theme, canvas = self._theme, self._theme.canvas
        x, y, w, h = self.area
        canvas.fill_rect(self.area, theme.color("leather_800"))
        edge = "gold_400" if self.editing else "gold_700" if focused else "leather_600"
        canvas.lines(
            [(x, y), (x + w, y), (x + w, y + h), (x, y + h)],
            theme.color(edge),
            width=2,
            closed=True,
        )
        if self.value or self.editing:
            text = self.value + (CURSOR if self.editing else "")
            self._label.set(text, "parchment_50")
        else:
            self._label.set(self._hint, "leather_600")
        self._label.draw(x + PADDING, y + (h - self._label.size[1]) / 2)
