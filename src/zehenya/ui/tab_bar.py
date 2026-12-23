"""TabBar: abas lado a lado, com um filete dourado na ativa (docs/04).

No combate, são os grupos de ações. Recebe os nomes prontos; devolve a aba clicada. A
tecla de cada aba fica com quem usa (no combate, F1 a F4). Se os nomes cabem em partes
iguais, as abas são iguais; se não, cada uma tem a largura do nome, e nenhuma invade a
outra.
"""

from collections.abc import Sequence

from zehenya.engine.canvas import Area
from zehenya.engine.input import Action
from zehenya.ui.label import Label
from zehenya.ui.theme import Theme

LINE = 4
# O espaço de cada lado do nome, quando a aba tem a largura dele.
TAB_PADDING = 12


class TabBar:
    def __init__(self, theme: Theme, names: Sequence[str], area: Area, *, role: str = "ui") -> None:
        """`role`: a fonte do `Theme`; com muitas abas, uma menor."""
        self._theme = theme
        self._area = area
        self._names = tuple(names)
        self._labels = [Label(theme, name, role=role) for name in names]
        self.active = 0

    def tab_rect(self, index: int) -> Area:
        x, y, _, h = self._area
        widths = self._widths()
        return x + sum(widths[:index]), y, widths[index], h

    def _widths(self) -> list[float]:
        width = self._area[2]
        natural = [label.size[0] + 2 * TAB_PADDING for label in self._labels]
        equal = width / len(self._labels)
        if max(natural) <= equal:
            return [equal] * len(natural)
        extra = max(width - sum(natural), 0) / len(natural)
        return [each + extra for each in natural]

    def handle(self, action: Action) -> int | None:
        """Clique numa aba: ela fica ativa, e o índice volta."""
        if action.name != "confirm" or action.pos is None:
            return None
        for index in range(len(self._labels)):
            x, y, w, h = self.tab_rect(index)
            if x <= action.pos[0] < x + w and y <= action.pos[1] < y + h:
                self.active = index
                return index
        return None

    def draw(self) -> None:
        canvas = self._theme.canvas
        for index, (name, label) in enumerate(zip(self._names, self._labels, strict=True)):
            x, y, w, h = self.tab_rect(index)
            active = index == self.active
            label.set(name, "gold_300" if active else "parchment_200")
            width, height = label.size
            label.draw(x + (w - width) / 2, y + (h - height) / 2)
            if active:
                line = (x + w * 0.15, y + h - LINE, w * 0.7, LINE)
                canvas.fill_rect(line, self._theme.color("gold_400"))
