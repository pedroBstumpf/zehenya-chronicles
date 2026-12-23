"""Criação de personagem e ficha do grupo, pelas cenas (docs/04; docs/06 §3, §12)."""

from collections.abc import Iterator
from pathlib import Path

import pytest

from zehenya.app import main as app
from zehenya.domain.characters import Goal, Trait
from zehenya.domain.creation import rename_theme
from zehenya.engine.input import TEXT, TEXT_BACK, Action
from zehenya.scenes.character_creation.scene import CharacterCreationScene
from zehenya.scenes.exploration.scene import ExplorationScene
from zehenya.scenes.party.scene import PartyScene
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


def draw(game: app.Game) -> None:
    game.scenes.draw(game.context.theme.canvas)


def top[T](game: app.Game, kind: type[T]) -> T:
    scene = game.scenes.top
    assert isinstance(scene, kind), type(scene)
    return scene


def creation(game: app.Game) -> CharacterCreationScene:
    act(game, "confirm")  # Novo jogo
    return top(game, CharacterCreationScene)


def test_new_game_opens_the_creation_and_every_step_draws(game: app.Game) -> None:
    scene = creation(game)

    for _ in range(8):
        draw(game)
        act(game, "menu_next")
    act(game, "menu_random")
    for _ in range(8):
        draw(game)
        act(game, "menu_next")

    assert scene.step == 0


def test_the_name_is_typed_and_the_keys_do_not_move_meanwhile(game: app.Game) -> None:
    scene = creation(game)
    inputs = game.context.inputs

    act(game, "confirm")  # o foco começa no nome
    assert inputs.typing
    for action in (Action(TEXT, text="Iaro"), Action(TEXT_BACK), Action(TEXT, text="a")):
        game.scenes.handle(action)
    act(game, "move_down", "confirm")

    assert scene.draft.name == "Iara"
    assert not inputs.typing


def test_start_is_greyed_out_until_nothing_is_missing(game: app.Game) -> None:
    scene = creation(game)
    act(game, "menu_prev")  # Resumo
    act(game, "confirm")
    assert game.scenes.top is scene  # nada começa: falta tudo

    act(game, "menu_random", "confirm")

    exploration = top(game, ExplorationScene)
    party = game.context.state.party
    assert [m.id for m in party] == ["hero"]
    assert exploration.party.leader.id == "hero"
    assert game.context.state.silver >= 100


def test_a_created_companion_starts_bonded_to_the_hero(game: app.Game) -> None:
    creation(game)
    act(game, "menu_random", "menu_prev", "move_down", "confirm")  # Criar um companheiro
    scene = top(game, CharacterCreationScene)
    assert (scene.current, scene.step) == (1, 0)

    act(game, "menu_random", "menu_prev", "confirm")

    hero, friend = game.context.state.party
    assert [(b.id, b.level) for b in hero.bonds] == [("companion_1", 2)]
    assert [(b.id, b.level) for b in friend.bonds] == [("hero", 2)]


def test_the_themes_step_takes_aspects_and_points_from_the_keyboard(game: app.Game) -> None:
    scene = creation(game)
    act(game, "menu_next", "menu_next")  # Temas
    act(game, "confirm")  # o primeiro Aspecto do primeiro arquétipo vai ao Tema 1
    chosen = scene.draft.themes[0].aspects
    assert len(chosen) == 1

    act(game, "inspect", "move_down", "move_right", "move_right")  # nos Temas: + +

    assert scene.draft.level(chosen[0]) == 3
    act(game, "move_left")
    assert scene.draft.level(chosen[0]) == 2


def test_random_asks_before_replacing_a_sheet_the_player_changed(game: app.Game) -> None:
    scene = creation(game)
    act(game, "menu_random")  # ficha em branco: sorteia sem perguntar
    first = scene.draft
    act(game, "menu_random")  # a sorteada, sem mudança: também
    second = scene.draft
    assert second != first

    scene.change(rename_theme(scene.draft, 0, "Outro nome"))  # o jogador mexeu
    changed = scene.draft
    act(game, "menu_random")
    assert scene.draft == changed  # pergunta; o foco começa no não
    act(game, "confirm")
    assert scene.draft == changed

    act(game, "menu_random", "move_up", "confirm")  # sim
    assert scene.draft != changed


def test_escape_asks_before_leaving_the_creation(game: app.Game) -> None:
    creation(game)

    act(game, "cancel", "confirm")  # o foco começa no não
    top(game, CharacterCreationScene)
    act(game, "cancel", "move_up", "confirm")

    top(game, TitleScene)


def open_party(game: app.Game, key: str = "party") -> PartyScene:
    """A ficha do grupo de teste, pela exploração do `--map`."""
    game.scenes.push("exploration", game.context.content.maps["sandbox"])
    act(game, key)
    return top(game, PartyScene)


def test_c_opens_the_sheet_and_every_tab_draws(game: app.Game) -> None:
    sheet = open_party(game)

    for number in range(1, 7):
        act(game, f"group_{number}")
        draw(game)
    act(game, "menu_next")

    assert sheet.member == 1
    act(game, "party")
    top(game, ExplorationScene)


def test_the_evolution_tab_chooses_a_training_and_spends_a_story_point(game: app.Game) -> None:
    sheet = open_party(game)
    act(game, "group_2")
    assert sheet.tab == "evolution"

    act(game, "confirm", "confirm")  # o primeiro espaço, e o primeiro Aspecto do Tema
    draw(game)
    hero = game.context.state.party[0]
    assert hero.themes[0].training[0].aspect == hero.themes[0].aspects[0].id

    act(game, "menu_spend")
    draw(game)
    act(game, "move_up", "confirm")  # a pergunta começa no "não"
    hero = game.context.state.party[0]
    assert hero.story_points == 0
    assert hero.themes[0].training[0].successes == 4
    act(game, "party")
    top(game, ExplorationScene)


def test_the_evolution_tab_chooses_a_goal_and_marks_it_with_a_story_point(
    game: app.Game,
) -> None:
    open_party(game)
    act(game, "group_2", "move_down", "move_down")  # o Objetivo do primeiro Tema
    act(game, "confirm")  # os modelos: Dominar um Aspecto é o primeiro
    draw(game)
    act(game, "confirm", "confirm")  # o primeiro alvo é o primeiro Aspecto do Tema
    assert game.context.inputs.typing
    draw(game)
    game.scenes.handle(Action(TEXT, text="!"))
    act(game, "confirm")

    hero = game.context.state.party[0]
    goal = hero.themes[0].goal
    assert goal is not None
    assert (goal.model, goal.target, goal.track) == ("master", "swordsman", 0)
    assert goal.name == "Espadachim!"
    assert not game.context.inputs.typing

    act(game, "menu_spend", "move_up", "confirm")
    hero = game.context.state.party[0]
    assert hero.themes[0].goal is not None and hero.themes[0].goal.track == 1
    assert hero.story_points == 0
    draw(game)


def test_a_completed_goal_offers_the_realization(game: app.Game) -> None:
    sheet = open_party(game)
    state = game.context.state
    hero = state.party[0]
    themes = list(hero.themes)
    goal = Goal(model="master", target="swordsman", name="Lâmina", track=6)
    themes[0] = themes[0].model_copy(update={"goal": goal})
    hero = hero.model_copy(update={"themes": tuple(themes)})
    game.context.state = state.model_copy(update={"party": (hero, *state.party[1:])})
    act(game, "group_2")
    assert sheet.tab == "evolution"

    act(game, *["move_down"] * 9, "confirm")  # a Realização vem depois dos três Temas
    draw(game)
    act(game, "move_down", "confirm")  # +1 Nível num Aspecto do Tema
    act(game, "confirm")  # o Espadachim
    draw(game)
    act(game, "confirm")  # o Defeito fica

    hero = game.context.state.party[0]
    assert hero.themes[0].aspects[0] == Trait(id="swordsman", level=5)
    assert hero.themes[0].goal is None
    assert (hero.xp, hero.story_points) == (5, 2)
    draw(game)


def test_i_opens_the_backpack_and_enter_equips(game: app.Game) -> None:
    sheet = open_party(game, "inventory")
    assert sheet.tab == "backpack"
    act(game, "menu_next")  # o segundo do grupo: lança na mão, arco na barra
    items = [c.item for c in sheet.character.items]
    bow = items.index("bow")
    for _ in range(bow):
        act(game, "move_down")

    act(game, "confirm")

    carried = {c.item: c.hand for c in game.context.state.party[1].items}
    assert carried["bow"] == "right" and carried["spear"] is None
    act(game, "inventory")
    top(game, ExplorationScene)


def test_z_x_and_the_numbers_put_the_item_in_a_hand_or_in_the_bar(game: app.Game) -> None:
    sheet = open_party(game, "inventory")
    items = [c.item for c in sheet.character.items]
    for _ in range(items.index("sharp_sword")):
        act(game, "move_down")

    act(game, "hand_left")
    assert sheet.character.items[sheet._items.focus].hand == "left"
    act(game, "quick_6")
    assert sheet.character.items[sheet._items.focus].bar == 5
    draw(game)  # a barra aparece embaixo da Mochila


def test_g_gives_the_item_to_another_in_the_party(game: app.Game) -> None:
    open_party(game, "inventory")
    first = game.context.state.party[0].items[0]

    act(game, "menu_give", "confirm")  # o primeiro da lista: o segundo do grupo
    draw(game)

    party = game.context.state.party
    assert len(party[0].items) == 4
    assert party[1].items[-1].item == first.item
    assert not party[1].items[-1].equipped
