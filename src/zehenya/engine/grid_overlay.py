"""GridOverlay: a grade do combate desenhada sobre o andar (docs/04; ADR-0003).

Quadrados cheios (onde se anda, a área do golpe, o chão em chamas) e quadrados só com
borda (a grade fina perto de quem age). Cada um vira um `Sprite` do andar, entre o
chão e os tokens, e por isso segue a paralaxe e a cor do andar como o resto.

Recebe colunas e linhas e o lado do quadrado em metros; quem sabe o que cada
quadrado significa é a cena.
"""

from collections.abc import Iterable

import pygame

from zehenya.engine.canvas import Canvas, Color, Image
from zehenya.engine.floors import Sprite

# Pixels da imagem do quadrado: só a proporção da borda importa, o tamanho vem do mapa.
SIDE = 64
LINE = 3


class GridOverlay:
    def __init__(self, canvas: Canvas, square: float) -> None:
        """`square`: o lado do quadrado, em metros (0,75)."""
        self._square = square
        fill = pygame.Surface((SIDE, SIDE), pygame.SRCALPHA)
        fill.fill((255, 255, 255, 255))
        edge = pygame.Surface((SIDE, SIDE), pygame.SRCALPHA)
        pygame.draw.rect(edge, (255, 255, 255, 255), edge.get_rect(), LINE)
        self._fill = canvas.load(fill)
        self._edge = canvas.load(edge)

    def fill(self, cells: Iterable[tuple[int, int]], color: Color, alpha: int) -> list[Sprite]:
        """Um quadrado cheio por (coluna, linha), na cor e transparência dadas."""
        return [self._sprite(cell, color, alpha, self._fill) for cell in cells]

    def edges(self, cells: Iterable[tuple[int, int]], color: Color, alpha: int) -> list[Sprite]:
        """Só a borda de cada quadrado: lado a lado, viram a grade."""
        return [self._sprite(cell, color, alpha, self._edge) for cell in cells]

    def _sprite(self, cell: tuple[int, int], color: Color, alpha: int, image: Image) -> Sprite:
        column, row = cell
        middle = ((column + 0.5) * self._square, (row + 0.5) * self._square)
        side = (self._square, self._square)
        return Sprite(image, middle, side, alpha=alpha, tint=color)
