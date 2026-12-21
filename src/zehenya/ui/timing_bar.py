"""TimingBar: o teste de tempo da Reação (docs/09, "Teste de tempo"; ADR-0014).

Um marcador atravessa a barra uma vez; o jogador o para na faixa clara. O resultado é
o grau do acerto, `center`, `band` ou `miss`, nunca segundos: é o que o domínio recebe.
Se o marcador chega ao fim sem parar, é `miss`. A duração e as larguras vêm de dados,
por modo (normal, calmo).
"""

from zehenya.engine.canvas import Area
from zehenya.ui.label import Label
from zehenya.ui.theme import Theme

MARKER = 6
# Onde fica o meio da faixa, na largura da barra: depois do meio, para dar tempo de ver.
SPOT = 0.62


class TimingBar:
    def __init__(self, theme: Theme, area: Area) -> None:
        self._theme = theme
        self._area = area
        self._label = Label(theme, "", role="measure", color="parchment_50")
        self._seconds = 1.0
        self._band = 0.2
        self._center = 0.05
        self._time = 0.0
        self.running = False
        self.result: str | None = None

    def start(self, seconds: float, band: float, center: float) -> None:
        """`band` e `center`: largura da faixa e do centro, em parte da barra."""
        self._seconds, self._band, self._center = seconds, band, center
        self._time, self.running, self.result = 0.0, True, None

    def update(self, dt: float) -> None:
        if not self.running:
            return
        self._time += dt
        if self._time >= self._seconds:
            self._finish("miss")

    def stop(self) -> str:
        """Para o marcador onde está e devolve o grau."""
        if self.running:
            spot = self._time / self._seconds
            if abs(spot - SPOT) <= self._center / 2:
                self._finish("center")
            elif abs(spot - SPOT) <= self._band / 2:
                self._finish("band")
            else:
                self._finish("miss")
        return self.result or "miss"

    def draw(self, caption: str) -> None:
        canvas, theme = self._theme.canvas, self._theme
        x, y, w, h = self._area
        canvas.fill_rect(self._area, theme.color("leather_700"))
        band = (x + w * (SPOT - self._band / 2), y, w * self._band, h)
        canvas.fill_rect(band, theme.color("parchment_200"))
        middle = (x + w * (SPOT - self._center / 2), y, w * self._center, h)
        canvas.fill_rect(middle, theme.color("gold_400"))
        spot = min(self._time / self._seconds, 1.0)
        canvas.fill_rect((x + w * spot - MARKER / 2, y - 6, MARKER, h + 12), theme.color("seal"))
        self._label.set(caption)
        self._label.draw(x, y + h + 8)

    def _finish(self, result: str) -> None:
        self.running, self.result = False, result
