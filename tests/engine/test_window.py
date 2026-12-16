import pygame
import pytest

from zehenya.app import main as app_main
from zehenya.engine import window


@pytest.fixture(autouse=True)
def headless(monkeypatch: pytest.MonkeyPatch) -> None:
    # Sem janela de verdade: o teste roda igual no PC e no CI.
    monkeypatch.setenv("SDL_VIDEODRIVER", "dummy")
    monkeypatch.setenv("SDL_AUDIODRIVER", "dummy")


def test_window_closes_when_player_clicks_x() -> None:
    window.open_window("Teste", (320, 240))
    try:
        pygame.event.post(pygame.event.Event(pygame.QUIT))
        window.run_until_closed()
    finally:
        window.close_window()

    assert not pygame.get_init()


def test_main_shuts_pygame_down_even_when_the_game_crashes(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    def crash() -> None:
        raise RuntimeError("falha simulada")

    monkeypatch.setattr(window, "run_until_closed", crash)

    with pytest.raises(RuntimeError, match="falha simulada"):
        app_main.main()

    assert not pygame.get_init()
