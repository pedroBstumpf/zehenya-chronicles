from collections.abc import Iterator

import pygame
import pytest

from zehenya.engine.canvas import Canvas
from zehenya.engine.token import EXTENT, TokenSprite

BORDER = (240, 230, 210)
RING = (232, 201, 122)


@pytest.fixture
def canvas() -> Iterator[Canvas]:
    canvas = Canvas("Teste", (200, 200))
    yield canvas
    canvas.close()


def drawn(canvas: Canvas, sprite: TokenSprite, selected: bool) -> pygame.Surface:
    canvas.clear((0, 0, 0))
    canvas.draw(sprite.image(selected), (0, 0, 200, 200))
    return canvas.snapshot()


def portrait() -> pygame.Surface:
    face = pygame.Surface((64, 64), pygame.SRCALPHA)
    face.fill((0, 0, 255, 255))
    return face


def test_token_is_the_portrait_in_a_circle_with_border(canvas: Canvas) -> None:
    shot = drawn(canvas, TokenSprite(canvas, portrait(), BORDER, RING), selected=False)
    middle = 100
    radius = 100 / EXTENT

    assert shot.get_at((middle, middle))[:3] == pytest.approx((0, 0, 255), abs=6)
    edge = shot.get_at((round(middle - radius + 3), middle))[:3]
    assert edge == pytest.approx(BORDER, abs=30)
    assert shot.get_at((2, 2))[:3] == (0, 0, 0)  # o canto fica de fora do círculo


def test_selected_token_has_the_gold_ring_outside_the_border(canvas: Canvas) -> None:
    sprite = TokenSprite(canvas, portrait(), BORDER, RING)
    radius = 100 / EXTENT
    x = round(100 - radius * 1.07)

    assert drawn(canvas, sprite, selected=True).get_at((x, 100))[:3] == pytest.approx(RING, abs=40)
    assert drawn(canvas, sprite, selected=False).get_at((x, 100))[:3] != pytest.approx(RING, abs=40)


def test_jagged_border_differs_from_the_smooth_one(canvas: Canvas) -> None:
    smooth = drawn(canvas, TokenSprite(canvas, portrait(), BORDER, RING), selected=False)
    jagged = drawn(canvas, TokenSprite(canvas, portrait(), BORDER, RING, jagged=True), False)

    differences = sum(
        smooth.get_at((x, y)) != jagged.get_at((x, y)) for x in range(200) for y in (100,)
    )
    assert differences > 0
