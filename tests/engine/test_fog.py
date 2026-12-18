from collections.abc import Iterator

import numpy as np
import pygame
import pytest

from zehenya.engine.camera import Camera
from zehenya.engine.canvas import Canvas
from zehenya.engine.floors import FloorLook, FloorRenderer, Sprite
from zehenya.engine.fog import FogRenderer

GRAY = (200, 200, 200)
COLORS = [(20, 10, 0), (128, 128, 128), (255, 255, 255)]  # desconhecido, explorado, visível


@pytest.fixture
def canvas() -> Iterator[Canvas]:
    canvas = Canvas("Teste", (96, 48))
    yield canvas
    canvas.close()


def floor(canvas: Canvas) -> list:
    surface = pygame.Surface((96, 48))
    surface.fill(GRAY)
    return [canvas.load(surface)]


def test_multiply_sprite_darkens_without_the_floor_tint(canvas: Canvas) -> None:
    half = pygame.Surface((4, 4))
    half.fill((128, 128, 128))
    sprite = Sprite(canvas.load(half), center=(1, 0.5), size=(2, 1), multiply=True)
    look = FloorLook(tint=(255, 0, 0))

    canvas.clear((0, 0, 0))
    FloorRenderer({0: look}).draw(
        canvas, Camera((96, 48), (2, 1)), floor(canvas), 0, (2, 1), sprites=[[sprite]]
    )

    # O andar sai vermelho (200, 0, 0) e a névoa o multiplica por 128/255, sem ficar vermelha.
    assert canvas.snapshot().get_at((48, 24))[:3] == pytest.approx((100, 0, 0), abs=2)


def test_fog_covers_the_map_with_the_color_of_each_level(canvas: Canvas) -> None:
    fog = FogRenderer(canvas, COLORS, cell=0.25)
    levels = np.full((4, 8), 2, dtype=np.uint8)  # 2 por 1 m em células de 25 cm
    levels[:, :2] = 0  # meio metro da esquerda: desconhecido
    levels[:, 6:] = 1  # meio metro da direita: explorado

    fog.set([levels])
    sprite = fog.sprite(0)

    assert sprite is not None
    assert sprite.multiply and sprite.center == (1, 0.5) and sprite.size == (2, 1)
    canvas.clear((0, 0, 0))
    FloorRenderer({0: FloorLook()}).draw(
        canvas, Camera((96, 48), (2, 1)), floor(canvas), 0, (2, 1), sprites=[[sprite]]
    )
    shot = canvas.snapshot()
    assert shot.get_at((48, 24))[:3] == GRAY
    assert shot.get_at((4, 24))[:3] == pytest.approx((16, 8, 0), abs=2)
    assert shot.get_at((92, 24))[:3] == pytest.approx((100, 100, 100), abs=2)


def test_fog_updates_in_place_and_can_be_turned_off(canvas: Canvas) -> None:
    fog = FogRenderer(canvas, COLORS, cell=0.25)
    levels = np.zeros((4, 8), dtype=np.uint8)
    fog.set([levels])
    first = fog.sprite(0)

    fog.set([levels + 2])
    assert first is not None and fog.sprite(0) is not None
    assert fog.sprite(0).image is first.image  # type: ignore[union-attr]

    fog.set(None)
    assert fog.sprite(0) is None
