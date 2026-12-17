"""TokenSprite: o token de um personagem, montado uma vez a partir do retrato (docs/05, "Tokens").

Retrato num círculo, borda e sombra. A borda é lisa no aliado e dentada no inimigo,
para não depender só da cor. O anel de ouro do selecionado é uma segunda imagem.

Monta pela CPU, desenhando com o dobro do tamanho e reduzindo depois: é o jeito simples
de ter bordas suaves com o `pygame.draw`. A barra do Limite e os ícones de estado chegam
com o combate (F2-02).
"""

import math

import numpy as np
import pygame

from zehenya.engine.canvas import Canvas, Color, Image

# Lado da imagem em relação ao diâmetro do token: sobra espaço para a sombra e o anel.
EXTENT = 1.3
BORDER = 0.08
RING_GAP = 0.04
RING_WIDTH = 0.06
SHADOW_OFFSET = (0.05, 0.08)
SHADOW_ALPHA = 110
TEETH = 18
TOOTH_DEPTH = 0.06
SUPERSAMPLE = 2


class TokenSprite:
    def __init__(
        self,
        canvas: Canvas,
        portrait: pygame.Surface,
        border: Color,
        ring: Color,
        *,
        jagged: bool = False,
        diameter: int = 128,
    ) -> None:
        """`diameter`: em pixels da imagem; na tela, o tamanho vem do mapa (1,4 m)."""
        self._plain = canvas.load(_compose(portrait, border, None, jagged, diameter))
        self._selected = canvas.load(_compose(portrait, border, ring, jagged, diameter))

    def image(self, selected: bool = False) -> Image:
        return self._selected if selected else self._plain


def _compose(
    portrait: pygame.Surface, border: Color, ring: Color | None, jagged: bool, diameter: int
) -> pygame.Surface:
    d = diameter * SUPERSAMPLE
    side = round(d * EXTENT)
    center = (side / 2, side / 2)
    radius = d / 2
    big = pygame.Surface((side, side), pygame.SRCALPHA)
    shadow = (center[0] + SHADOW_OFFSET[0] * d, center[1] + SHADOW_OFFSET[1] * d)
    pygame.draw.circle(big, (0, 0, 0, SHADOW_ALPHA), shadow, radius)
    if jagged:
        pygame.draw.polygon(big, border, _teeth(center, radius, radius * (1 - TOOTH_DEPTH)))
    else:
        pygame.draw.circle(big, border, center, radius)
    inner = round(radius * (1 - BORDER))
    face = pygame.transform.smoothscale(portrait, (2 * inner, 2 * inner))
    big.blit(_round(face), (center[0] - inner, center[1] - inner))
    if ring is not None:
        outer = radius * (1 + RING_GAP + RING_WIDTH)
        pygame.draw.circle(big, ring, center, outer, width=round(RING_WIDTH * d))
    final = round(diameter * EXTENT)
    return pygame.transform.smoothscale(big, (final, final))


def _round(face: pygame.Surface) -> pygame.Surface:
    """Recorta o retrato num círculo: fora dele, transparente."""
    out = pygame.Surface(face.get_size(), pygame.SRCALPHA)
    out.blit(face, (0, 0))
    size = out.get_width()
    y, x = np.mgrid[0:size, 0:size]
    outside = np.hypot(x + 0.5 - size / 2, y + 0.5 - size / 2) > size / 2
    alpha = pygame.surfarray.pixels_alpha(out)  # trava a imagem até o `del`
    alpha[outside.T] = 0
    del alpha
    return out


def _teeth(center: tuple[float, float], outer: float, inner: float) -> list[tuple[float, float]]:
    points = []
    for i in range(TEETH * 2):
        angle = math.pi * i / TEETH
        r = outer if i % 2 == 0 else inner
        points.append((center[0] + r * math.cos(angle), center[1] + r * math.sin(angle)))
    return points
