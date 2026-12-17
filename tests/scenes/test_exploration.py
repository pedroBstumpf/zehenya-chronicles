from collections.abc import Iterator

import pygame
import pytest

from zehenya.app import main as app
from zehenya.engine.input import Action
from zehenya.scenes.exploration.scene import ExplorationScene
from zehenya.scenes.title.scene import TitleScene


@pytest.fixture
def game() -> Iterator[app.Game]:
    content = app.load_content()
    canvas = app.open_canvas(content)
    try:
        yield app.build_game(canvas, content, start_map="sandbox")
    finally:
        canvas.close()


def scene(game: app.Game) -> ExplorationScene:
    top = game.scenes.top
    assert isinstance(top, ExplorationScene)
    return top


def press(game: app.Game, name: str, kind: int = pygame.KEYDOWN) -> None:
    action = game.inputs.translate(pygame.event.Event(kind, key=pygame.key.key_code(name)))
    if action is not None:
        game.scenes.handle(action)


def test_map_opens_at_its_entry_over_the_title(game: app.Game) -> None:
    exploration = scene(game)

    assert exploration.focus == 0
    assert exploration.camera.center == (20, 28.75)  # a entrada (6, 30), sem sair do mapa


def test_floor_in_focus_changes_within_the_map(game: app.Game) -> None:
    exploration = scene(game)

    for _ in range(5):
        exploration.handle(Action("look_up"))
    assert exploration.focus == 2
    exploration.handle(Action("look_down"))
    assert exploration.focus == 1


def test_zoom_has_the_limits_of_the_rules(game: app.Game) -> None:
    exploration = scene(game)

    for _ in range(20):
        exploration.handle(Action("zoom_in"))
    assert exploration.camera.zoom == 1.5
    for _ in range(40):
        exploration.handle(Action("zoom_out"))
    assert exploration.camera.zoom == 0.7


def test_held_keys_move_the_camera_by_time(game: app.Game) -> None:
    exploration = scene(game)
    start_x = exploration.camera.center[0]

    press(game, "d")
    game.scenes.update(0.5)
    press(game, "d", pygame.KEYUP)
    game.scenes.update(0.5)

    assert exploration.camera.center[0] == pytest.approx(start_x + 15 * 0.5)


def test_every_floor_draws_and_cancel_goes_back_to_the_title(game: app.Game) -> None:
    exploration = scene(game)
    canvas = game.context.theme.canvas
    for _ in range(3):
        canvas.clear((0, 0, 0))
        game.scenes.draw(canvas)
        exploration.handle(Action("look_up"))

    press(game, "escape")

    assert isinstance(game.scenes.top, TitleScene)
