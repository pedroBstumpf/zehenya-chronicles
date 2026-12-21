import json
import shutil
from collections.abc import Iterator
from pathlib import Path

import pygame
import pytest

from zehenya.app import main as app
from zehenya.content.loader import load
from zehenya.domain.maps import Point
from zehenya.scenes.exploration.scene import ExplorationScene
from zehenya.scenes.map_editor.scene import MapEditorScene
from zehenya.scenes.title.scene import TitleScene


class Session:
    """O jogo aberto no editor, com data/ e assets/ copiados: gravar não toca no repositório."""

    def __init__(self, root: Path, map_id: str) -> None:
        shutil.copytree(app.ROOT / "data", root / "data")
        shutil.copytree(app.ROOT / "assets", root / "assets")
        self.root = root
        content = app.load_content(root)
        self.canvas = app.open_canvas(content)
        self.game = app.build_game(
            self.canvas, content, root / "assets", editor_map=map_id, data_root=root / "data"
        )

    @property
    def editor(self) -> MapEditorScene:
        top = self.game.scenes.top
        assert isinstance(top, MapEditorScene)
        return top

    def send(self, event: pygame.event.Event) -> None:
        for action in self.game.inputs.translate(event):
            self.game.scenes.handle(action)

    def key(self, name: str, ctrl: bool = False) -> None:
        mod = pygame.KMOD_LCTRL if ctrl else 0
        self.send(pygame.event.Event(pygame.KEYDOWN, key=pygame.key.key_code(name), mod=mod))
        self.send(pygame.event.Event(pygame.KEYUP, key=pygame.key.key_code(name), mod=mod))

    def screen(self, at: Point) -> tuple[int, int]:
        x, y = self.editor.camera.to_screen(at)
        return round(x), round(y)

    def click(self, at: Point, button: int = 1) -> None:
        self.press(at, button)
        self.release(at, button)

    def press(self, at: Point, button: int = 1) -> None:
        pos = self.screen(at)
        self.send(pygame.event.Event(pygame.MOUSEMOTION, pos=pos, rel=(0, 0), buttons=(0, 0, 0)))
        self.send(pygame.event.Event(pygame.MOUSEBUTTONDOWN, button=button, pos=pos))

    def move(self, at: Point) -> None:
        pos = self.screen(at)
        self.send(pygame.event.Event(pygame.MOUSEMOTION, pos=pos, rel=(0, 0), buttons=(1, 0, 0)))

    def release(self, at: Point, button: int = 1) -> None:
        self.send(pygame.event.Event(pygame.MOUSEBUTTONUP, button=button, pos=self.screen(at)))

    def draw(self) -> None:
        self.canvas.clear((0, 0, 0))
        self.game.scenes.draw(self.canvas)


@pytest.fixture
def session(tmp_path: Path) -> Iterator[Session]:
    opened = Session(tmp_path, "sandbox")
    yield opened
    opened.canvas.close()


def test_opens_the_map_over_the_title_and_draws_every_tool(session: Session) -> None:
    editor = session.editor
    assert editor.map.id == "sandbox"
    for key in ("v", "m", "w", "z", "g", "b", "a", "l", "p"):
        session.key(key)
        session.move((20, 20))
        session.draw()
    assert editor.tool.name == "point"


def test_wall_line_is_added_and_undone(session: Session) -> None:
    session.key("w")
    for at in ((30, 30), (34, 30), (34, 34)):
        session.click(at)
    session.click((34, 34), button=3)  # clique direito termina

    walls = session.editor.map.floors[0].walls
    assert walls[-1].points == ((30, 30), (34, 30), (34, 34))
    assert walls[-1].id == "w10"  # o sandbox já tem até o w9
    assert session.editor.dirty

    session.key("z", ctrl=True)
    assert len(session.editor.map.floors[0].walls) == 8
    assert not session.editor.dirty
    session.key("y", ctrl=True)
    assert len(session.editor.map.floors[0].walls) == 9


def test_door_ends_on_its_second_point(session: Session) -> None:
    session.key("w")
    session.editor.tool.choose("kind:door")
    session.click((30, 30))
    session.click((31.5, 30))

    door = session.editor.map.floors[0].walls[-1]
    assert (door.kind, door.points, door.open) == ("door", ((30, 30), (31.5, 30)), False)


def test_a_selected_door_is_locked_and_tied_to_a_lever(session: Session) -> None:
    session.key("v")
    session.press((41, 25))  # o portão do cercado
    session.release((41, 25))
    tool = session.editor.tool

    keys = [option.key for option in tool.options()]
    assert "locked" in keys
    assert "flag:sandbox.p5" in keys

    tool.choose("locked")
    tool.choose("flag:sandbox.p5")
    gate = session.editor.map.floors[0].walls[-1]
    assert (gate.id, gate.locked, gate.flag) == ("d2", False, None)

    tool.choose("flag:sandbox.p5")
    tool.choose("kind:wall")
    gate = session.editor.map.floors[0].walls[-1]
    assert (gate.kind, gate.locked, gate.flag) == ("wall", False, None)


def test_selected_fixed_asset_is_dragged_turned_and_deleted(session: Session) -> None:
    session.key("v")
    session.press((14, 8))
    session.move((15, 9))
    session.draw()  # durante o arraste, o asset é desenhado solto
    session.release((15, 9))

    stamp = session.editor.map.floors[0].stamps[0]
    assert stamp.at == (15, 9)
    session.key(".")
    session.key("]")
    stamp = session.editor.map.floors[0].stamps[0]
    assert (stamp.rotation, stamp.scale) == (55, 1.25)

    session.key("delete")
    assert len(session.editor.map.floors[0].stamps) == 11


def test_zone_with_tags_and_point_and_live_asset(session: Session) -> None:
    session.key("z")
    session.editor.tool.choose("tag:water")
    for at in ((30, 30), (33, 30), (33, 33)):
        session.click(at)
    session.click((30, 30))  # no primeiro ponto: fecha
    session.key("p")
    session.click((40, 30))
    session.key("a")
    session.editor.tool.choose("mode:live")
    session.editor.tool.choose("prop:campfire")
    session.click((42, 30))

    floor = session.editor.map.floors[0]
    assert floor.zones[-1].points == ((30, 30), (33, 30), (33, 33))
    assert floor.zones[-1].tags == ("water",)
    assert (floor.points[-1].id, floor.points[-1].at) == ("bed_1", (40, 30))
    assert floor.props[-1].prop == "campfire"
    assert floor.props[-1].id == "p7"


def test_a_cover_is_always_placed_as_live_object(session: Session) -> None:
    session.key("a")
    session.editor.tool.choose("mode:stamp")
    session.editor.tool.choose("prop:canopy")
    stamps = len(session.editor.map.floors[0].stamps)
    session.click((42, 30))

    floor = session.editor.map.floors[0]
    assert len(floor.stamps) == stamps
    assert floor.props[-1].prop == "canopy"


def test_link_joins_two_floors(session: Session) -> None:
    session.key("l")
    session.click((20, 19.5))
    session.key("page up")
    session.click((21, 19.5))

    link = session.editor.map.links[-1]
    assert (link.from_.floor, link.to.floor, link.to.at) == (0, 1, (21, 19.5))


def test_painting_an_open_floor_creates_its_mask_and_saves_it(session: Session) -> None:
    session.key("page up")
    session.key("b")
    session.press((20, 30))
    session.move((24, 30))
    session.release((24, 30))
    session.key("s", ctrl=True)

    assert not session.editor.dirty
    paint = session.editor.map.floors[1].paint
    assert paint is not None
    assert paint.mask == "maps/sandbox/paint_1"
    mask = session.root / "assets" / "game" / "maps" / "sandbox" / "paint_1.png"
    assert pygame.image.load(mask).get_at((22 * 12, 30 * 12))[0] > 100
    credits = (session.root / "assets" / "CREDITS.csv").read_text(encoding="utf-8")
    assert "game/maps/sandbox/paint_1.png,hand,map_editor" in credits
    saved = load(session.root / "data").maps["sandbox"]
    assert saved == session.editor.map


def test_undo_before_the_first_stroke_brings_the_file_back(session: Session) -> None:
    session.key("b")
    session.press((30, 10))
    session.release((30, 10))
    session.key("z", ctrl=True)

    assets = session.game.context.theme.assets
    assert assets.edited("maps/sandbox/paint_0") is None


def test_new_map_gets_a_floor_more_and_is_saved_with_its_names(tmp_path: Path) -> None:
    session = Session(tmp_path, "new_place")
    try:
        session.key("n", ctrl=True)
        session.key("s", ctrl=True)
    finally:
        session.canvas.close()

    content = load(tmp_path / "data")
    assert len(content.maps["new_place"].floors) == 2
    assert content.texts["map.new_place.floor_1"] == "Andar 2"
    texts = json.loads((tmp_path / "data" / "text" / "pt_br.json").read_text(encoding="utf-8"))
    assert texts["map.new_place.floor_0"] == "Andar 1"


def test_f5_plays_the_map_from_memory_where_the_editor_looks(session: Session) -> None:
    session.key("w")
    session.click((30, 30))
    session.click((32, 30))
    session.click((32, 30), button=3)
    session.key("page up")
    session.key("f5")

    exploration = session.game.scenes.top
    assert isinstance(exploration, ExplorationScene)
    assert exploration.focus == 1
    session.draw()
    session.key("escape")
    assert session.game.scenes.top is session.editor


def test_escape_with_unsaved_changes_asks_twice(session: Session) -> None:
    session.key("p")
    session.click((40, 30))

    session.key("escape")
    assert isinstance(session.game.scenes.top, MapEditorScene)
    session.key("escape")
    assert isinstance(session.game.scenes.top, TitleScene)


def test_editor_option_only_accepts_map_ids(capsys: pytest.CaptureFixture[str]) -> None:
    content = app.load_content()

    assert app.parse_args(["--editor", "new_place"], content).editor == "new_place"
    with pytest.raises(SystemExit):
        app.parse_args(["--editor", "../x"], content)
    assert "minúsculas" in capsys.readouterr().err


def test_f6_shows_the_map_as_a_player_from_the_mouse(session: Session) -> None:
    editor = session.editor
    editor.camera.look_at((26, 25.5))  # longe dos painéis
    hut = session.screen((26, 25.5))  # dentro da cabana, atrás da porta fechada
    session.send(
        pygame.event.Event(
            pygame.MOUSEMOTION, pos=session.screen((26, 30)), rel=(0, 0), buttons=(0, 0, 0)
        )
    )

    session.key("f6")
    session.game.scenes.update(0.1)
    session.draw()
    assert editor.player_view
    assert max(session.canvas.snapshot().get_at(hut)[:3]) < 40

    session.key("f6")
    session.draw()
    assert not editor.player_view
    assert max(session.canvas.snapshot().get_at(hut)[:3]) > 60
