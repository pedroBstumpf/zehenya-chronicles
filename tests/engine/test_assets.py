import os
from collections.abc import Iterator
from pathlib import Path

import pytest
from PIL import Image

from zehenya.engine.assets import AssetStore
from zehenya.engine.canvas import Canvas


@pytest.fixture
def canvas() -> Iterator[Canvas]:
    canvas = Canvas("Teste", (40, 20))
    yield canvas
    canvas.close()


def save(path: Path, size: tuple[int, int]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    Image.new("RGB", size).save(path)  # Pillow grava WebP; o Pygame não


def test_first_layer_that_has_the_id_wins(tmp_path: Path, canvas: Canvas) -> None:
    save(tmp_path / "game" / "ui" / "panel.webp", (30, 30))
    save(tmp_path / "placeholder" / "ui" / "panel.png", (10, 10))
    save(tmp_path / "placeholder" / "ui" / "frame.png", (12, 12))
    assets = AssetStore(tmp_path, ["game", "placeholder"], canvas)

    assert assets.image("ui/panel").size == (30, 30)
    assert assets.image("ui/frame").size == (12, 12)


def test_missing_id_becomes_the_magenta_checker_and_a_warning(
    tmp_path: Path, canvas: Canvas, caplog: pytest.LogCaptureFixture
) -> None:
    assets = AssetStore(tmp_path, ["game", "placeholder"], canvas)

    image = assets.image("portraits/nobody")

    assert image.size == (64, 64)
    assert "asset_missing: portraits/nobody" in caplog.text


def test_same_id_is_loaded_once(tmp_path: Path, canvas: Canvas) -> None:
    save(tmp_path / "game" / "ui" / "panel.png", (8, 8))
    assets = AssetStore(tmp_path, ["game"], canvas)

    assert assets.image("ui/panel") is assets.image("ui/panel")


def test_forget_frees_the_images_until_asked_again(tmp_path: Path, canvas: Canvas) -> None:
    save(tmp_path / "game" / "ui" / "panel.png", (8, 8))
    assets = AssetStore(tmp_path, ["game"], canvas)
    first = assets.image("ui/panel")

    assets.forget()

    assert assets.image("ui/panel") is not first


@pytest.mark.parametrize("bad", ["../secret", "ui/panel.png", "UI/Panel", "/ui/panel"])
def test_ids_never_carry_paths_or_extensions(tmp_path: Path, canvas: Canvas, bad: str) -> None:
    with pytest.raises(ValueError, match="id de asset"):
        AssetStore(tmp_path, ["game"], canvas).image(bad)


def test_missing_font_falls_back_to_the_default(
    tmp_path: Path, canvas: Canvas, caplog: pytest.LogCaptureFixture
) -> None:
    font = AssetStore(tmp_path, ["game"], canvas).font("nonexistent", 20)

    assert font.get_height() > 0
    assert "asset_missing: fonts/nonexistent" in caplog.text


def test_reload_changed_swaps_the_image_in_place(tmp_path: Path, canvas: Canvas) -> None:
    save(tmp_path / "placeholder" / "ui" / "panel.png", (8, 8))
    save(tmp_path / "placeholder" / "ui" / "frame.png", (4, 4))
    assets = AssetStore(tmp_path, ["game", "placeholder"], canvas)
    panel, frame = assets.image("ui/panel"), assets.animation("ui/frame")

    assert not assets.reload_changed()
    save(tmp_path / "game" / "ui" / "panel.webp", (16, 16))  # a arte nova aparece
    later = tmp_path / "placeholder" / "ui" / "frame.png"
    save(later, (6, 6))
    os.utime(later, (later.stat().st_atime, later.stat().st_mtime + 10))

    assert assets.reload_changed()
    assert assets.image("ui/panel") is panel
    assert panel.size == (16, 16)
    assert frame.size == (6, 6)
    assert assets.generation == 1
    assert not assets.reload_changed()


def test_surfaces_used_in_a_bake_are_watched_too(tmp_path: Path, canvas: Canvas) -> None:
    path = tmp_path / "game" / "textures" / "grass.png"
    save(path, (8, 8))
    assets = AssetStore(tmp_path, ["game"], canvas)
    assets.surface("textures/grass")

    path.unlink()

    assert assets.reload_changed()
    assert assets.generation == 1
