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
        app_main.main()

    assert not pygame.get_init()
