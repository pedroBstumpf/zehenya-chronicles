from pathlib import Path

import pytest


@pytest.fixture(autouse=True)
def headless(monkeypatch: pytest.MonkeyPatch) -> None:
    # Sem janela nem som de verdade: os testes rodam igual no PC e no CI.
    monkeypatch.setenv("SDL_VIDEODRIVER", "dummy")
    monkeypatch.setenv("SDL_AUDIODRIVER", "dummy")


@pytest.fixture(autouse=True)
def saves_elsewhere(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    # Nenhum teste grava nos saves de verdade do jogador.
    monkeypatch.setenv("APPDATA", str(tmp_path / "appdata"))
