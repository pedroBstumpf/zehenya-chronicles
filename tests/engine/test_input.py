from collections.abc import Iterator

import pygame
import pytest

from zehenya.engine.input import POINT, Action, InputMap


@pytest.fixture(autouse=True)
def pygame_started() -> Iterator[None]:
    # No jogo, o Canvas inicia o Pygame antes do InputMap ler os nomes das teclas.
    pygame.init()
    yield
    pygame.quit()


@pytest.fixture
def inputs() -> InputMap:
    return InputMap(
        {"confirm": ["return", "space"], "move_up": ["w", "up"]},
        {"confirm": "left", "cancel": "right"},
    )


def key(name: str) -> pygame.event.Event:
    return pygame.event.Event(pygame.KEYDOWN, key=pygame.key.key_code(name))


def test_every_listed_key_becomes_its_action(inputs: InputMap) -> None:
    assert inputs.translate(key("return")) == Action("confirm")
    assert inputs.translate(key("space")) == Action("confirm")
    assert inputs.translate(key("up")) == Action("move_up")


def test_unlisted_key_is_ignored(inputs: InputMap) -> None:
    assert inputs.translate(key("z")) is None


def test_mouse_buttons_carry_the_pointer_position(inputs: InputMap) -> None:
    click = pygame.event.Event(pygame.MOUSEBUTTONDOWN, button=1, pos=(30, 40))
    right = pygame.event.Event(pygame.MOUSEBUTTONDOWN, button=3, pos=(5, 6))

    assert inputs.translate(click) == Action("confirm", (30, 40))
    assert inputs.translate(right) == Action("cancel", (5, 6))


def test_mouse_motion_points_without_choosing(inputs: InputMap) -> None:
    motion = pygame.event.Event(pygame.MOUSEMOTION, pos=(7.6, 8.2))

    assert inputs.translate(motion) == Action(POINT, (7, 8))


def test_unknown_key_name_is_an_error() -> None:
    with pytest.raises(ValueError):
        InputMap({"confirm": ["enterr"]})


def test_same_key_in_two_actions_is_an_error() -> None:
    with pytest.raises(ValueError, match="'e'"):
        InputMap({"confirm": ["e"], "inspect": ["e"]})
