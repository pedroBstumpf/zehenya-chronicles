"""LevelDiamond: o Nível num losango (docs/04; docs/06 §3, "A ficha").

Dourado no Aspecto, vermelho no Defeito, apagado no que falta aprender. A imagem é um
losango branco, pintado na cor da paleta; o número fica no meio, para não depender da cor.
"""

from typing import Literal

from zehenya.engine.canvas import Image
from zehenya.ui.label import Label
from zehenya.ui.theme import Theme

Kind = Literal["aspect", "flaw", "missing"]
FILL: dict[Kind, str] = {"aspect": "gold_400", "flaw": "seal_light", "missing": "leather_600"}
NUMBER: dict[Kind, str] = {"aspect": "ink", "flaw": "parchment_50", "missing": "parchment_400"}


class LevelDiamond:
    def __init__(self, theme: Theme, image: Image, size: float) -> None:
        self._theme = theme
        self._image = image
        self.size = size
        self._numbers: dict[tuple[str, str], Label] = {}

    def draw(self, x: float, y: float, level: int | None, kind: Kind) -> None:
        """Canto de cima à esquerda em (x, y). `level` None: o losango vazio."""
        theme, side = self._theme, self.size
        theme.canvas.draw(self._image, (x, y, side, side), tint=theme.color(FILL[kind]))
        if level is None:
            return
        label = self._number(str(level), NUMBER[kind])
        width, height = label.size
        label.draw(x + (side - width) / 2, y + (side - height) / 2)

    def _number(self, text: str, color: str) -> Label:
        key = (text, color)
        if key not in self._numbers:
            self._numbers[key] = Label(self._theme, text, role="measure", color=color)
        return self._numbers[key]
