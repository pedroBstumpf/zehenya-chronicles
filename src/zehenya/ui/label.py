"""Label: texto com quebra de linha e cor da paleta (docs/04)."""

from zehenya.engine.canvas import Image
from zehenya.ui.theme import Theme


class Label:
    def __init__(
        self, theme: Theme, text: str, *, role: str = "ui", color: str = "text", wrap_width: int = 0
    ) -> None:
        self._theme = theme
        self._role = role
        self._wrap_width = wrap_width
        self._text = ""
        self._color = color
        self._image: Image | None = None
        self.set(text, color)

    @property
    def text(self) -> str:
        return self._text

    @property
    def size(self) -> tuple[int, int]:
        """Largura e altura do texto. (0, 0) se ele estiver vazio."""
        return self._image.size if self._image else (0, 0)

    def set(self, text: str, color: str | None = None) -> None:
        """Troca o texto ou a cor. Só redesenha a imagem se algo mudou."""
        color = color or self._color
        if self._image is not None and (text, color) == (self._text, self._color):
            return
        self._text, self._color = text, color
        # Texto vazio não vira imagem: o SDL não cria textura de largura zero.
        self._image = self._theme.text(text, self._role, color, self._wrap_width) if text else None

    def draw(self, x: float, y: float) -> None:
        """Desenha com o canto de cima à esquerda em (x, y)."""
        if self._image is not None:
            width, height = self._image.size
            self._theme.canvas.draw(self._image, (x, y, width, height))
