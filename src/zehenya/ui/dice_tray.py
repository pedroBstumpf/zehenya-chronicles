"""DiceTray: os dados rolando, depois a conta e a faixa do resultado (docs/04).

Recebe os dados que o domínio já rolou e a linha da conta pronta ("10 + 10 + 6 = 26 ·
Crítico"). Rolar é só a animação: as faces trocam por tempo, sem sorte nenhuma, e
param nos valores de verdade. Some sozinho depois de um tempo.
"""

from collections.abc import Sequence

from zehenya.engine.canvas import Area
from zehenya.ui.label import Label
from zehenya.ui.panel import Panel
from zehenya.ui.theme import Theme

PADDING = 16
DIE = 56
GAP = 10
SIDES = 12
# Quantas trocas de face por segundo, enquanto rola.
SPIN = 18


class DiceTray:
    def __init__(
        self, theme: Theme, panel: Panel, area: Area, *, rolling: float, shown: float
    ) -> None:
        self._theme = theme
        self._panel = panel
        self._area = area
        self._rolling, self._shown = rolling, shown
        self._faces: tuple[int, ...] = ()
        self._kept: frozenset[int] = frozenset()
        self._dice = [Label(theme, "", role="measure") for _ in range(4)]
        self._line = Label(theme, "", role="reading", color="parchment_50", wrap_width=int(area[2]))
        self._time = 0.0

    @property
    def visible(self) -> bool:
        return bool(self._faces) and self._time < self._rolling + self._shown

    def show(self, faces: Sequence[int], kept: Sequence[int], line: str) -> None:
        """`kept`: os índices dos dados que contam (o chefe rola 3 e fica com 2)."""
        self._faces, self._kept = tuple(faces), frozenset(kept)
        self._line.set(line)
        self._time = 0.0

    def update(self, dt: float) -> None:
        self._time += dt

    def draw(self) -> None:
        if not self.visible:
            return
        canvas, theme = self._theme.canvas, self._theme
        self._panel.draw(canvas, self._area)
        x, y, _, _ = self._area
        rolling = self._time < self._rolling
        for index, (face, label) in enumerate(zip(self._faces, self._dice, strict=False)):
            if rolling:
                face = (int(self._time * SPIN) + index * 5) % SIDES + 1
            box = (x + PADDING + index * (DIE + GAP), y + PADDING, DIE, DIE)
            kept = index in self._kept
            canvas.fill_rect(box, theme.color("parchment_50" if kept else "leather_700"))
            label.set(str(face), "leather_950" if kept else "parchment_400")
            width, height = label.size
            label.draw(box[0] + (DIE - width) / 2, box[1] + (DIE - height) / 2)
        if not rolling:
            self._line.draw(x + PADDING, y + PADDING + DIE + GAP)
