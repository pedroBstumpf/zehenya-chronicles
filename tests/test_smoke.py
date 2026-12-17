"""A prova do docs/05: o jogo percorre a mesma jornada com qualquer camada de arte."""

import shutil
from pathlib import Path

import pygame
import pytest
from PIL import Image

from zehenya.app import main as app
from zehenya.engine import loop
from zehenya.engine.canvas import Area
from zehenya.scenes.title.scene import TitleScene

ASSETS = app.ROOT / "assets"


def bigger_art(root: Path) -> Path:
    """Uma camada `game` com cada provisório 3x maior e em WebP, sem os provisórios."""
    shutil.copytree(ASSETS / "fonts", root / "fonts")
    for path in (ASSETS / "placeholder").rglob("*.png"):
        target = root / "game" / path.relative_to(ASSETS / "placeholder").with_suffix(".webp")
        target.parent.mkdir(parents=True, exist_ok=True)
        with Image.open(path) as image:
            image.resize((image.width * 3, image.height * 3)).save(target, lossless=True)
    return root


def title_journey(assets_root: Path) -> Area:
    """Abre o jogo, desce até "Sair" e escolhe. Devolve onde ficou o painel do menu."""
    content = app.load_content()
    canvas = app.open_canvas(content)
    try:
        game = app.build_game(canvas, content, assets_root)
        for key in ("down", "down", "down", "down", "return"):
            pygame.event.post(pygame.event.Event(pygame.KEYDOWN, key=pygame.key.key_code(key)))
        loop.run(canvas, game.scenes, game.inputs, game.background)
        assert not game.scenes.running, "Sair não fechou o jogo"
        title = game.scenes.top
        assert isinstance(title, TitleScene)
        return title.panel_rect
    finally:
        canvas.close()


@pytest.mark.smoke
def test_title_journey_is_the_same_with_any_art(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    with_placeholders = title_journey(ASSETS)
    with_bigger_art = title_journey(bigger_art(tmp_path))

    assert "asset_missing" not in caplog.text
    assert with_placeholders == with_bigger_art
