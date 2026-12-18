"""Névoa de guerra: uma imagem pequena por andar, que multiplica a tela (docs/14 §5).

Cada ponto da imagem é uma célula da malha, com a cor do seu nível: visível (branco,
não muda nada), explorado (escurece) ou desconhecido (quase preto). Duas coisas tiram
os degraus da borda: um desfoque, que transforma a escada das células num degradê,
e o filtro linear da placa de vídeo, que mistura os pontos ao esticar a imagem. Ela
entra como um `Sprite` com `multiply`, por cima do andar e do que está sobre ele.

O motor não sabe o que é visão: recebe os níveis prontos.
"""

import math
from collections.abc import Sequence

import numpy as np
import pygame

from zehenya.engine.camera import Point
from zehenya.engine.canvas import Canvas, Color, Image
from zehenya.engine.floors import Sprite

# Duas passadas de média em caixa já parecem um desfoque gaussiano, e custam pouco.
BLUR_PASSES = 2


class FogRenderer:
    def __init__(self, canvas: Canvas, colors: Sequence[Color], cell: float, soften: float) -> None:
        """`colors[n]`: a cor do nível `n`. `cell`: o lado da célula, em metros.

        `soften`: até onde a borda se espalha, em metros; 0 deixa a borda das células.
        """
        self._canvas = canvas
        self._colors = np.array(colors, dtype=np.float32)
        self._cell = cell
        self._radius = math.ceil(soften / cell / BLUR_PASSES) if soften > 0 else 0
        self._images: list[Image] = []
        self._areas: list[tuple[Point, Point]] = []
        self._levels: list[np.ndarray] = []
        self._on = False

    def set(self, levels: Sequence[np.ndarray] | None) -> None:
        """Os níveis de cada andar, `[linha, coluna]`. None desliga a névoa.

        As imagens são trocadas no lugar, e só as dos andares que mudaram: mandar à
        placa de vídeo é a parte cara.
        """
        self._on = levels is not None
        for floor, grid in enumerate(levels or ()):
            if floor < len(self._levels) and np.array_equal(self._levels[floor], grid):
                continue
            colors = self._colors[grid]
            for _ in range(BLUR_PASSES if self._radius else 0):
                colors = _box(_box(colors, self._radius, axis=0), self._radius, axis=1)
            # O Pygame indexa por x primeiro.
            pixels = np.clip(colors + 0.5, 0, 255).astype(np.uint8).transpose(1, 0, 2)
            surface = pygame.surfarray.make_surface(pixels)
            rows, columns = grid.shape
            if floor < len(self._images) and self._images[floor].size == (columns, rows):
                self._canvas.update(self._images[floor], surface)
                self._levels[floor] = grid.copy()
                continue
            width, height = columns * self._cell, rows * self._cell
            image = self._canvas.load(surface, smooth=True)
            area = ((width / 2, height / 2), (width, height))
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


def _box(values: np.ndarray, radius: int, axis: int) -> np.ndarray:
    """Média de cada ponto com os `radius` vizinhos de cada lado, ao longo de `axis`.

    Pela soma acumulada: o custo não cresce com o raio. Na borda do mapa, repete a borda.
    """
    count = values.shape[axis]
    pad = [(radius, radius) if index == axis else (0, 0) for index in range(values.ndim)]
    total = np.cumsum(np.pad(values, pad, mode="edge"), axis=axis)
    total = np.insert(total, 0, 0, axis=axis)
    width = 2 * radius + 1
    upper = np.take(total, np.arange(width, width + count), axis=axis)
    lower = np.take(total, np.arange(count), axis=axis)
    return np.asarray((upper - lower) / width)
