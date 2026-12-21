"""Componentes da ficha e da criação (docs/04): recebem dados prontos e devolvem escolhas."""

import json
from collections.abc import Iterator
from pathlib import Path

import pygame
import pytest

from zehenya.engine.assets import AssetStore
from zehenya.engine.canvas import Canvas, Image
from zehenya.engine.input import POINT, TEXT, TEXT_BACK, Action
from zehenya.ui.aspect_list import ArchetypeView, AspectList, AspectRow
from zehenya.ui.grid_picker import Cell, GridPicker
from zehenya.ui.item_card import CardView, ChipView, ItemCard
from zehenya.ui.level_diamond import LevelDiamond
from zehenya.ui.panel import Panel
from zehenya.ui.progress_pips import ProgressPips
from zehenya.ui.tag_chip import TagChip
from zehenya.ui.text_field import TextField
from zehenya.ui.theme import FontRole, Theme
from zehenya.ui.theme_card import NAME, ThemeCard, ThemeView, TraitView

ROOT = Path(__file__).resolve().parents[2]


@pytest.fixture
def theme(tmp_path: Path) -> Iterator[Theme]:
    canvas = Canvas("Teste", (1920, 1080))
    assets = AssetStore(tmp_path, ["game"], canvas)
    palette = json.loads((ROOT / "data/config/palette.json").read_text(encoding="utf-8"))
    roles = ("ui", "reading", "measure", "heading")
    yield Theme(canvas, assets, palette, {role: FontRole("none", 18) for role in roles})
    canvas.close()


def image(theme: Theme) -> Image:
    return theme.canvas.load(pygame.Surface((16, 16), pygame.SRCALPHA))


@pytest.fixture
def panel(theme: Theme) -> Panel:
    return Panel(image(theme), 0.25, 16)


@pytest.fixture
def diamond(theme: Theme) -> LevelDiamond:
    return LevelDiamond(theme, image(theme), 32)


def test_the_text_field_types_erases_and_esc_brings_back_the_old_text(theme: Theme) -> None:
    field = TextField(theme, (0, 0, 300, 50), hint="Nome")
    field.value = "Ana"
    assert field.handle(Action(TEXT, text="x")) is None
    assert field.value == "Ana"  # fora da edição, não digita

    field.start()
    for action in (Action(TEXT, text="b"), Action(TEXT_BACK), Action(TEXT, text="!")):
        field.handle(action)
    field.draw(focused=True)
    assert field.value == "Ana!"
    assert field.handle(Action("cancel")) == "cancel"
    assert field.value == "Ana"
    field.start()
    field.handle(Action(TEXT, text="ra"))
    assert field.handle(Action("confirm")) == "done"
    assert (field.value, field.editing) == ("Anara", False)


def test_the_text_field_stops_at_its_limit(theme: Theme) -> None:
    field = TextField(theme, (0, 0, 300, 50), limit=4)
    field.start()

    field.handle(Action(TEXT, text="abcdef"))

    assert field.value == "abcd"


def test_the_aspect_list_turns_archetypes_and_chooses_only_available_rows(
    theme: Theme, diamond: LevelDiamond
) -> None:
    listing = AspectList(theme, diamond, (0, 0, 600, 600), 40)
    listing.set(
        [
            ArchetypeView("Guerreiro", [AspectRow("a", "A", 2, chosen=True), AspectRow("b", "B")]),
            ArchetypeView("Ladrão", [AspectRow("c", "C", unavailable="cheio")]),
        ]
    )
    listing.draw()
    assert listing.handle(Action("confirm")) == "a"
    listing.handle(Action("move_down"))
    assert listing.focused == AspectRow("b", "B")

    listing.handle(Action("move_right"))

    assert (listing.active, listing.focus) == (1, 0)
    assert listing.handle(Action("confirm")) is None
    listing.handle(Action("move_right"))
    assert listing.active == 0


def test_the_aspect_list_follows_the_mouse(theme: Theme, diamond: LevelDiamond) -> None:
    listing = AspectList(theme, diamond, (0, 0, 600, 600), 40)
    listing.set([ArchetypeView("G", [AspectRow("a", "A"), AspectRow("b", "B")])])
    listing.draw()
    _, y, _, h = listing._row_rect(1)

    listing.handle(Action(POINT, (100, int(y + h / 2))))

    assert listing.focus == 1
    assert listing.handle(Action("confirm", (100, int(y + h / 2)))) == "b"


def test_the_grid_picker_moves_in_two_directions_and_filters(theme: Theme) -> None:
    icon = image(theme)
    grid = GridPicker(theme, 0, 0, 64, columns=3)
    names = ("Espada", "Machado", "Lança", "Arco", "Escudo")
    grid.set(
        [
            Cell(name.lower(), icon, name, unavailable="x" if name == "Arco" else None)
            for name in names
        ]
    )
    grid.handle(Action("move_down"))
    assert grid.focused is not None and grid.focused.key == "arco"
    assert grid.handle(Action("confirm")) is None  # indisponível
    grid.handle(Action("move_right"))
    assert grid.handle(Action("confirm")) == "escudo"
    grid.draw()

    grid.set_query("es")

    assert [c.key for c in grid._cells] == ["espada", "escudo"]
    assert grid.focus == 1


def test_the_theme_card_says_which_row_is_under_the_cursor(
    theme: Theme, panel: Panel, diamond: LevelDiamond
) -> None:
    card = ThemeCard(theme, panel, diamond, 500, 40)
    view = ThemeView(
        "Soldado",
        [
            TraitView("Espadachim", 3, "aspect"),
            TraitView("—", None, "missing"),
            TraitView("Ofegante", 2, "flaw"),
        ],
    )

    height = card.draw(10, 20, view, focus=0, active=True)

    assert height == card.height(3)
    x, y, _, _ = card.name_rect()
    assert card.row_at((int(x + 5), int(y + 5))) == NAME
    assert card.row_at((int(x + 5), int(y + 40 + 12 + 40 + 5))) == 1
    assert card.row_at((0, 0)) is None


def test_the_item_card_explains_the_label_under_the_cursor(theme: Theme, panel: Panel) -> None:
    card = ItemCard(theme, panel, 400)
    card.show(
        CardView(
            image(theme),
            "Espada",
            "Uma espada comum.",
            [ChipView("Cortante 1", "reforça o corte")],
            uses=(3, 5),
        )
    )

    height = card.draw(0, 0)

    chip = card._chips[0]
    x, y, _, _ = chip.rect
    assert height > 128
    assert card.explanation_at((int(x + 2), int(y + 2))) == "reforça o corte"
    assert card.explanation_at((1900, 1000)) == ""
    card.show(None)
    assert card.draw(0, 0) == 0


def test_chips_pips_and_diamonds_draw_every_state(theme: Theme, diamond: LevelDiamond) -> None:
    chip = TagChip(theme, "fogo", explanation="queima", icon=image(theme))
    chip.draw(5, 5)
    assert chip.hit((6, 6)) and not chip.hit((500, 500))
    assert ProgressPips(theme).draw(0, 0, 2, 5) > 5 * 18
    for kind in ("aspect", "flaw", "missing"):
        diamond.draw(0, 0, 3, kind)
    diamond.draw(0, 0, None, "missing")
