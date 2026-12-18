"""Névoa de guerra: uma imagem pequena por andar, que multiplica a tela (docs/14 §5).

Cada ponto da imagem é uma célula da malha, com a cor do seu nível: visível (branco,
não muda nada), explorado (escurece) ou desconhecido (quase preto). A imagem é
suavizada para a borda da visão não sair em degraus e entra como um `Sprite` com
`multiply`, por cima do andar e do que está sobre ele.

O motor não sabe o que é visão: recebe os níveis prontos.
"""

from collections.abc import Sequence

import numpy as np
import pygame

from zehenya.engine.camera import Point
from zehenya.engine.canvas import Canvas, Color, Image
from zehenya.engine.floors import Sprite

# Cada célula vira 4 por 4 pontos suavizados: a borda da visão fica macia.
SMOOTH = 4


class FogRenderer:
    def __init__(self, canvas: Canvas, colors: Sequence[Color], cell: float) -> None:
        """`colors[n]`: a cor do nível `n`. `cell`: o lado da célula, em metros."""
        self._canvas = canvas
        self._colors = np.array(colors, dtype=np.uint8)
        self._cell = cell
        self._images: list[Image] = []
        self._areas: list[tuple[Point, Point]] = []
        self._levels: list[np.ndarray] = []
        self._on = False

    def set(self, levels: Sequence[np.ndarray] | None) -> None:
        """Os níveis de cada andar, `[linha, coluna]`. None desliga a névoa.

        As imagens são trocadas no lugar, e só as dos andares que mudaram: suavizar e
        mandar à placa de vídeo é a parte cara.
        """
        self._on = levels is not None
        for floor, grid in enumerate(levels or ()):
            if floor < len(self._levels) and np.array_equal(self._levels[floor], grid):
                continue
            rows, columns = grid.shape
            colors = self._colors[grid].transpose(1, 0, 2)  # o Pygame indexa por x primeiro
            size = (columns * SMOOTH, rows * SMOOTH)
            surface = pygame.transform.smoothscale(pygame.surfarray.make_surface(colors), size)
            if floor < len(self._images) and self._images[floor].size == size:
                self._canvas.update(self._images[floor], surface)
                self._levels[floor] = grid.copy()
                continue
            width, height = columns * self._cell, rows * self._cell
            image, area = self._canvas.load(surface), ((width / 2, height / 2), (width, height))
            if floor < len(self._images):
                self._images[floor], self._areas[floor] = image, area
                self._levels[floor] = grid.copy()
            else:
                self._images.append(image)
                self._areas.append(area)
                self._levels.append(grid.copy())

    def sprite(self, floor: int) -> Sprite | None:
        """A névoa do andar, para desenhar por cima de tudo o que está nele."""
        if not self._on or floor >= len(self._images):
            return None
        center, size = self._areas[floor]
        return Sprite(self._images[floor], center, size, multiply=True)
