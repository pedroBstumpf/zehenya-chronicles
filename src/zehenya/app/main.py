"""Ponto de entrada do jogo: `uv run zehenya`. Lê a configuração, monta as peças e roda."""

import json
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from zehenya.engine import loop
from zehenya.engine.assets import AssetStore
from zehenya.engine.canvas import Canvas, Color
from zehenya.engine.input import InputMap
from zehenya.engine.scenes import Scene, SceneManager
from zehenya.scenes.title.scene import TitleScene
from zehenya.ui.panel import Panel
from zehenya.ui.theme import FontRole, Theme

# No .zip, o PyInstaller põe data/ e assets/ em _internal/, para onde sys._MEIPASS aponta.
ROOT = Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parents[3]))
WINDOW_SIZE = (1280, 720)
# O jogo desenha sempre nesta área, que se ajusta à janela (docs/02, "Loop principal").
SCREEN_SIZE = (1920, 1080)


@dataclass(frozen=True)
class Game:
    scenes: SceneManager
    inputs: InputMap
    background: Color


def read_json(path: Path) -> dict[str, Any]:
    # O leitor de data/ com validação chega na F0-06; até lá, JSON simples.
    result: dict[str, Any] = json.loads(path.read_text(encoding="utf-8"))
    return result


def texts(root: Path = ROOT) -> dict[str, str]:
    result: dict[str, str] = read_json(root / "data" / "text" / "pt_br.json")
    return result


def open_canvas(root: Path = ROOT) -> Canvas:
    return Canvas(texts(root)["game.name"], WINDOW_SIZE, logical_size=SCREEN_SIZE, resizable=True)


def build_game(canvas: Canvas, root: Path = ROOT, assets_root: Path | None = None) -> Game:
    """Cria as peças e abre a tela de título. `assets_root` troca a pasta assets/ nos testes."""
    data = root / "data"
    config = data / "config"
    assets = AssetStore(
        assets_root or root / "assets", read_json(config / "assets.json")["layers"], canvas
    )
    fonts = {role: FontRole(**spec) for role, spec in read_json(config / "fonts.json").items()}
    theme = Theme(canvas, assets, read_json(config / "palette.json"), fonts)
    title = read_json(data / "ui" / "title.json")
    words = texts(root)
    scenes = SceneManager()

    def title_scene() -> Scene:
        frame = title["panel"]
        panel = Panel(assets.image(frame["image"]), frame["slice"], frame["border"])
        return TitleScene(scenes, theme, words, title["background"], panel)

    scenes.register("title", title_scene)
    scenes.push("title")
    keys = read_json(config / "input.json")
    return Game(scenes, InputMap(keys["keys"], keys["mouse"]), theme.color("leather_950"))


def main() -> None:
    canvas = open_canvas()
    try:
        game = build_game(canvas)
        loop.run(canvas, game.scenes, game.inputs, game.background)
    finally:
        # Mesmo se algo quebrar, o Pygame é encerrado e a janela não fica presa na tela.
        canvas.close()
