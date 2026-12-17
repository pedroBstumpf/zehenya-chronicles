import pygame
import pytest

from zehenya.app import main as app_main
from zehenya.engine import loop


def test_main_shuts_pygame_down_even_when_the_game_crashes(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    def crash(*args: object) -> None:
        raise RuntimeError("falha simulada")

    monkeypatch.setattr(loop, "run", crash)

    with pytest.raises(RuntimeError, match="falha simulada"):
        app_main.main([])

    assert not pygame.get_init()


def test_map_option_only_accepts_maps_of_data(capsys: pytest.CaptureFixture[str]) -> None:
    content = app_main.load_content()

    assert app_main.parse_args(["--map", "sandbox"], content).map == "sandbox"
    assert app_main.parse_args([], content).map is None
    assert not app_main.parse_args([], content).watch_assets
    assert app_main.parse_args(["--watch-assets"], content).watch_assets
    with pytest.raises(SystemExit):
        app_main.parse_args(["--map", "nowhere"], content)
    assert "sandbox" in capsys.readouterr().err
