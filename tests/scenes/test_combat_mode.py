from collections.abc import Generator, Iterator

import pygame
import pytest

from zehenya.app import main as app
from zehenya.domain.abilities import Talent
from zehenya.domain.characters import Bond, Training
from zehenya.domain.combat import Pending, Reply, Winner
from zehenya.domain.death import DeathRoll, Fate
from zehenya.domain.encounters import defeated_flag
from zehenya.domain.evolution import Practice
from zehenya.domain.interaction import gone_flag
from zehenya.domain.maps import Place
from zehenya.domain.rng import Rng
from zehenya.domain.rolls import Outcome
from zehenya.engine.input import Action
from zehenya.presentation.event_animator import center_of
from zehenya.scenes.death_roll.scene import DeathRollScene
from zehenya.scenes.exploration.combat import CombatMode
from zehenya.scenes.exploration.scene import ExplorationScene

# Daqui o grupo vê os lobos do `sandbox`; os soldados ficam longe, de fora.
NEAR_WOLVES = Place(floor=0, at=(30, 12))


@pytest.fixture
def game() -> Iterator[app.Game]:
    content = app.load_content()
    canvas = app.open_canvas(content)
    try:
        game = app.build_game(canvas, content)
        game.context.rngs["combat"] = Rng(1)
        game.scenes.push("exploration", content.maps["sandbox"], NEAR_WOLVES)
        yield game
    finally:
        canvas.close()


def fight(game: app.Game) -> tuple[ExplorationScene, CombatMode]:
    scene = game.scenes.top
    assert isinstance(scene, ExplorationScene)
    game.scenes.update(0.01)
    assert scene.combat is not None
    return scene, scene.combat


def settle(game: app.Game, seconds: float = 5.0) -> None:
    for _ in range(int(seconds / 0.05)):
        game.scenes.update(0.05)


def press(game: app.Game, name: str) -> None:
    key = pygame.key.key_code(name)
    for action in game.inputs.translate(pygame.event.Event(pygame.KEYDOWN, key=key)):
        game.scenes.handle(action)


def test_seeing_a_hostile_band_starts_the_fight_and_the_others_watch(game: app.Game) -> None:
    _, combat = fight(game)
    fighters = combat.battle.fighters

    wolves = [f for f in fighters.values() if f.band == "sandbox_wolves"]
    soldiers = [f for f in fighters.values() if f.band == "sandbox_patrol"]
    assert len(wolves) == 3 and all(f.joined for f in wolves)
    assert len(soldiers) == 2 and not any(f.joined for f in soldiers)
    assert {f.id for f in fighters.values() if f.player} == {"test_1", "test_2", "test_3"}
    taken = [s for f in fighters.values() for s in f.spot]
    assert len(taken) == len(set(taken))  # cada um no seu espaço da grade


def test_walking_from_the_menu_spends_an_action_and_backspace_undoes_it(game: app.Game) -> None:
    scene, combat = fight(game)
    actor = combat.battle.fighters[combat.chosen or ""]
    start = actor.square
    target = min((s for s, cost in combat.battle.reach(actor.id).items() if cost == 2), key=str)
    game.scenes.draw(game.context.theme.canvas)  # monta o menu: a aba Movimento, com Andar em foco

    middle = scene.camera.to_screen(center_of(target, actor.side_len))
    scene.handle(Action("confirm", (round(middle[0]), round(middle[1]))))

    assert actor.square == target
    assert actor.actions == 1
    settle(game, 1)  # durante a animação, a vez espera
    press(game, "backspace")
    assert actor.square == start and actor.actions == 2


def test_a_reaction_waits_for_the_choice_of_the_player(game: app.Game) -> None:
    _, combat = fight(game)
    battle = combat.battle
    for _ in range(20):
        if battle.pending is not None:
            break
        if battle.side == "party" and battle.active is None:
            fighter_id = next(i for i in battle.choosable() if battle.fighters[i].player)
            battle.begin(fighter_id)
            battle.end_turn()
        settle(game, 3)
    assert battle.pending is not None

    settle(game, 1)
    waiting = battle.pending
    assert waiting is not None  # o jogo espera o tempo que for preciso
    press(game, "f8")
    press(game, "f8")  # desligado: sem marcador
    press(game, "x")  # bloqueia com a mão direita

    assert battle.pending is not waiting


def test_a_won_fight_keeps_the_band_and_the_barrel_away(game: app.Game) -> None:
    scene, combat = fight(game)
    battle = combat.battle
    for fighter in battle.fighters.values():
        if fighter.band == "sandbox_wolves":
            fighter.out = "down"
    battle.pieces["p6"].gone = True
    battle.winner = "party"
    settle(game, 0.2)
    press(game, "return")
    game.scenes.update(0.01)

    assert scene.combat is None
    flags = scene.state.flags
    assert defeated_flag("sandbox", "sandbox_wolves") in flags
    assert gone_flag("sandbox", "p6") in flags
    props = [p.id for floor in scene._live.floors for p in floor.props]
    assert "p6" not in props


def test_the_result_tells_what_each_one_trained_and_the_sheet_keeps_it(game: app.Game) -> None:
    state = game.context.state
    hero = state.party[0]
    slots = (Training(aspect="swordsman"),)
    first = hero.themes[0].model_copy(update={"training": slots})
    hero = hero.model_copy(update={"themes": (first, *hero.themes[1:])})
    game.context.state = state.model_copy(update={"party": (hero, *state.party[1:])})
    scene, combat = fight(game)
    battle = combat.battle
    battle.practices.append(Practice("test_1", frozenset({"swordsman"}), Outcome.SUCCESS))
    for fighter in battle.fighters.values():
        if fighter.band == "sandbox_wolves":
            fighter.out = "down"
    battle.winner = "party"
    settle(game, 0.2)
    game.scenes.draw(game.context.theme.canvas)  # o painel do resultado, com o resumo

    assert combat.summary == [f"{hero.name}: Espadachim 1/24"]
    press(game, "return")
    game.scenes.update(0.01)
    assert scene.state.party[0].themes[0].training == (Training(aspect="swordsman", successes=1),)


def fall(combat: CombatMode, fighter_id: str, fate: Fate) -> None:
    """Derruba um do grupo com a Rolagem de Morte que o teste quer."""
    fighter = combat.battle.fighters[fighter_id]
    points = {"death": -6, "thread": 0, "near": 6}[fate]
    fighter.out, fighter.out_limit = "down", "body"
    fighter.death = DeathRoll((1, 1, 1) if points < 0 else (3, 3, 3), points, fate)


def finish(game: app.Game, combat: CombatMode, winner: Winner) -> None:
    if winner == "party":
        for fighter in combat.battle.fighters.values():
            if fighter.band == "sandbox_wolves":
                fighter.out = "down"
    combat.battle.winner = winner
    settle(game, 0.2)
    press(game, "return")
    game.scenes.update(0.01)


def test_losing_with_someone_alive_wakes_the_party_at_the_entrance(game: app.Game) -> None:
    _, combat = fight(game)
    for member in ("test_1", "test_2", "test_3"):
        fall(combat, member, "near")
    finish(game, combat, "foes")
    assert isinstance(game.scenes.top, DeathRollScene)

    for _ in range(3):
        press(game, "return")  # a primeira Cicatriz de cada um
    press(game, "return")  # "o grupo acorda na entrada"

    scene = game.scenes.top
    assert isinstance(scene, ExplorationScene)
    entry = next(iter(game.context.content.maps["sandbox"].entries.values()))
    assert scene.party.leader.place == entry
    party = game.context.state.party
    assert all(len(m.marks) == 1 and m.marks[0].level == 2 for m in party)


def test_when_everyone_dies_the_game_goes_back_to_the_save_of_the_fight(game: app.Game) -> None:
    _, combat = fight(game)  # o jogo salvou ao começar a luta
    for member in ("test_1", "test_2", "test_3"):
        fall(combat, member, "death")
    finish(game, combat, "foes")
    for _ in range(3):
        press(game, "return")  # a despedida de cada um
    press(game, "return")  # "volta ao último save"

    assert isinstance(game.scenes.top, ExplorationScene)
    assert [m.id for m in game.context.state.party] == ["test_1", "test_2", "test_3"]


def test_a_dead_companion_leaves_and_who_had_a_bond_mourns(game: app.Game) -> None:
    state = game.context.state
    hero = state.party[0].model_copy(update={"bonds": (Bond(id="test_2", level=3),)})
    game.context.state = state.model_copy(update={"party": (hero, *state.party[1:])})
    _, combat = fight(game)
    fall(combat, "test_2", "death")
    finish(game, combat, "party")
    press(game, "return")  # despedir-se: sem mais nada a dizer, o mapa abre de novo

    assert isinstance(game.scenes.top, ExplorationScene)
    party = game.context.state.party
    assert [m.id for m in party] == ["test_1", "test_3"]
    assert [(c.definition, c.level) for c in party[0].conditions] == [("mourning", 3)]


def test_each_hand_lists_what_it_holds_and_the_bar_uses_its_items(game: app.Game) -> None:
    _, combat = fight(game)
    combat.chosen = "test_1"
    canvas = game.context.theme.canvas

    press(game, "z")  # a mão do escudo: Preparar defesa primeiro, as mãos esmagam
    game.scenes.draw(canvas)
    left = [c.key for c in combat._choices]
    assert left[0] == "left.defend" and "left.crush" in left and "left.slash" not in left
    assert left[-1] == "magic"

    press(game, "x")  # a espada corta e perfura
    game.scenes.draw(canvas)
    assert {"right.slash", "right.pierce"} <= {c.key for c in combat._choices}

    press(game, "1")  # a poção, no primeiro espaço
    game.scenes.draw(canvas)
    bag = combat.battle.fighters["test_1"].bag
    assert [bag[c.order.item or 0].item for c in combat._choices] == ["healing_potion"]


def test_a_weapon_in_the_bar_goes_to_the_hand_at_once(game: app.Game) -> None:
    _, combat = fight(game)
    combat.chosen = "test_2"  # lança na mão, arco no primeiro espaço
    archer = combat.battle.fighters["test_2"]

    press(game, "1")

    assert combat.battle.wielded("test_2", "right").id == "bow"
    assert archer.actions == 1


def test_q_swaps_the_pair_of_aspects(game: app.Game) -> None:
    _, combat = fight(game)
    combat.chosen = "test_1"
    press(game, "x")
    game.scenes.draw(game.context.theme.canvas)
    assert combat._menu is not None
    combat._menu.focus = next(i for i, c in enumerate(combat._choices) if c.key == "right.defend")
    choice = combat._focused()
    assert choice is not None
    order = combat._order(choice)
    assert order is not None and order.aspects is None  # o par que mais soma
    pairs = combat._pairs(order)
    assert len(pairs) > 1

    press(game, "q")

    swapped = combat._order(choice)
    assert swapped is not None and swapped.aspects == pairs[1]


def give(combat: CombatMode, fighter_id: str, ability: str) -> None:
    """Põe uma Habilidade na ficha da luta, no Aspecto da espada, Nível 3."""
    fighter = combat.battle.fighters[fighter_id]
    talent = Talent(combat.battle.book.abilities[ability], "swordsman", 3, 1)
    fighter.talents = (*fighter.talents, talent)


def wait_for(combat: CombatMode, pending: Pending) -> list[Reply]:
    """Faz a luta esperar a escolha do jogador e devolve o que ele respondeu."""
    got: list[Reply] = []

    def job() -> Generator[Pending, Reply]:
        got.append((yield pending))

    battle = combat.battle
    battle._job = job()
    battle._step(battle._job, None)
    return got


def test_v_asks_for_the_surprise_action_and_it_comes_at_the_next_gap(game: app.Game) -> None:
    _, combat = fight(game)
    battle = combat.battle
    give(combat, "test_1", "surprise_action")
    settle(game, 0.5)
    assert battle.active is None

    press(game, "v")
    game.scenes.update(0.01)

    assert battle.active == "test_1" and combat.chosen == "test_1"
    assert battle.log[-1].kind == "surprise"
    assert battle.uses_left("test_1", "out_of_turn") == 0


def test_second_chance_asks_and_enter_rolls_again(game: app.Game) -> None:
    _, combat = fight(game)
    give(combat, "test_1", "second_chance")
    settle(game, 0.5)
    pending = Pending(
        "test_1", "test_1", 0, "body", ("reroll", "keep"), kind="reroll", dice=(1, 4), total=5
    )
    got = wait_for(combat, pending)
    settle(game, 0.2)
    game.scenes.draw(game.context.theme.canvas)

    press(game, "return")

    assert got == [Reply("reroll")]


def test_g_passes_the_reaction_to_the_ally_with_safeguard(game: app.Game) -> None:
    _, combat = fight(game)
    battle = combat.battle
    wolf = next(f.id for f in battle.fighters.values() if f.band == "sandbox_wolves")
    settle(game, 0.5)
    options: tuple = ("resist", "block", "dodge")
    got = wait_for(combat, Pending("test_1", wolf, 3, "body", options, guards=("test_2",)))
    settle(game, 0.2)
    press(game, "f8")
    press(game, "f8")  # sem o teste de tempo

    press(game, "g")
    game.scenes.draw(game.context.theme.canvas)
    press(game, "left shift")  # ninguém esquiva por outro
    assert not got
    press(game, "x")

    assert len(got) == 1 and got[0].kind == "block" and got[0].guard == "test_2"


def test_g_grows_the_area_of_a_spell_with_enlarge(game: app.Game) -> None:
    _, combat = fight(game)
    combat.chosen = "test_3"
    canvas = game.context.theme.canvas
    press(game, "f1")
    game.scenes.draw(canvas)
    combat._use(next(c.key for c in combat._choices if c.aim == "open"))
    game.scenes.draw(canvas)
    assert combat._menu is not None
    index, choice = next((i, c) for i, c in enumerate(combat._choices) if combat._can_enlarge(c))
    combat._menu.focus = index
    combat._hover = combat.animator.shown["test_3"].at

    press(game, "g")

    order = combat._order(choice)
    assert order is not None and order.enlarge
    assert combat._side_of(choice) > choice.area
    press(game, "g")
    assert not combat._grown(choice)
