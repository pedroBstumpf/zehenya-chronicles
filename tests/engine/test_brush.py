from collections.abc import Iterator

import pygame
import pytest

from zehenya.engine.brush import dab, empty_mask, mask_for, paint_on_map, stroke


@pytest.fixture(autouse=True)
def pygame_started() -> Iterator[None]:
    pygame.init()
    yield
    pygame.quit()


def weights(mask: pygame.Surface, x: int, y: int) -> tuple[int, int, int, int]:
    color = mask.get_at((x, y))
    return color.r, color.g, color.b, color.a


def test_painting_raises_its_channel_and_lowers_the_others() -> None:
    mask = empty_mask((20, 20))
    mask.fill((200, 0, 0, 100))

    changed = dab(mask, (10, 10), 4, channel=3, strength=1, shape="hard")

    assert weights(mask, 10, 10) == (0, 0, 0, 255)
    assert weights(mask, 1, 1) == (200, 0, 0, 100)
    assert changed.collidepoint(10, 10) and not changed.collidepoint(1, 1)


def test_soft_brush_fades_to_the_edge_and_strength_limits_it() -> None:
    mask = empty_mask((20, 20))

    dab(mask, (10, 10), 6, channel=1, strength=0.5, shape="soft")

    center, edge = weights(mask, 10, 10)[1], weights(mask, 14, 10)[1]
    assert 120 <= center <= 128
    assert 0 < edge < center


def test_eraser_lowers_every_channel() -> None:
    mask = empty_mask((20, 20))
    mask.fill((255, 255, 0, 255))

    dab(mask, (10.5, 10.5), 5, channel=0, strength=1, shape="eraser")

    assert weights(mask, 10, 10) == (0, 0, 0, 0)


def test_rough_brush_leaves_gaps_always_in_the_same_places() -> None:
    first, second = empty_mask((30, 30)), empty_mask((30, 30))

    for mask in (first, second):
        dab(mask, (15, 15), 10, channel=0, strength=1, shape="rough")

    painted = [weights(first, x, 15)[0] for x in range(8, 22)]
    assert 0 in painted and max(painted) > 200
    assert pygame.image.tobytes(first, "RGBA") == pygame.image.tobytes(second, "RGBA")


def test_stroke_paints_a_continuous_line() -> None:
    mask = empty_mask((40, 10))

    changed = stroke(mask, (5, 5), (35, 5), 2, channel=2, strength=1, shape="hard")

    assert all(weights(mask, x, 5)[2] == 255 for x in range(5, 36))
    assert changed.left <= 3 and changed.right >= 37


def test_painting_on_the_map_works_in_meters() -> None:
    mask = mask_for((10, 5))  # 120 x 60 pontos

    area = paint_on_map(mask, (10, 5), (2, 2), (2, 2), 0.5, channel=0, strength=1, shape="hard")

    assert mask.get_size() == (120, 60)
    assert weights(mask, 24, 24)[0] == 255
    assert area is not None
    x, y, w, h = area
    assert x < 1.5 < 2.5 < x + w and y < 1.5 < 2.5 < y + h
