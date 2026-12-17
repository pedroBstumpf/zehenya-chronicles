"""Pincel do editor: pinta pesos numa máscara de pincelada (docs/14 §11, "Pincéis").

A máscara tem um canal por textura (R, G, B, A). Pintar uma textura sobe o canal dela e
desce os outros, para a nova cobrir as de antes; a borracha desce todos. Num andar sem
fundo, onde todos os canais chegam a zero, fica a abertura.
"""

import math
from typing import Literal

import numpy as np
import pygame

from zehenya.engine.camera import PIXELS_PER_METER, Point

Shape = Literal["soft", "hard", "rough", "eraser"]
SHAPES: tuple[Shape, ...] = ("soft", "hard", "rough", "eraser")
CHANNELS = 4
# A máscara tem um ponto a cada 4 px do andar (docs/14 §11).
MASK_STEP = 4


def dab(
    mask: pygame.Surface,
    center: tuple[float, float],
    radius: float,
    *,
    channel: int,
    strength: float,
    shape: Shape,
) -> pygame.Rect:
    """Uma pincelada redonda em `center`, com `radius`, tudo em pixels da máscara.

    `strength` de 0 a 1. Devolve o retângulo da máscara que mudou (vazio se nenhum).
    """
    area = pygame.Rect(
        math.floor(center[0] - radius),
        math.floor(center[1] - radius),
        math.ceil(2 * radius) + 2,
        math.ceil(2 * radius) + 2,
    ).clip(mask.get_rect())
    if not area.w or not area.h:
        return area
    xs = np.arange(area.left, area.right, dtype=np.float32)[:, None] + 0.5
    ys = np.arange(area.top, area.bottom, dtype=np.float32)[None, :] + 0.5
    distance = np.hypot(xs - center[0], ys - center[1]) / max(radius, 0.5)
    amount = np.clip(strength * _falloff(distance, shape, xs, ys), 0, 1)
    weights = _weights(mask, area)
    keep = 1 - amount
    for index, weight in enumerate(weights):
        if shape != "eraser" and index == channel:
            weight[...] = weight + (255 - weight) * amount
        else:
            weight[...] = weight * keep
    _store(mask, area, weights)
    return area


def stroke(
    mask: pygame.Surface,
    start: tuple[float, float],
    end: tuple[float, float],
    radius: float,
    *,
    channel: int,
    strength: float,
    shape: Shape,
) -> pygame.Rect:
    """Pinceladas de `start` a `end`, a cada terço do raio, para o traço sair contínuo."""
    steps = max(1, math.ceil(math.dist(start, end) / max(radius / 3, 0.5)))
    changed = pygame.Rect(0, 0, 0, 0)
    for step in range(1, steps + 1):
        t = step / steps
        point = (start[0] + (end[0] - start[0]) * t, start[1] + (end[1] - start[1]) * t)
        area = dab(mask, point, radius, channel=channel, strength=strength, shape=shape)
        if area.w:
            changed = changed.union(area) if changed.w else area
    return changed


def paint_on_map(
    mask: pygame.Surface,
    map_size: Point,
    start: Point,
    end: Point,
    radius: float,
    *,
    channel: int,
    strength: float,
    shape: Shape,
) -> tuple[float, float, float, float] | None:
    """Pinceladas de `start` a `end`, em metros do mapa. Devolve a área que mudou, em metros."""
    kx, ky = mask.get_width() / map_size[0], mask.get_height() / map_size[1]
    changed = stroke(
        mask,
        (start[0] * kx, start[1] * ky),
        (end[0] * kx, end[1] * ky),
        radius * kx,
        channel=channel,
        strength=strength,
        shape=shape,
    )
    if not changed.w:
        return None
    # Um ponto de folga: a suavização da máscara esticada passa um pouco da borda.
    return (
        (changed.x - 1) / kx,
        (changed.y - 1) / ky,
        (changed.w + 2) / kx,
        (changed.h + 2) / ky,
    )


def mask_for(map_size: Point) -> pygame.Surface:
    """Máscara vazia para um mapa deste tamanho, em metros: um ponto a cada 4 px."""
    return empty_mask(
        (
            math.ceil(map_size[0] * PIXELS_PER_METER / MASK_STEP),
            math.ceil(map_size[1] * PIXELS_PER_METER / MASK_STEP),
        )
    )


def empty_mask(size: tuple[int, int]) -> pygame.Surface:
    """Máscara sem nenhuma pincelada: todos os canais em zero."""
    mask = pygame.Surface(size, pygame.SRCALPHA)
    mask.fill((0, 0, 0, 0))
    return mask


def _falloff(distance: np.ndarray, shape: Shape, xs: np.ndarray, ys: np.ndarray) -> np.ndarray:
    if shape == "hard":
        return (distance <= 1).astype(np.float32)
    soft = np.clip(1 - distance, 0, 1)
    soft = soft * soft * (3 - 2 * soft)  # suave na borda e cheio no meio
    if shape == "rough":
        # Ruído fixo pela posição: o mesmo lugar dá sempre o mesmo desenho, sem sorteio.
        noise = np.modf(np.sin(xs * 12.9898 + ys * 78.233) * 43758.5453)[0]
        return np.asarray(soft * (np.abs(noise) > 0.45), dtype=np.float32)
    return np.asarray(soft, dtype=np.float32)


def _weights(mask: pygame.Surface, area: pygame.Rect) -> list[np.ndarray]:
    colors = pygame.surfarray.array3d(mask)[area.left : area.right, area.top : area.bottom]
    alpha = pygame.surfarray.array_alpha(mask)[area.left : area.right, area.top : area.bottom]
    return [colors[..., i].astype(np.float32) for i in range(3)] + [alpha.astype(np.float32)]


def _store(mask: pygame.Surface, area: pygame.Rect, weights: list[np.ndarray]) -> None:
    rounded = [np.clip(np.rint(weight), 0, 255).astype(np.uint8) for weight in weights]
    colors = pygame.surfarray.pixels3d(mask)  # trava a imagem até o `del`
    colors[area.left : area.right, area.top : area.bottom] = np.stack(rounded[:3], axis=-1)
    del colors
    alpha = pygame.surfarray.pixels_alpha(mask)
    alpha[area.left : area.right, area.top : area.bottom] = rounded[3]
    del alpha
