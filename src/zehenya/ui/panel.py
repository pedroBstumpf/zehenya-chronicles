"""Panel: moldura de 9 partes (docs/04).

Os cantos ficam do mesmo tamanho; as bordas esticam num sentido e o meio nos dois.
Assim uma imagem pequena faz um painel de qualquer tamanho sem deformar os cantos.
"""

from zehenya.engine.canvas import Area, Canvas, Image


class Panel:
    def __init__(self, image: Image, slice_: float, border: float) -> None:
        """`slice_`: fração do lado da imagem que é canto (0,25 = um quarto).
        `border`: tamanho do canto na tela, em unidades da tela lógica.

        O canto é dado em fração, e não em pixels, para a arte definitiva poder ter
        outra resolução que a do provisório.
        """
        self._image = image
        self._slice = slice_
        self._border = border

    def draw(self, canvas: Canvas, rect: Area) -> None:
        width, height = self._image.size
        cut_x, cut_y = width * self._slice, height * self._slice
        x, y, w, h = rect
        b = self._border
        src_cols = ((0, cut_x), (cut_x, width - 2 * cut_x), (width - cut_x, cut_x))
        src_rows = ((0, cut_y), (cut_y, height - 2 * cut_y), (height - cut_y, cut_y))
        dst_cols = ((x, b), (x + b, w - 2 * b), (x + w - b, b))
        dst_rows = ((y, b), (y + b, h - 2 * b), (y + h - b, b))
        for (sy, sh), (dy, dh) in zip(src_rows, dst_rows, strict=True):
            for (sx, sw), (dx, dw) in zip(src_cols, dst_cols, strict=True):
                canvas.draw(self._image, (dx, dy, dw, dh), src=(sx, sy, sw, sh))
