from collections.abc import Iterator
from pathlib import Path

import pygame
import pytest

from zehenya.engine.assets import AssetStore
from zehenya.engine.canvas import Canvas
from zehenya.engine.input import POINT, Action
from zehenya.ui.confirm_dialog import ConfirmDialog
from zehenya.ui.dialogue_box import DialogueBox
from zehenya.ui.label import Label
from zehenya.ui.menu_list import MenuItem, MenuList
from zehenya.ui.panel import Panel
from zehenya.ui.theme import FontRole, Theme

PALETTE = {
    "text": "#FFFFFF",
    "gold_300": "#E8C97A",
    "leather_600": "#6B4A30",
    "parchment_400": "#C9B48E",
    "parchment_200": "#E9DCC0",
}


@pytest.fixture
def theme(tmp_path: Path) -> Iterator[Theme]:
    canvas = Canvas("Teste", (200, 200))
    assets = AssetStore(tmp_path, ["game"], canvas)
    fonts = {"ui": FontRole("none", 20), "reading": FontRole("none", 16)}
    yield Theme(canvas, assets, PALETTE, fonts)
    canvas.close()


def test_theme_refuses_colors_outside_the_palette(theme: Theme) -> None:
    assert theme.color("gold_300") == (0xE8, 0xC9, 0x7A)
    with pytest.raises(KeyError):
        theme.color("hot_pink")


def test_label_wraps_long_text(theme: Theme) -> None:
    short = Label(theme, "uma frase comprida demais para uma linha")
    wrapped = Label(theme, "uma frase comprida demais para uma linha", wrap_width=80)

    assert wrapped.size[0] <= 80 < short.size[0]
    assert wrapped.size[1] > short.size[1]


def test_empty_label_has_no_size_and_draws_nothing(theme: Theme) -> None:
    label = Label(theme, "")

    label.draw(0, 0)

    assert label.size == (0, 0)


def test_panel_keeps_corners_and_stretches_the_middle(theme: Theme) -> None:
    # Imagem 4x4: cantos vermelhos de 1 px, resto verde.
    surface = pygame.Surface((4, 4))
    surface.fill((0, 255, 0))
    for corner in ((0, 0), (3, 0), (0, 3), (3, 3)):
        surface.set_at(corner, (255, 0, 0))
    canvas = theme.canvas
    canvas.clear((0, 0, 0))

    Panel(canvas.load(surface), 0.25, border=10).draw(canvas, (20, 20, 100, 60))

    shot = canvas.snapshot()
    assert shot.get_at((25, 25))[:3] == (255, 0, 0)  # canto: 10 x 10, vermelho
    assert shot.get_at((115, 75))[:3] == (255, 0, 0)
    assert shot.get_at((70, 50))[:3] == (0, 255, 0)  # meio esticado
    assert shot.get_at((70, 25))[:3] == (0, 255, 0)  # borda de cima, sem canto
    assert shot.get_at((10, 10))[:3] == (0, 0, 0)  # fora do painel


ITEMS = [
    MenuItem("new_game", "Novo jogo", unavailable="Chega na Fase 1."),
    MenuItem("options", "Opções"),
    MenuItem("quit", "Sair"),
]


def menu(theme: Theme) -> MenuList:
    return MenuList(theme, ITEMS, x=10, y=100, width=180, line_height=20)


def test_arrows_move_the_focus_and_wrap_around(theme: Theme) -> None:
    menu_list = menu(theme)

    menu_list.handle(Action("move_up"))
    assert menu_list.focused.key == "quit"
    menu_list.handle(Action("move_down"))
    assert menu_list.focused.key == "new_game"


def test_confirm_chooses_only_available_options(theme: Theme) -> None:
    menu_list = menu(theme)

    assert menu_list.handle(Action("confirm")) is None
    menu_list.handle(Action("move_down"))
    assert menu_list.handle(Action("confirm")) == "options"


def test_pointer_focuses_and_click_chooses_the_option_under_it(theme: Theme) -> None:
    menu_list = menu(theme)

    menu_list.handle(Action(POINT, (50, 145)))  # terceira linha: y de 140 a 160
    assert menu_list.focused.key == "quit"
    assert menu_list.handle(Action("confirm", (50, 125))) == "options"


def test_click_outside_the_options_does_nothing(theme: Theme) -> None:
    menu_list = menu(theme)
    menu_list.handle(Action("move_down"))

    assert menu_list.handle(Action("confirm", (50, 10))) is None
    assert menu_list.focused.key == "options"


def test_draws_every_state_without_error(theme: Theme) -> None:
    menu_list = menu(theme)

    for _ in ITEMS:
        menu_list.draw()
        menu_list.handle(Action("move_down"))


def dialogue_box(theme: Theme) -> DialogueBox:
    surface = pygame.Surface((4, 4))
    surface.fill((40, 30, 20))
    panel = Panel(theme.canvas.load(surface), 0.25, border=4)
    return DialogueBox(theme, panel, (0, 0, 200, 200), portrait=40, line_height=20)


def test_the_dialogue_box_puts_the_choices_below_a_long_line(theme: Theme) -> None:
    box = dialogue_box(theme)
    portrait = theme.canvas.load(pygame.Surface((8, 8)))
    choices = [MenuItem("0", "Sim"), MenuItem("1", "Não")]

    box.show(portrait, "Odo", "Uma fala curta.", choices)
    short = box._menu.item_rect(0)[1]
    box.show(portrait, "Odo", "Uma fala bem mais comprida, que quebra em várias linhas.", choices)
    long = box._menu.item_rect(0)[1]
    box.draw()

    assert long > short
    assert box.handle(Action("move_down")) is None
    assert box.handle(Action("confirm")) == "1"


def confirm_dialog(theme: Theme) -> ConfirmDialog:
    surface = pygame.Surface((4, 4))
    panel = Panel(theme.canvas.load(surface), 0.25, border=4)
    question = "Gravar por cima do espaço 1?"
    return ConfirmDialog(theme, panel, question, yes="Sim", no="Não", width=180, line_height=20)


def test_confirm_dialog_starts_on_no(theme: Theme) -> None:
    dialog = confirm_dialog(theme)
    dialog.draw()

    assert dialog.handle(Action("confirm")) is False


def test_confirm_dialog_says_yes_only_when_chosen(theme: Theme) -> None:
    dialog = confirm_dialog(theme)

    assert dialog.handle(Action("move_up")) is None
    assert dialog.handle(Action("confirm")) is True


def test_escape_answers_no(theme: Theme) -> None:
    assert confirm_dialog(theme).handle(Action("cancel")) is False


def test_confirm_dialog_stays_in_the_middle_of_the_screen(theme: Theme) -> None:
    x, y, w, h = confirm_dialog(theme).area

    assert x + w / 2 == pytest.approx(100) and y + h / 2 == pytest.approx(100)
