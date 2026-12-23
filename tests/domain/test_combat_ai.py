from combat_fakes import battle, fighter, foe

from zehenya.domain.combat import Battle
from zehenya.domain.combat_ai import act, run, step
from zehenya.domain.labels import Condition
from zehenya.domain.rng import Rng


def test_the_ai_strikes_a_big_target_on_the_nearest_edge() -> None:
    # O gigante ocupa 4 por 4: o meio dele fica fora do alcance da espada.
    giant = foe("x", (0, 10, 4), size=5)
    fight = battle(fighter("a", (0, 8, 5)), giant, rng=Rng(1))
    fight.begin("a")

    act(fight, Rng(1))

    assert fight.log[0].kind == "roll"
    assert fight.log[0].detail.startswith("x:")


def test_the_ai_does_not_prepare_a_defense_it_already_has() -> None:
    hero = fighter("a", (0, 0, 0), conditions=(Condition("protected", 3),))
    fight = battle(hero, foe("x", (0, 18, 10)), rng=Rng(1))
    fight.begin("a")
    hero.actions = 1
    hero.free_move = False
    hero.moving = True
    hero.move_left = 0

    act(fight, Rng(1))

    assert not [e for e in fight.log if e.kind == "roll"]
    assert fight.active is None


def test_the_ai_leaves_alone_who_is_outside_the_fight() -> None:
    bystander = foe("s", (0, 6, 2), joined=False, band="patrol")
    fight = battle(fighter("a", (0, 16, 8)), foe("x", (0, 4, 2)), bystander, rng=Rng(1))
    fight.begin("a")
    fight.end_turn()
    fight.begin("x")

    act(fight, Rng(1))

    assert not bystander.joined
    assert fight.log[-1].kind == "move"


def test_one_step_at_a_time_plays_the_same_fight_as_the_whole_run() -> None:
    def setup() -> Battle:
        return battle(
            fighter("a", (0, 2, 2)), foe("x", (0, 12, 4)), foe("y", (0, 14, 8)), rng=Rng(7)
        )

    whole = setup()
    run(whole, Rng(3))
    stepped = setup()
    rng, last = Rng(3), None
    while stepped.winner is None and stepped.round <= 30:
        if stepped.pending:
            stepped.respond(stepped.suggest())
            continue
        last = step(stepped, rng, last)
        if last is None:
            break

    assert stepped.log == whole.log
    assert stepped.winner == whole.winner


def test_a_held_fighter_far_from_everyone_breaks_free_before_walking() -> None:
    held = foe("x", (0, 18, 10), conditions=(Condition("stuck", 3),))
    fight = battle(fighter("a", (0, 0, 0)), held, rng=Rng(1))
    fight.begin("a")
    fight.end_turn()
    fight.begin("x")

    act(fight, Rng(1))

    assert held.square == (0, 18, 10)
    assert held.actions == 1
    assert fight.log[-1].kind == "roll"
