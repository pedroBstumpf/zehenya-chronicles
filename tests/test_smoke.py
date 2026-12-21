"""A prova do docs/05: o jogo percorre a mesma jornada com qualquer camada de arte."""

import shutil
from pathlib import Path

import pygame
import pytest
from PIL import Image

from zehenya.app import main as app
from zehenya.engine import loop
from zehenya.engine.canvas import Area, Canvas
from zehenya.scenes.exploration.scene import ExplorationScene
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


def map_journey(assets_root: Path) -> tuple[float, float]:
    """Abre o mapa de teste, sobe dois andares, aproxima, sai pela pausa e fecha o jogo.
    Devolve a câmera.
    """
    content = app.load_content()
    canvas = app.open_canvas(content)
    try:
        game = app.build_game(canvas, content, assets_root, start_map="sandbox")
        exploration = game.scenes.top
        assert isinstance(exploration, ExplorationScene)
        for key in ("page up", "page up", "="):
            pygame.event.post(pygame.event.Event(pygame.KEYDOWN, key=pygame.key.key_code(key)))
        # Esc abre a pausa; "Sair para o título" é a quarta opção; no título, "Sair" a quinta.
        for key in ("escape", "down", "down", "down", "return", *["down"] * 4, "return"):
            pygame.event.post(pygame.event.Event(pygame.KEYDOWN, key=pygame.key.key_code(key)))
        loop.run(canvas, game.scenes, game.inputs, game.background)
        assert exploration.focus == 2
        assert not game.scenes.running, "Sair não fechou o jogo"
        return exploration.camera.center
    finally:
        canvas.close()


@pytest.mark.smoke
def test_map_journey_is_the_same_with_any_art(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    with_placeholders = map_journey(ASSETS)
    with_bigger_art = map_journey(bigger_art(tmp_path))

    assert "asset_missing" not in caplog.text
    assert with_placeholders == with_bigger_art


def frames(game: app.Game, count: int, canvas: Canvas) -> None:
    for _ in range(count):
        game.scenes.update(1 / 60)
        canvas.clear(game.background)
        game.scenes.draw(canvas)
        canvas.present()


def keys(game: app.Game, *names: str, kind: int = pygame.KEYDOWN) -> None:
    for name in names:
        event = pygame.event.Event(kind, key=pygame.key.key_code(name))
        for action in game.inputs.translate(event):
            game.scenes.handle(action)


@pytest.mark.smoke
def test_save_journey_new_game_walk_save_and_load(tmp_path: Path) -> None:
    """Jornada 1 do docs/03: título, novo jogo com a ficha sorteada, andar, salvar e
    carregar."""
    content = app.load_content()
    canvas = app.open_canvas(content)
    try:
        game = app.build_game(canvas, content, saves_folder=tmp_path)
        keys(game, "return")  # Novo jogo: a criação de personagem
        ctrl_r = pygame.event.Event(
            pygame.KEYDOWN, key=pygame.key.key_code("r"), mod=pygame.KMOD_CTRL
        )
        for action in game.inputs.translate(ctrl_r):  # Sortear
            game.scenes.handle(action)
        keys(game, "page up")  # o Resumo
        frames(game, 1, canvas)
        keys(game, "return")  # Começar
        exploration = game.scenes.top
        assert isinstance(exploration, ExplorationScene)
        start = exploration.party.leader.at
        keys(game, "d")
        frames(game, 30, canvas)
        keys(game, "d", kind=pygame.KEYUP)
        walked = exploration.party.leader.at
        assert walked[0] > start[0], "o grupo não andou"

        keys(game, "escape", "down", "return", "return")  # pausa, Salvar, espaço 1
        frames(game, 1, canvas)
        keys(game, "escape", "escape")  # volta ao jogo
        keys(game, "d")
        frames(game, 30, canvas)
        keys(game, "d", kind=pygame.KEYUP)
        assert exploration.party.leader.at != walked

        keys(game, "escape", "down", "down", "return")  # pausa, Carregar
        keys(game, "down", "return", "up", "return")  # espaço 1, sim
        loaded = game.scenes.top
        assert isinstance(loaded, ExplorationScene)
        assert loaded.party.leader.at == pytest.approx(walked)
        frames(game, 1, canvas)
    finally:
        canvas.close()
