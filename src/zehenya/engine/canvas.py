"""Única porta de desenho do jogo (ADR-0011).

Desenha pelo `Renderer` do SDL: usa a placa de vídeo quando há uma e, sem ela,
o próprio SDL desenha pela CPU. O resto do jogo não sabe qual dos dois está em uso.
"""

import itertools
import math
import weakref
from collections.abc import Sequence

import pygame
from pygame._sdl2 import video

Color = tuple[int, int, int]
Area = tuple[float, float, float, float]

WHITE: Color = (255, 255, 255)


class Image:
    """Imagem já entregue à placa de vídeo. Nasce em `Canvas.load`."""

    __slots__ = ("__weakref__", "_texture")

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
        self,
        title: str,
        size: tuple[int, int],
        *,
        logical_size: tuple[int, int] | None = None,
        resizable: bool = False,
        use_gpu: bool = True,
        vsync: bool = False,
    ) -> None:
        pygame.init()
        self._window = pygame.Window(title, size, resizable=resizable)
        # -1: placa de vídeo se houver, senão CPU. 0: sempre CPU, para medir a reserva.
        self._renderer = video.Renderer(self._window, accelerated=-1 if use_gpu else 0, vsync=vsync)
        if logical_size is not None:
            # Viewport: o jogo desenha sempre nesse tamanho, e o SDL o ajusta à janela,
            # com bordas se a proporção for outra. A posição do mouse chega já convertida.
            self._renderer.logical_size = logical_size
        # Só para o `close`: sem guardar as imagens vivas, ele não as alcançaria.
        self._images: weakref.WeakSet[Image] = weakref.WeakSet()

    @property
    def size(self) -> tuple[int, int]:
        """Tamanho da área de desenho, em unidades da tela lógica."""
        # Sem tela lógica, o SDL responde (0, 0), e vale o tamanho da janela.
        # A área do SDL (get_viewport) não serve: arredonda a escala e perde 1 px.
        width, height = self._renderer.logical_size
        return (width, height) if width else self._window.size

    def load(self, surface: pygame.Surface, *, smooth: bool = False) -> Image:
        """Copia a imagem para a placa de vídeo. Caro: faça ao abrir, não a cada quadro.

        `smooth`: esticada, mistura os pontos vizinhos (filtro linear), como a névoa,
        que tem um ponto por célula. Sem ele, cada ponto vira um bloco: é o que a arte quer.
        """
        if smooth:
            texture = video.Texture(self._renderer, surface.get_size(), scale_quality=1)
            texture.update(surface)
        else:
            texture = video.Texture.from_surface(self._renderer, surface)
        image = Image(texture)
        self._images.add(image)
        return image

    def text(self, font: pygame.font.Font, text: str, color: Color, wrap_width: int = 0) -> Image:
        """Escreve o texto numa imagem nova. `wrap_width` > 0 quebra as linhas nessa largura."""
        return self.load(font.render(text, True, color, wraplength=wrap_width))

    def update(
        self, image: Image, surface: pygame.Surface, at: tuple[int, int] | None = None
    ) -> None:
        """Troca o conteúdo de uma imagem do mesmo tamanho, como a máscara da névoa.

        Com `at`, troca só o pedaço do tamanho de `surface` que começa nesse ponto,
        como o retângulo de uma pincelada no editor.
        """
        area = None if at is None else (*at, *surface.get_size())
        image._texture.update(surface, area)

    def replace(self, image: Image, surface: pygame.Surface) -> None:
        """Troca a imagem por outra, de qualquer tamanho, sem mudar o objeto `Image`.

        Quem guardava a imagem passa a desenhar a nova: serve ao `--watch-assets`.
        """
        image._texture = video.Texture.from_surface(self._renderer, surface)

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
        angle: float = 0,
        flip: bool = False,
    ) -> None:
        """Desenha o recorte `src` da imagem esticado em `dst` (a tela inteira, se None).

        `tint` multiplica as cores: (128, 128, 128) escurece pela metade.
        `multiply` multiplica a tela pela imagem, como a névoa: branco não muda nada,
        preto apaga.
        `angle` gira em torno do centro de `dst`, em graus, no sentido do relógio;
        `flip` espelha na horizontal. Os dois valem para a imagem inteira, sem `src`.
        """
        texture = image._texture
        if src is not None:
            if dst is None:
                dst = (0, 0, *self.size)
            fitted = _fit_inside(src, dst, image.size)
            if fitted is None:
                return
            src, dst = fitted
        # A cor, o alpha e o modo valem para a textura toda, então são postos a cada
        # desenho. O SDL guarda os valores de cada pedido, mesmo antes do `present`.
        texture.blend_mode = pygame.BLENDMODE_MOD if multiply else pygame.BLENDMODE_BLEND
        texture.alpha = alpha
        texture.color = tint
        texture.draw(srcrect=src, dstrect=dst, angle=angle, flip_x=flip)

    def lines(
        self,
        points: Sequence[tuple[float, float]],
        color: Color,
        *,
        width: float = 2,
        closed: bool = False,
    ) -> None:
        """Linha por `points`, na tela, com `width` px de espessura. `closed` volta ao início."""
        self._renderer.draw_color = color
        ends = [*points, points[0]] if closed and len(points) > 2 else list(points)
        half = width / 2
        for (x1, y1), (x2, y2) in itertools.pairwise(ends):
            length = math.hypot(x2 - x1, y2 - y1)
            if length == 0:
                continue
            # O SDL só faz linhas de 1 px: a espessa é um quadrilátero ao longo dela.
            nx, ny = -(y2 - y1) / length * half, (x2 - x1) / length * half
            self._renderer.fill_quad(
                (x1 + nx, y1 + ny), (x2 + nx, y2 + ny), (x2 - nx, y2 - ny), (x1 - nx, y1 - ny)
            )

    def fill_rect(self, area: Area, color: Color, alpha: int = 255) -> None:
        """Retângulo cheio, como as alças do editor. `alpha` < 255 deixa ver o que está embaixo."""
        self._renderer.draw_blend_mode = pygame.BLENDMODE_BLEND
        self._renderer.draw_color = (*color, alpha)
        self._renderer.fill_rect(area)

    def present(self) -> None:
        """Mostra na janela o que foi desenhado desde o último `present`."""
        self._renderer.present()

    def snapshot(self) -> pygame.Surface:
        """Cópia do que foi desenhado e ainda não apresentado. Lento; serve aos testes."""
        return self._renderer.to_surface()

    def close(self) -> None:
        """Fecha a janela e encerra o Pygame, que o `Canvas` iniciou.

        A ordem importa: imagens, depois o `Renderer`, depois a janela. Fechar a janela
        apaga as texturas no SDL, mas o objeto do Python guarda o endereço e o libera
        quando morre, mais tarde; até lá, o endereço pode já ser de uma textura nova.
        Uma imagem guardada depois do `close` não desenha mais.
        """
        for image in list(self._images):
            del image._texture
        del self._renderer
        self._window.destroy()
        pygame.quit()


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
