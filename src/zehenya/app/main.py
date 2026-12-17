"""Ponto de entrada do jogo: `uv run zehenya`. Lê `data/`, monta as peças e roda.

`uv run zehenya --map <id>` abre um mapa direto, por cima da tela de título: é a porta
de desenvolvimento enquanto não há novo jogo. `--watch-assets` recarrega a arte a cada
vez que um arquivo de assets/ é salvo.
"""

import argparse
import sys
from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path

from zehenya.content.loader import ContentRepository, load
from zehenya.engine import loop
from zehenya.engine.assets import AssetStore
from zehenya.engine.canvas import Canvas, Color
from zehenya.engine.input import Bindings, InputMap
from zehenya.engine.scenes import SceneManager
from zehenya.presentation.context import GameContext
from zehenya.scenes.exploration.scene import ExplorationScene
from zehenya.scenes.title.scene import TitleScene
from zehenya.ui.theme import FontRole, Theme

# No .zip, o PyInstaller põe data/ e assets/ em _internal/, para onde sys._MEIPASS aponta.
ROOT = Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parents[3]))
WINDOW_SIZE = (1280, 720)
# O jogo desenha sempre nesta área, que se ajusta à janela (docs/02, "Loop principal").
SCREEN_SIZE = (1920, 1080)


@dataclass(frozen=True)
class Game:
    context: GameContext
    inputs: InputMap
    background: Color

    @property
    def scenes(self) -> SceneManager:
        return self.context.scenes


def load_content(root: Path = ROOT) -> ContentRepository:
    """Lê e confere `data/`. Com conteúdo inválido, para com o arquivo e o campo."""
    return load(root / "data")


def open_canvas(content: ContentRepository) -> Canvas:
    return Canvas(content.texts["game.name"], WINDOW_SIZE, logical_size=SCREEN_SIZE, resizable=True)


def build_game(
    canvas: Canvas,
    content: ContentRepository,
    assets_root: Path = ROOT / "assets",
    start_map: str | None = None,
) -> Game:
    """Cria as peças e abre a tela de título; com `start_map`, abre o mapa por cima dela.

    `assets_root` troca a pasta assets/ nos testes.
    """
    assets = AssetStore(assets_root, content.document("config/assets")["layers"], canvas)
    fonts = {role: FontRole(**spec) for role, spec in content.document("config/fonts").items()}
    theme = Theme(canvas, assets, content.document("config/palette"), fonts)
    keys = content.document("config/input")
    editor = Bindings(keys["editor"]["keys"], keys["editor"]["mouse"])
    inputs = InputMap(keys["keys"], keys["mouse"], [editor])
    context = GameContext(content, SceneManager(), theme, inputs)
    context.scenes.register("title", lambda: TitleScene(context))
    context.scenes.push("title")
    if start_map is not None:
        context.scenes.register("exploration", lambda: ExplorationScene(context, start_map))
        context.scenes.push("exploration")
    return Game(context, inputs, theme.color("leather_950"))


def parse_args(argv: Sequence[str], content: ContentRepository) -> argparse.Namespace:
    parser = argparse.ArgumentParser(prog="zehenya")
    parser.add_argument("--map", choices=sorted(content.maps), help="abre este mapa direto")
    parser.add_argument(
        "--watch-assets", action="store_true", help="recarrega a arte quando o arquivo muda"
    )
    return parser.parse_args(argv)


def main(argv: Sequence[str] | None = None) -> None:
    content = load_content()
    args = parse_args(sys.argv[1:] if argv is None else argv, content)
    canvas = open_canvas(content)
    try:
        game = build_game(canvas, content, start_map=args.map)
        watch = game.context.theme.assets if args.watch_assets else None
        loop.run(canvas, game.scenes, game.inputs, game.background, watch)
    finally:
        # Mesmo se algo quebrar, o Pygame é encerrado e a janela não fica presa na tela.
        canvas.close()
