"""Ponto de entrada do jogo: `uv run zehenya`. Lê `data/`, monta as peças e roda.

`uv run zehenya --map <id>` abre um mapa direto, por cima da tela de título, sem passar
pelo novo jogo. `--editor <id>` abre o editor de mapas com esse mapa, ou com um novo.
`--watch-assets` recarrega a arte a cada vez que um arquivo de assets/ é salvo.
"""

import argparse
import re
import sys
from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path

from zehenya.content.loader import ContentRepository, load
from zehenya.content.saves import SaveRepository, default_folder
from zehenya.domain.death import Fall
from zehenya.domain.maps import MapDef, Place
from zehenya.engine import loop
from zehenya.engine.assets import AssetStore
from zehenya.engine.canvas import Canvas, Color
from zehenya.engine.input import Bindings, InputMap
from zehenya.engine.scenes import SceneManager
from zehenya.presentation.context import GameContext
from zehenya.scenes.character_creation.scene import CharacterCreationScene
from zehenya.scenes.death_roll.scene import DeathRollScene
from zehenya.scenes.exploration.scene import ExplorationScene
from zehenya.scenes.map_editor.scene import MapEditorScene
from zehenya.scenes.party.scene import PartyScene
from zehenya.scenes.pause.scene import PauseScene
from zehenya.scenes.saves.scene import Mode, SavesScene
from zehenya.scenes.title.scene import TitleScene
from zehenya.ui.theme import FontRole, Theme

# No .zip, o PyInstaller põe data/ e assets/ em _internal/, para onde sys._MEIPASS aponta.
ROOT = Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parents[3]))
WINDOW_SIZE = (1280, 720)
# O jogo desenha sempre nesta área, que se ajusta à janela (docs/02, "Loop principal").
SCREEN_SIZE = (1920, 1080)
# Id de mapa novo: vira nome de arquivo, então só minúsculas, números e _.
MAP_ID = re.compile(r"[a-z0-9_]+")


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
    editor_map: str | None = None,
    data_root: Path = ROOT / "data",
    saves_folder: Path | None = None,
) -> Game:
    """Cria as peças e abre a tela de título; com `start_map`, abre o mapa por cima dela;
    com `editor_map`, o editor.

    `assets_root`, `data_root` e `saves_folder` trocam as pastas nos testes; o editor
    grava em `data_root`. Sem `saves_folder`, os saves ficam em `%APPDATA%`.
    """
    assets = AssetStore(assets_root, content.document("config/assets")["layers"], canvas)
    fonts = {role: FontRole(**spec) for role, spec in content.document("config/fonts").items()}
    theme = Theme(canvas, assets, content.document("config/palette"), fonts)
    keys = content.document("config/input")
    editor = Bindings(keys["editor"]["keys"], keys["editor"]["mouse"])
    menus = Bindings(keys["menus"]["keys"])
    combat = Bindings(keys["combat"]["keys"])
    inputs = InputMap(keys["keys"], keys["mouse"], [editor, menus, combat])
    slots = [f"slot_{n}" for n in range(1, content.document("rules/saves")["slots"] + 1)]
    saves = SaveRepository(saves_folder or default_folder(), slots)
    context = GameContext(content, SceneManager(), theme, inputs, saves)
    scenes = context.scenes
    scenes.register("title", lambda: TitleScene(context))

    def exploration(game_map: MapDef, start: Place | None = None) -> ExplorationScene:
        return ExplorationScene(context, game_map, start)

    def map_test(game_map: MapDef, start: Place) -> ExplorationScene:
        return ExplorationScene(context, game_map, start, saving=False)

    def saves_scene(mode: Mode, in_game: bool = False) -> SavesScene:
        return SavesScene(context, mode, in_game)

    def death_roll(falls: Sequence[Fall], defeated: bool, map_id: str) -> DeathRollScene:
        return DeathRollScene(context, falls, defeated, map_id)

    scenes.register("exploration", exploration)
    scenes.register("map_test", map_test)
    scenes.register("pause", lambda: PauseScene(context))
    scenes.register("character_creation", lambda: CharacterCreationScene(context))
    scenes.register("party", lambda tab="sheet": PartyScene(context, tab))
    scenes.register("saves", saves_scene)
    scenes.register("map_editor", lambda map_id: MapEditorScene(context, map_id, data_root))
    scenes.register("death_roll", death_roll)
    scenes.push("title")
    if start_map is not None:
        scenes.push("exploration", content.maps[start_map])
    if editor_map is not None:
        scenes.push("map_editor", editor_map)
    return Game(context, inputs, theme.color("leather_950"))


def parse_args(argv: Sequence[str], content: ContentRepository) -> argparse.Namespace:
    parser = argparse.ArgumentParser(prog="zehenya")
    parser.add_argument("--map", choices=sorted(content.maps), help="abre este mapa direto")
    parser.add_argument(
        "--editor", metavar="ID", type=_map_id, help="abre o editor com este mapa, ou um novo"
    )
    parser.add_argument(
        "--watch-assets", action="store_true", help="recarrega a arte quando o arquivo muda"
    )
    return parser.parse_args(argv)


def main(argv: Sequence[str] | None = None) -> None:
    content = load_content()
    args = parse_args(sys.argv[1:] if argv is None else argv, content)
    canvas = open_canvas(content)
    try:
        game = build_game(canvas, content, start_map=args.map, editor_map=args.editor)
        watch = game.context.theme.assets if args.watch_assets else None
        loop.run(canvas, game.scenes, game.inputs, game.background, watch)
    finally:
        # Mesmo se algo quebrar, o Pygame é encerrado e a janela não fica presa na tela.
        canvas.close()


def _map_id(value: str) -> str:
    if not MAP_ID.fullmatch(value):
        raise argparse.ArgumentTypeError("use minúsculas, números e _, como forest_village")
    return value
