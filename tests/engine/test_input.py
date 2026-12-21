from collections.abc import Iterator

import pygame
import pytest

from zehenya.engine.input import POINT, RELEASE, TEXT, TEXT_BACK, Action, Bindings, InputMap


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
    assert inputs.translate(key("return")) == [Action("confirm")]
    assert inputs.translate(key("space")) == [Action("confirm")]
    assert inputs.translate(key("up")) == [Action("move_up")]


def test_unlisted_key_is_ignored(inputs: InputMap) -> None:
    assert inputs.translate(key("z")) == []


def test_mouse_buttons_carry_the_pointer_position(inputs: InputMap) -> None:
    click = pygame.event.Event(pygame.MOUSEBUTTONDOWN, button=1, pos=(30, 40))
    right = pygame.event.Event(pygame.MOUSEBUTTONDOWN, button=3, pos=(5, 6))

    assert inputs.translate(click) == [Action("confirm", (30, 40))]
    assert inputs.translate(right) == [Action("cancel", (5, 6))]


def test_mouse_motion_points_without_choosing(inputs: InputMap) -> None:
    motion = pygame.event.Event(pygame.MOUSEMOTION, pos=(7.6, 8.2))

    assert inputs.translate(motion) == [Action(POINT, (7, 8))]


def test_unknown_key_name_is_an_error() -> None:
    with pytest.raises(ValueError):
        InputMap({"confirm": ["enterr"]})


def test_same_key_in_two_actions_is_an_error() -> None:
    with pytest.raises(ValueError, match="'e'"):
        InputMap({"confirm": ["e"], "inspect": ["e"]})


def test_held_follows_press_and_release_of_any_key_of_the_action(inputs: InputMap) -> None:
    assert not inputs.held("move_up")

    assert inputs.translate(key("w")) == [Action("move_up")]
    inputs.translate(key("up"))
    assert inputs.held("move_up")

    assert inputs.translate(pygame.event.Event(pygame.KEYUP, key=pygame.key.key_code("w"))) == []
    assert inputs.held("move_up")  # a seta ainda está apertada
    inputs.translate(pygame.event.Event(pygame.KEYUP, key=pygame.key.key_code("up")))
    assert not inputs.held("move_up")
    assert not inputs.held("unknown_action")


def test_mouse_wheel_becomes_an_action() -> None:
    inputs = InputMap({}, {"zoom_in": "wheel_up", "zoom_out": "wheel_down"})

    def wheel(y: int) -> pygame.event.Event:
        return pygame.event.Event(pygame.MOUSEWHEEL, x=0, y=y)

    assert inputs.translate(wheel(1)) == [Action("zoom_in")]
    assert inputs.translate(wheel(-2)) == [Action("zoom_out")]
    assert inputs.translate(wheel(0)) == []


def test_a_key_can_have_one_action_per_section() -> None:
    inputs = InputMap({"move_up": ["w"]}, extra=[Bindings({"editor_wall": ["w"]})])

    assert inputs.translate(key("w")) == [Action("move_up"), Action("editor_wall")]
    assert inputs.held("move_up")
    assert inputs.held("editor_wall")


def test_ctrl_keys_only_fire_with_ctrl_and_hide_the_plain_ones() -> None:
    inputs = InputMap({"editor_zone": ["z"], "undo": ["ctrl+z"]})
    with_ctrl = pygame.event.Event(
        pygame.KEYDOWN, key=pygame.key.key_code("z"), mod=pygame.KMOD_LCTRL
    )

    assert inputs.translate(with_ctrl) == [Action("undo")]
    assert inputs.translate(key("z")) == [Action("editor_zone")]


def test_releasing_a_mouse_button_ends_a_drag(inputs: InputMap) -> None:
    up = pygame.event.Event(pygame.MOUSEBUTTONUP, button=1, pos=(3, 4))

    assert inputs.translate(up) == [Action(RELEASE, (3, 4))]


def test_typing_turns_letters_into_text_and_keeps_only_enter_esc_and_backspace(
    inputs: InputMap,
) -> None:
    letter = pygame.event.Event(pygame.TEXTINPUT, text="w")
    assert inputs.translate(letter) == []  # sem campo de texto, a letra não importa

    inputs.set_typing(True)

    assert inputs.translate(letter) == [Action(TEXT, text="w")]
    assert inputs.translate(key("w")) == []  # não anda
    assert inputs.translate(key("space")) == []  # não confirma: o espaço vem no texto
    assert inputs.translate(key("return")) == [Action("confirm")]
    assert inputs.translate(key("escape")) == [Action("cancel")]
    assert inputs.translate(key("backspace")) == [Action(TEXT_BACK)]
    inputs.set_typing(False)
    assert inputs.translate(key("w")) == [Action("move_up")]
