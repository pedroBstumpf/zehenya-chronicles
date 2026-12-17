from collections.abc import Iterator
from pathlib import Path

import pygame
import pytest
from PIL import Image as Picture

from zehenya.engine.animation import AnimatedImage
from zehenya.engine.assets import AssetStore
from zehenya.engine.canvas import Canvas, Image


@pytest.fixture
def canvas() -> Iterator[Canvas]:
    canvas = Canvas("Teste", (40, 20))
    yield canvas
    canvas.close()


def frames(canvas: Canvas, seconds: list[float]) -> list[tuple[Image, float]]:
    return [(canvas.load(pygame.Surface((4, 4))), s) for s in seconds]


def test_frame_follows_the_time_and_loops(canvas: Canvas) -> None:
    parts = frames(canvas, [0.1, 0.2, 0.1])
    animation = AnimatedImage(parts)

    assert animation.duration == pytest.approx(0.4)
    assert animation.at(0) is parts[0][0]
    assert animation.at(0.15) is parts[1][0]
    assert animation.at(0.35) is parts[2][0]
    assert animation.at(0.45) is parts[0][0]


def test_a_still_image_is_one_frame_forever(canvas: Canvas) -> None:
    parts = frames(canvas, [0])
    animation = AnimatedImage(parts)

    assert animation.at(123.4) is parts[0][0]


def save_animated(path: Path, count: int) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    images = [Picture.new("RGBA", (8, 6), (40 * i, 0, 0, 255)) for i in range(count)]
    images[0].save(path, save_all=True, append_images=images[1:], duration=100, loop=0)


def test_store_reads_animated_webp_and_still_png_alike(tmp_path: Path, canvas: Canvas) -> None:
    save_animated(tmp_path / "game" / "props" / "fire.webp", 4)
    (tmp_path / "game" / "props").mkdir(parents=True, exist_ok=True)
    Picture.new("RGBA", (5, 5)).save(tmp_path / "game" / "props" / "rock.png")
    assets = AssetStore(tmp_path, ["game"], canvas)

    fire, rock = assets.animation("props/fire"), assets.animation("props/rock")

    assert fire.duration == pytest.approx(0.4)
    assert fire.size == (8, 6)
    assert rock.duration == 0
    assert rock.size == (5, 5)
    assert assets.animation("props/fire") is fire


def test_missing_animation_is_the_magenta_checker(tmp_path: Path, canvas: Canvas) -> None:
    assert AssetStore(tmp_path, ["game"], canvas).animation("props/none").size == (64, 64)
