"""ReactionPanel: as Reações possíveis, com o que se recebe em cada uma (docs/04, "Painel
de Reação").

Recebe o texto pronto: o título (quem reage, o cansaço, a Ameaça), uma opção por
Reação e o rodapé com o modo do teste de tempo. As teclas 1 a 3 escolhem; Enter ou
Espaço repete a marcada (a sugerida, ou a última). O jogo espera o tempo que for.
"""

from collections.abc import Sequence
from dataclasses import dataclass

from zehenya.engine.canvas import Area
from zehenya.engine.input import POINT, Action
from zehenya.ui.label import Label
from zehenya.ui.panel import Panel
from zehenya.ui.theme import Theme

PADDING = 24
GAP = 10
CHOOSE = ("choose_1", "choose_2", "choose_3")


@dataclass(frozen=True)
class ReactionOption:
    key: str
    title: str
    detail: str


class ReactionPanel:
    def __init__(self, theme: Theme, panel: Panel, area: Area) -> None:
        self._theme = theme
        self._panel = panel
        self.area = area
        self._title = Label(theme, "", role="reading", color="parchment_50")
        self._footer = Label(theme, "", role="measure", color="parchment_400")
        self._options: list[ReactionOption] = []
        self._labels: list[tuple[Label, Label]] = []
        self.focus = 0

    def show(self, title: str, options: Sequence[ReactionOption], footer: str, focus: int) -> None:
        self._title.set(title)
        self._footer.set(footer)
        self._options = list(options)
        detail_width = int(self._option_rect(0)[2])
        self._labels = [
            (
                Label(self._theme, option.title),
                Label(self._theme, option.detail, role="measure", wrap_width=detail_width),
            )
            for option in options
        ]
        self.focus = min(focus, len(options) - 1)

    def handle(self, action: Action) -> str | None:
        """A `key` da Reação escolhida, se o jogador escolheu agora."""
        if action.name in CHOOSE:
            index = CHOOSE.index(action.name)
            return self._options[index].key if index < len(self._options) else None
        if action.name in ("move_left", "move_right") and self._options:
            step = -1 if action.name == "move_left" else 1
            self.focus = (self.focus + step) % len(self._options)
            return None
        if action.pos is not None and action.name in (POINT, "confirm"):
            for index in range(len(self._options)):
                x, y, w, h = self._option_rect(index)
                if x <= action.pos[0] < x + w and y <= action.pos[1] < y + h:
                    self.focus = index
                    return self._options[index].key if action.name == "confirm" else None
            return None
        if action.name == "confirm" and self._options:
            return self._options[self.focus].key
        return None

    def draw(self) -> None:
        canvas = self._theme.canvas
        self._panel.draw(canvas, self.area)
        x, y, _, h = self.area
        self._title.draw(x + PADDING, y + PADDING)
        for index, (title, detail) in enumerate(self._labels):
            ox, oy, ow, oh = self._option_rect(index)
            if index == self.focus:
                canvas.fill_rect((ox, oy, ow, oh), self._theme.color("leather_800"))
                canvas.lines(
                    [(ox, oy), (ox + ow, oy), (ox + ow, oy + oh), (ox, oy + oh)],
                    self._theme.color("gold_300"),
                    closed=True,
                )
            title.set(self._options[index].title, "gold_300" if index == self.focus else "text")
            title.draw(ox + GAP, oy + GAP)
            detail.draw(ox + GAP, oy + GAP + title.size[1] + GAP / 2)
        footer_w, footer_h = self._footer.size
        self._footer.draw(x + self.area[2] - PADDING - footer_w, y + h - PADDING - footer_h)

    def _option_rect(self, index: int) -> Area:
        x, y, w, h = self.area
        count = max(len(self._options), 1)
        top = y + PADDING + self._title.size[1] + GAP
        width = (w - 2 * PADDING - GAP * (count - 1)) / count
        height = h - (top - y) - PADDING - self._footer.size[1] - GAP
        return x + PADDING + index * (width + GAP), top, width, height
