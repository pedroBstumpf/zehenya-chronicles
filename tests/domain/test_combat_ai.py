from combat_fakes import battle, fighter, foe

from zehenya.domain.combat_ai import act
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
