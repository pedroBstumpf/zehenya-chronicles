from collections.abc import Iterator
from dataclasses import replace

import pygame
import pytest

from zehenya.app import main as app
from zehenya.domain.maps import Place
from zehenya.domain.movement import CELL
from zehenya.engine.input import Action
from zehenya.scenes.exploration.scene import ExplorationScene
from zehenya.scenes.title.scene import TitleScene


@pytest.fixture
def game() -> Iterator[app.Game]:
    """O `sandbox` sem bandos: aqui se testa andar e usar; a luta tem os testes dela."""
    content = replace(app.load_content(), encounters={})
    canvas = app.open_canvas(content)
    try:
        yield app.build_game(canvas, content, start_map="sandbox")
    finally:
        canvas.close()


def scene(game: app.Game, start: Place | None = None) -> ExplorationScene:
    if start is not None:
        game.scenes.push("exploration", game.context.content.maps["sandbox"], start)
    top = game.scenes.top
    assert isinstance(top, ExplorationScene)
    return top


def press(game: app.Game, name: str, kind: int = pygame.KEYDOWN) -> None:
    for action in game.inputs.translate(pygame.event.Event(kind, key=pygame.key.key_code(name))):
        game.scenes.handle(action)


def test_map_opens_at_its_entry_over_the_title(game: app.Game) -> None:
    exploration = scene(game)

    assert exploration.focus == 0
    assert exploration.party.leader.at == (6, 30)
    assert exploration.camera.center == (20, 28.75)  # a entrada (6, 30), sem sair do mapa


def test_floor_in_focus_changes_within_the_map(game: app.Game) -> None:
    exploration = scene(game)

    for _ in range(5):
        exploration.handle(Action("look_up"))
    assert exploration.focus == 2
    exploration.handle(Action("look_down"))
    assert exploration.focus == 1


def test_zoom_has_the_limits_of_the_rules(game: app.Game) -> None:
    exploration = scene(game)

    for _ in range(20):
        exploration.handle(Action("zoom_in"))
    assert exploration.camera.zoom == 1.5
    for _ in range(40):
        exploration.handle(Action("zoom_out"))
    assert exploration.camera.zoom == 0.7


def test_held_keys_move_the_leader_by_time_and_the_camera_follows(game: app.Game) -> None:
    exploration = scene(game, start=Place(floor=0, at=(30, 12)))
    leader = exploration.party.leader

    press(game, "s")
    game.scenes.update(0.5)
    press(game, "s", pygame.KEYUP)
    game.scenes.update(0.5)

    assert leader.at == pytest.approx((30, 12 + 5.25 * 0.5), abs=0.01)
    assert exploration.camera.center == pytest.approx(leader.at)


def test_shift_runs(game: app.Game) -> None:
    exploration = scene(game)
    leader = exploration.party.leader

    press(game, "left shift")
    press(game, "s")
    game.scenes.update(0.4)

    assert leader.at[1] == pytest.approx(30 + 9.375 * 0.4, abs=0.01)


def test_click_on_the_ground_walks_there(game: app.Game) -> None:
    exploration = scene(game)
    target = exploration.camera.to_screen((6, 36))

    exploration.handle(Action("confirm", (round(target[0]), round(target[1]))))
    for _ in range(120):
        game.scenes.update(1 / 60)

    assert exploration.party.leader.at == pytest.approx((6, 36), abs=0.3)


def test_click_on_a_follower_makes_it_the_leader(game: app.Game) -> None:
    exploration = scene(game)
    for _ in range(60):
        exploration.party.update(1 / 60, (1, 0))
    for _ in range(60):
        exploration.party.update(1 / 60)
    follower = exploration.party.followers[0]
    pos = exploration.camera.to_screen(follower.at)

    exploration.handle(Action("confirm", (round(pos[0]), round(pos[1]))))

    assert exploration.party.leader is follower


def test_the_canopy_fades_with_the_party_under_it(game: app.Game) -> None:
    exploration = scene(game)
    view = exploration._view
    canopy = game.context.content.maps["sandbox"].floors[0].props[2]

    exploration.party.go_to(Place(floor=0, at=canopy.at))
    for _ in range(240):
        game.scenes.update(1 / 60)

    assert view._cover(canopy) == 43  # 17% de 255


def test_the_ladder_takes_the_leader_up_and_the_focus_follows(game: app.Game) -> None:
    exploration = scene(game)

    assert exploration.party.go_to(Place(floor=1, at=(20, 19.5)))
    for _ in range(60 * 20):
        game.scenes.update(1 / 60)

    assert exploration.party.leader.floor == 1
    assert exploration.focus == 1


def test_pushing_the_bridge_edge_asks_and_enter_jumps(game: app.Game) -> None:
    # A plataforma sob a torre não tem parapeito: a borda norte fica em y = 8.
    exploration = scene(game, start=Place(floor=1, at=(45, 10.5)))

    press(game, "w")
    for _ in range(60):
        game.scenes.update(1 / 60)
    press(game, "w", pygame.KEYUP)
    assert exploration.party.jump_offer is not None

    press(game, "return")
    for _ in range(60):
        game.scenes.update(1 / 60)

    assert exploration.party.leader.floor == 0
    assert exploration.focus == 0


def test_escape_declines_the_jump_before_leaving(game: app.Game) -> None:
    exploration = scene(game, start=Place(floor=1, at=(45, 10.5)))
    press(game, "w")
    for _ in range(60):
        game.scenes.update(1 / 60)
    press(game, "w", pygame.KEYUP)

    press(game, "escape")

    assert exploration.party.jump_offer is None
    assert game.scenes.top is exploration


def test_every_floor_draws_and_cancel_opens_the_pause_over_the_map(game: app.Game) -> None:
    exploration = scene(game)
    canvas = game.context.theme.canvas
    for _ in range(3):
        canvas.clear((0, 0, 0))
        game.scenes.draw(canvas)
        exploration.handle(Action("look_up"))

    press(game, "escape")
    game.scenes.draw(canvas)
    for key in ("down", "down", "down", "down", "return"):  # Sair para o título
        press(game, key)

    assert isinstance(game.scenes.top, TitleScene)
    assert game.context.saves.slot("auto").save is not None


def known(exploration: ExplorationScene, x: float, y: float, floor: int = 0) -> bool:
    return bool(exploration.explored.cells[floor][int(y / CELL), int(x / CELL)])


def test_the_party_sight_opens_the_fog_and_the_memory_keeps_it(game: app.Game) -> None:
    exploration = scene(game, start=Place(floor=0, at=(30, 12)))

    assert known(exploration, 16, 12)
    assert not known(exploration, 55, 35)  # além dos 15 m

    press(game, "d")
    game.scenes.update(2)
    press(game, "d", pygame.KEYUP)
    game.scenes.update(0.1)

    seen = exploration.sight.visible([(exploration.party.leader.place, 15)])[0]
    assert not seen[int(12 / CELL), int(16 / CELL)]  # agora longe
    assert known(exploration, 16, 12)  # mas lembrado


def test_the_closed_door_of_the_hut_hides_inside_and_the_window_shows(game: app.Game) -> None:
    at_door = scene(game, start=Place(floor=0, at=(26, 30)))
    assert not known(at_door, 26, 25.5)

    at_window = scene(game, start=Place(floor=0, at=(26, 16)))
    assert known(at_window, 26, 25.5)


def run(game: app.Game, seconds: float) -> None:
    for _ in range(round(seconds * 60)):
        game.scenes.update(1 / 60)


def test_e_opens_the_hut_door_and_the_party_sees_and_walks_inside(game: app.Game) -> None:
    exploration = scene(game, start=Place(floor=0, at=(26, 29.5)))
    run(game, 0.1)
    assert exploration._hint._text == "E · Abrir a porta"

    press(game, "e")
    run(game, 0.1)

    assert "sandbox.d1" in game.context.state.flags
    assert known(exploration, 26, 25.5)
    assert exploration.party.go_to(Place(floor=0, at=(26, 25)))
    run(game, 2)
    assert exploration.party.leader.at == pytest.approx((26, 25), abs=0.3)

    press(game, "e")  # dentro, a porta continua ao alcance: fecha
    assert "sandbox.d1" in game.context.state.flags  # alguém ainda está no vão


def test_the_locked_gate_says_so_and_the_lever_opens_it(game: app.Game) -> None:
    at_gate = scene(game, start=Place(floor=0, at=(41, 23.8)))
    press(game, "e")

    assert at_gate._message._text == "Trancada. Deve abrir por outro lugar."
    assert not at_gate.party.go_to(Place(floor=0, at=(41, 28)))

    at_lever = scene(game, start=Place(floor=0, at=(45.5, 22.8)))
    press(game, "e")

    assert "sandbox.p5" in game.context.state.flags
    assert at_lever.party.go_to(Place(floor=0, at=(41, 28)))


def test_a_click_on_the_chest_walks_there_and_opens_it(game: app.Game) -> None:
    game.context.state = game.context.state.model_copy(update={"flags": frozenset({"sandbox.p5"})})
    exploration = scene(game, start=Place(floor=0, at=(41, 22)))
    chest = exploration.camera.to_screen((41, 29))

    exploration.handle(Action("confirm", (round(chest[0]), round(chest[1]))))
    run(game, 4)

    assert "sandbox.p4" in game.context.state.flags
    assert exploration._message._text == "O baú está vazio. Alguém chegou antes."
    assert "p4" in exploration._view._used


def test_talking_to_the_hermit_follows_the_choices_and_sets_flags(game: app.Game) -> None:
    exploration = scene(game, start=Place(floor=0, at=(12, 32.2)))
    run(game, 0.1)
    assert exploration._hint._text == "E · Falar com Odo"
    assert "hermit" in exploration._visible

    press(game, "e")
    talk = exploration.talk
    assert talk is not None
    assert [c.unavailable_key for c in talk.choices(game.context.state)] == [
        None,
        "dialogue.hermit.open_first",
        None,
    ]
    game.scenes.draw(game.context.theme.canvas)

    press(game, "return")  # Como se abre o portão?
    assert talk.node == "gate"
    leader = exploration.party.leader.at
    press(game, "s")  # na conversa, S desce na lista; o grupo não anda
    run(game, 0.5)
    press(game, "s", pygame.KEYUP)
    assert exploration.party.leader.at == leader

    press(game, "return")  # Obrigado.

    assert exploration.talk is None
    assert "met_hermit" in game.context.state.flags


def test_escape_ends_the_talk_before_leaving_the_map(game: app.Game) -> None:
    exploration = scene(game, start=Place(floor=0, at=(12, 32.2)))
    press(game, "e")

    press(game, "escape")

    assert exploration.talk is None
    assert game.scenes.top is exploration


def test_a_resident_out_of_sight_is_not_drawn(game: app.Game) -> None:
    exploration = scene(game, start=Place(floor=0, at=(50, 35)))

    assert exploration._visible == set()
