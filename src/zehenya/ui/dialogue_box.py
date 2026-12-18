"""DialogueBox: retrato, nome, fala e escolhas (docs/04).

Fica embaixo da tela. Não sabe de diálogos do domínio: recebe o texto pronto e as
escolhas como `MenuItem`, e devolve a `key` da escolhida. As escolhas são um
`MenuList`, então a indisponível aparece apagada, com o motivo embaixo.
"""

from collections.abc import Sequence

from zehenya.engine.canvas import Area, Image
from zehenya.engine.input import Action
from zehenya.ui.label import Label
from zehenya.ui.menu_list import MenuItem, MenuList
from zehenya.ui.panel import Panel
from zehenya.ui.theme import Theme

PADDING = 24
GAP = 12


class DialogueBox:
    def __init__(
        self, theme: Theme, panel: Panel, area: Area, *, portrait: float, line_height: float
    ) -> None:
        """`area`: a caixa na tela. `portrait`: o lado do retrato, à esquerda."""
        self._theme = theme
        self._panel = panel
        self._area = area
        self._side = portrait
        self._line_height = line_height
        self._left = area[0] + PADDING + portrait + PADDING
        width = int(area[0] + area[2] - PADDING - self._left)
        self._width = width
        self._name = Label(theme, "", color="gold_300")
        self._text = Label(theme, "", role="reading", color="parchment_200", wrap_width=width)
        self._portrait: Image | None = None
        self._menu = self._choices([MenuItem("", "")])

    def show(
        self, portrait: Image | None, name: str, text: str, choices: Sequence[MenuItem]
    ) -> None:
        """Troca o que a caixa mostra. As escolhas ficam logo abaixo da fala."""
        self._portrait = portrait
        self._name.set(name)
        self._text.set(text)
        self._menu = self._choices(choices)

    def handle(self, action: Action) -> str | None:
        return self._menu.handle(action)

    def draw(self) -> None:
        canvas = self._theme.canvas
        x, y, _, _ = self._area
        self._panel.draw(canvas, self._area)
        if self._portrait is not None:
            canvas.draw(self._portrait, (x + PADDING, y + PADDING, self._side, self._side))
        top = y + PADDING
        self._name.draw(self._left, top)
        self._text.draw(self._left, top + self._name.size[1] + GAP)
        self._menu.draw()

    def _choices(self, items: Sequence[MenuItem]) -> MenuList:
        top = self._area[1] + PADDING + self._name.size[1] + GAP + self._text.size[1] + GAP
        return MenuList(
            self._theme,
            items,
            x=self._left,
            y=top,
            width=self._width,
            line_height=self._line_height,
        )
