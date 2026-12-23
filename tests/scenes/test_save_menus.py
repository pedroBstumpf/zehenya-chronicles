"""Novo jogo, pausa, salvar e carregar, pelas cenas (docs/07, "Saves")."""

import json
from collections.abc import Iterator
from pathlib import Path

import pytest

from zehenya.app import main as app
from zehenya.content.saves import FORMAT_VERSION
from zehenya.domain.maps import Place
from zehenya.engine.input import Action
from zehenya.scenes.exploration.scene import ExplorationScene
from zehenya.scenes.pause.scene import PauseScene
from zehenya.scenes.saves.scene import SavesScene
from zehenya.scenes.title.scene import TitleScene


@pytest.fixture
def game(tmp_path: Path) -> Iterator[app.Game]:
    content = app.load_content()
    canvas = app.open_canvas(content)
    try:
        yield app.build_game(canvas, content, saves_folder=tmp_path / "saves")
    finally:
        canvas.close()


def act(game: app.Game, *names: str) -> None:
    for name in names:
        game.scenes.handle(Action(name))


def top[T](game: app.Game, kind: type[T]) -> T:
    scene = game.scenes.top
    assert isinstance(scene, kind), type(scene)
    return scene


def new_game(game: app.Game) -> ExplorationScene:
    """Novo jogo, Sortear, o Resumo (a aba antes da primeira), Criar um companheiro,
    Sortear de novo e Começar."""
    act(game, "confirm")  # o foco começa em Novo jogo
    act(game, "menu_random", "menu_prev", "move_down", "confirm")
    act(game, "menu_random", "menu_prev", "confirm")
    return top(game, ExplorationScene)


def save_in_slot(game: app.Game, down: int = 0) -> None:
    """Esc, Salvar, o espaço (1 + `down`)."""
    act(game, "cancel", "move_down", "confirm", *["move_down"] * down, "confirm")


def test_title_without_saves_greys_out_continue_and_load(game: app.Game) -> None:
    title = top(game, TitleScene)

    items = {item.key: item for item in title._menu._items}
    assert items["new_game"].unavailable is None
    assert items["continue"].unavailable is not None
    assert items["load"].unavailable is not None


def test_new_game_opens_the_first_map_and_saves_at_once(game: app.Game) -> None:
    exploration = new_game(game)

    assert exploration.party.leader.at == (12, 38.5)
    auto = game.context.saves.slot("auto").save
    assert auto is not None and auto.state.location is not None
    assert auto.state.location.map == "village"


def test_save_and_load_bring_the_party_back_as_it_was(game: app.Game) -> None:
    exploration = new_game(game)
    exploration.party.select("companion_1")
    leader = exploration.party.leader
    leader.at = (9.0, 30.0)
    context = game.context
    context.state = context.state.model_copy(update={"flags": frozenset({"village.lever_gate"})})
    context.play_seconds = 125
    seen = exploration.explored.cells[0].copy()

    save_in_slot(game)
    assert top(game, SavesScene)._message.size[0] > 0  # "Salvo."
    act(game, "cancel", "cancel")
    exploration.party.leader.at = (20.0, 20.0)
    context.state = context.state.model_copy(update={"flags": frozenset()})

    act(game, "cancel", "move_down", "move_down", "confirm")  # Carregar
    act(game, "move_down", "confirm")  # espaço 1, depois do automático
    act(game, "move_up", "confirm")  # sim, o que não foi salvo se perde

    loaded = top(game, ExplorationScene)
    assert loaded is not exploration
    assert loaded.party.leader.id == "companion_1"
    assert loaded.party.leader.at == pytest.approx((9, 30))
    assert "village.lever_gate" in context.state.flags
    assert context.play_seconds == pytest.approx(125)
    assert (loaded.explored.cells[0] >= seen).all()


def test_overwriting_asks_and_no_keeps_the_old_save(game: app.Game) -> None:
    new_game(game)
    save_in_slot(game)
    first = game.context.saves.slot("slot_1").save
    act(game, "confirm")  # o mesmo espaço de novo

    act(game, "confirm")  # o foco começa no não

    assert game.context.saves.slot("slot_1").save == first


def test_continue_loads_the_newest_save(game: app.Game) -> None:
    exploration = new_game(game)
    exploration.party.leader.at = (9.0, 30.0)
    save_in_slot(game, down=2)
    act(game, "cancel", "cancel")
    game.scenes.reset("title")

    title = top(game, TitleScene)
    title._menu.focus = 1
    act(game, "confirm")

    assert top(game, ExplorationScene).party.leader.at == pytest.approx((9, 30))


def test_leaving_to_the_title_saves_on_the_automatic_slot(game: app.Game) -> None:
    exploration = new_game(game)
    exploration.party.leader.at = (9.0, 30.0)

    act(game, "cancel")
    top(game, PauseScene)
    act(game, "move_down", "move_down", "move_down", "move_down", "confirm")  # Sair

    top(game, TitleScene)
    auto = game.context.saves.slot("auto").save
    assert auto is not None and auto.state.location is not None
    assert auto.state.location.members[0].place == Place(floor=0, at=(9, 30))


def test_the_game_saves_by_itself_every_few_minutes(game: app.Game) -> None:
    exploration = new_game(game)
    exploration.party.leader.at = (9.0, 30.0)
    minutes = game.context.content.document("rules/saves")["autosave_minutes"]

    for _ in range(minutes * 60 + 1):
        exploration.update(1.0)

    auto = game.context.saves.slot("auto").save
    assert auto is not None and auto.play_seconds >= minutes * 60


def test_a_broken_save_offers_the_previous_copy(game: app.Game) -> None:
    exploration = new_game(game)
    save_in_slot(game)
    exploration.party.leader.at = (9.0, 30.0)
    act(game, "confirm", "move_up", "confirm")  # grava por cima: o primeiro vira .bak
    saves = game.context.saves
    saves.path("slot_1").write_text("estragado", encoding="utf-8")
    game.scenes.reset("title")

    act(game, "move_down", "move_down", "confirm")  # Carregar
    act(game, "move_down")
    assert top(game, SavesScene)._menu.focused.unavailable is None
    act(game, "confirm", "move_up", "confirm")  # sim, a cópia anterior

    assert top(game, ExplorationScene).party.leader.at == (12, 38.5)


def test_a_save_from_a_newer_version_shows_greyed_out(game: app.Game) -> None:
    new_game(game)
    saves = game.context.saves
    raw = json.loads(saves.path("auto").read_text(encoding="utf-8"))
    raw["format_version"] = FORMAT_VERSION + 1
    saves.path("auto").write_text(json.dumps(raw), encoding="utf-8")
    game.scenes.reset("title")

    act(game, "move_down", "move_down", "confirm")
    menu = top(game, SavesScene)._menu
    menu.draw()

    assert menu.focused.unavailable == game.context.text("saves.newer")


def test_a_save_from_before_the_hands_opens_with_the_weapon_in_hand(game: app.Game) -> None:
    new_game(game)
    save_in_slot(game)
    context = game.context
    path = context.saves.path("slot_1")
    raw = json.loads(path.read_text(encoding="utf-8"))
    raw["format_version"] = 3
    hero = raw["state"]["party"][0]
    hero["items"] = [
        {"item": "sharp_sword", "equipped": True},
        {"item": "shield", "equipped": True},
        {"item": "healing_potion"},
    ]
    path.write_text(json.dumps(raw), encoding="utf-8")

    context.load(context.saves.read("slot_1"))

    items = context.state.party[0].items
    assert [(c.item, c.hand, c.equipped) for c in items] == [
        ("sharp_sword", "right", False),
        ("shield", "left", False),
        ("healing_potion", None, False),
    ]


def test_the_pause_shows_the_keys_and_goes_back(game: app.Game) -> None:
    new_game(game)
    act(game, "cancel", "move_down", "move_down", "move_down", "confirm")  # Teclas
    pause = top(game, PauseScene)
    game.scenes.draw(game.context.theme.canvas)
    assert pause._keys_open

    act(game, "cancel")

    assert not pause._keys_open
    assert game.scenes.top is pause
