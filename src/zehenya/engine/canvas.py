"""Única porta de desenho do jogo (ADR-0011).

Desenha pelo `Renderer` do SDL: usa a placa de vídeo quando há uma e, sem ela,
o próprio SDL desenha pela CPU. O resto do jogo não sabe qual dos dois está em uso.
"""

import pygame
from pygame._sdl2 import video

Color = tuple[int, int, int]
Area = tuple[float, float, float, float]

WHITE: Color = (255, 255, 255)


class Image:
    """Imagem já entregue à placa de vídeo. Nasce em `Canvas.load`."""

    __slots__ = ("_texture",)

    def __init__(self, texture: video.Texture) -> None:
        self._texture = texture

    @property
    def size(self) -> tuple[int, int]:
        return self._texture.width, self._texture.height


class Canvas:
    """Janela e tudo o que se desenha nela.

    Os desenhos de um quadro se acumulam e só aparecem em `present`. A placa de
    vídeo agrupa os pedidos e faz todos de uma vez, o que é mais rápido que um a um.
    """

    def __init__(
        self, title: str, size: tuple[int, int], *, use_gpu: bool = True, vsync: bool = False
    ) -> None:
        pygame.display.init()
        self._window = pygame.Window(title, size)
        # -1: placa de vídeo se houver, senão CPU. 0: sempre CPU, para medir a reserva.
        self._renderer = video.Renderer(self._window, accelerated=-1 if use_gpu else 0, vsync=vsync)

    def load(self, surface: pygame.Surface) -> Image:
        """Copia a imagem para a placa de vídeo. Caro: faça ao abrir, não a cada quadro."""
        return Image(video.Texture.from_surface(self._renderer, surface))

    def update(self, image: Image, surface: pygame.Surface) -> None:
        """Troca o conteúdo de uma imagem do mesmo tamanho, como a máscara da névoa."""
        image._texture.update(surface)

    def clear(self, color: Color) -> None:
        self._renderer.draw_color = color
        self._renderer.clear()

    def draw(
        self,
        image: Image,
        dst: Area | None = None,
        src: Area | None = None,
        *,
        alpha: int = 255,
        tint: Color = WHITE,
        multiply: bool = False,
    ) -> None:
        """Desenha o recorte `src` da imagem esticado em `dst` (a tela inteira, se None).

        `tint` multiplica as cores: (128, 128, 128) escurece pela metade.
        `multiply` multiplica a tela pela imagem, como a névoa: branco não muda nada,
        preto apaga.
        """
        texture = image._texture
        if src is not None:
            if dst is None:
                view = self._renderer.get_viewport()
                dst = (view.x, view.y, view.w, view.h)
            fitted = _fit_inside(src, dst, image.size)
            if fitted is None:
                return
            src, dst = fitted
        # A cor, o alpha e o modo valem para a textura toda, então são postos a cada
        # desenho. O SDL guarda os valores de cada pedido, mesmo antes do `present`.
        texture.blend_mode = pygame.BLENDMODE_MOD if multiply else pygame.BLENDMODE_BLEND
        texture.alpha = alpha
        texture.color = tint
        texture.draw(srcrect=src, dstrect=dst)

    def present(self) -> None:
        """Mostra na janela o que foi desenhado desde o último `present`."""
        self._renderer.present()

    def snapshot(self) -> pygame.Surface:
        """Cópia do que foi desenhado e ainda não apresentado. Lento; serve aos testes."""
        return self._renderer.to_surface()

    def close(self) -> None:
        self._window.destroy()


def _fit_inside(src: Area, dst: Area, size: tuple[int, int]) -> tuple[Area, Area] | None:
    """Corta o recorte na borda da imagem e encolhe o destino na mesma proporção.

    O SDL corta o recorte mas não o destino, e a imagem sairia esticada. None: nada a desenhar.
    """
    sx, sy, sw, sh = src
    dx, dy, dw, dh = dst
    left, top = max(sx, 0), max(sy, 0)
    right, bottom = min(sx + sw, size[0]), min(sy + sh, size[1])
    if right <= left or bottom <= top:
        return None
    kx, ky = dw / sw, dh / sh
    return (
        (left, top, right - left, bottom - top),
        (dx + (left - sx) * kx, dy + (top - sy) * ky, (right - left) * kx, (bottom - top) * ky),
    )
