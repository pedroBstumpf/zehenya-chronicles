import json
from collections.abc import Iterator
from pathlib import Path

import pygame
import pytest

from zehenya.engine.assets import AssetStore
from zehenya.engine.canvas import Canvas
from zehenya.engine.input import Action
from zehenya.ui.dice_tray import DiceTray
from zehenya.ui.limit_bar import BarValue, LimitBar
from zehenya.ui.panel import Panel
from zehenya.ui.power_slider import PowerSlider
from zehenya.ui.quick_bar import QuickBar, Slot
from zehenya.ui.tab_bar import TabBar
from zehenya.ui.theme import FontRole, Theme
from zehenya.ui.timing_bar import SPOT, TimingBar
from zehenya.ui.tooltip import Tooltip

ROOT = Path(__file__).resolve().parents[2]


@pytest.fixture
def theme(tmp_path: Path) -> Iterator[Theme]:
    canvas = Canvas("Teste", (1920, 1080))
    assets = AssetStore(tmp_path, ["game"], canvas)
    palette = json.loads((ROOT / "data/config/palette.json").read_text(encoding="utf-8"))
    fonts = {role: FontRole("none", 18) for role in ("ui", "reading", "measure")}
    yield Theme(canvas, assets, palette, fonts)
    canvas.close()


@pytest.fixture
def panel(theme: Theme) -> Panel:
    image = pygame.Surface((48, 48), pygame.SRCALPHA)
    return Panel(theme.canvas.load(image), 16, 16)


def test_the_timing_bar_grades_where_the_marker_stops(theme: Theme) -> None:
    bar = TimingBar(theme, (0, 0, 700, 26))

    bar.start(1.0, 0.2, 0.05)
    bar.update(SPOT)
    assert bar.stop() == "center"
    bar.start(1.0, 0.2, 0.05)
    bar.update(SPOT - 0.08)
    assert bar.stop() == "band"
    bar.start(1.0, 0.2, 0.05)
    bar.update(0.1)
    assert bar.stop() == "miss"


def test_the_marker_that_crosses_the_bar_misses(theme: Theme) -> None:
    bar = TimingBar(theme, (0, 0, 700, 26))
    bar.start(1.0, 0.2, 0.05)

    bar.update(1.2)

    assert not bar.running and bar.result == "miss"


def test_the_power_slider_stays_between_one_and_the_cap(theme: Theme) -> None:
    slider = PowerSlider(theme, (100, 100, 400, 12))
    slider.set(1, 3)

    slider.handle(Action("move_left"))
    assert slider.value == 1
    for _ in range(5):
        slider.handle(Action("move_right"))
    assert slider.value == 3
    slider.handle(Action("confirm", (110, 105)))
    assert slider.value == 1


def test_the_quick_bar_has_the_hands_at_the_ends_and_says_what_is_under_the_cursor(
    theme: Theme, panel: Panel
) -> None:
    bar = QuickBar(theme, panel, bottom=1048, hand=136, cell=96)
    bar.set([Slot("left", "Z"), *(Slot(str(n), str(n + 1)) for n in range(6)), Slot("right", "X")])

    left, first, right = bar.slot_rect("left"), bar.slot_rect("0"), bar.slot_rect("right")
    assert left[0] < first[0] < right[0]
    assert left[2] > first[2]
    x, y, w, h = bar.area
    assert x + w / 2 == 960 and y + h == 1048
    assert bar.hit((round(right[0] + 10), round(right[1] + 10))) == "right"
    assert bar.hit((0, 0)) is None
    bar.draw()


def test_a_click_on_a_tab_makes_it_active(theme: Theme) -> None:
    tabs = TabBar(theme, ["Itens", "Combate", "Magia"], (0, 1000, 600, 60))

    x, y, w, h = tabs.tab_rect(2)
    assert tabs.handle(Action("confirm", (round(x + w / 2), round(y + h / 2)))) == 2
    assert tabs.active == 2


def test_the_limit_bar_tells_which_bar_is_under_the_cursor(theme: Theme) -> None:
    bars = LimitBar(theme, 380)
    values = [BarValue("C", 9, 12), BarValue("M", 12, 12), BarValue("E", 8, 12)]

    height = bars.draw(10, 10, "Iara", values, "gold_300")

    assert height > 0
    assert bars.hit((20, round(10 + height - 12))) == 2
    assert bars.hit((900, 900)) is None


def test_the_dice_roll_then_stay_for_a_while(theme: Theme, panel: Panel) -> None:
    tray = DiceTray(theme, panel, (0, 0, 520, 150), rolling=0.4, shown=1.0)
    tray.show((7, 11), (0, 1), "7 + 11 +6 = 24: Crítico")

    tray.update(0.5)
    assert tray.visible
    tray.draw()
    tray.update(1.0)
    assert not tray.visible


def test_the_tooltip_stays_inside_the_screen(theme: Theme, panel: Panel) -> None:
    tip = Tooltip(theme, panel)

    tip.show("Corte no braço 3, Queimadura 2", (1910, 1070))
    tip.draw()
    tip.hide()
    tip.draw()
