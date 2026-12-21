import pytest
from combat_fakes import battle, fighter, foe
from fakes import FixedRng

from zehenya.domain.combat import BossState, CombatError, Order, Pending, Reply, Stock, Weapon
from zehenya.domain.combat_rules import Gain, Phase
from zehenya.domain.grid import CELLS, CombatGrid, Layer
from zehenya.domain.labels import Condition
from zehenya.domain.rng import Rng
from zehenya.domain.rolls import Outcome


def two_floors(columns: int = 20, rows: int = 12, edge: int = 5) -> CombatGrid:
    """Dois andares; o de cima só tem chão nas colunas antes de `edge`."""
    grid = CombatGrid.open(columns, rows, 2)
    upper = grid.layers[1]
    ground = upper.ground.copy()
    ground[:, edge * CELLS :] = False
    layers = [grid.layers[0], Layer(upper.step, upper.sight, upper.low, ground)]
    return CombatGrid(columns, rows, layers)


def low_wall(columns: int = 20, rows: int = 12, at: int = 5) -> CombatGrid:
    grid = CombatGrid.open(columns, rows)
    layer = grid.layers[0]
    low = layer.low.copy()
    low[:, at * CELLS - 1 : at * CELLS + 1] = True
    return CombatGrid(columns, rows, [Layer(layer.step, layer.sight, low, layer.ground)])


def kinds(fight_log: list[object], kind: str) -> list[object]:
    return [e for e in fight_log if getattr(e, "kind", None) == kind]


# --- Turnos ---------------------------------------------------------------------------


def test_the_sides_alternate_and_the_party_starts() -> None:
    fight = battle(
        fighter("a", (0, 0, 0)), fighter("b", (0, 0, 4)), foe("x", (0, 10, 0)), rng=Rng(1)
    )

    assert fight.side == "party"
    assert set(fight.choosable()) == {"a", "b"}
    fight.begin("a")
    assert fight.fighters["a"].actions == 2
    fight.end_turn()
    assert fight.choosable() == ["x"]
    fight.begin("x")
    fight.end_turn()
    # Quem sobra age em sequência no fim.
    assert fight.choosable() == ["b"]
    fight.begin("b")
    fight.end_turn()
    assert fight.round == 2
    assert set(fight.choosable()) == {"a", "b"}


def test_the_surprised_side_starts_second_and_is_caught_off_guard_in_round_one() -> None:
    fight = battle(fighter("a", (0, 0, 0)), foe("x", (0, 10, 0)), rng=Rng(1), surprised="party")

    assert fight.side == "foes"
    assert Condition("surprised", 2) in fight.fighters["a"].conditions
    fight.begin("x")
    fight.end_turn()
    fight.begin("a")
    fight.end_turn()
    assert fight.round == 2
    assert fight.side == "party"
    assert not fight.fighters["a"].conditions


def test_conditions_fade_or_grow_at_the_end_of_the_round() -> None:
    hero = fighter("a", (0, 0, 0), conditions=(Condition("protected", 2), Condition("burning", 2)))
    fight = battle(hero, foe("x", (0, 10, 0)), rng=Rng(1))

    fight.begin("a")
    fight.end_turn()
    fight.begin("x")
    fight.end_turn()

    assert hero.conditions == (Condition("protected", 1), Condition("burning", 4))


def test_stunned_takes_an_action() -> None:
    fight = battle(
        fighter("a", (0, 0, 0), conditions=(Condition("stunned", 1),)),
        foe("x", (0, 10, 0)),
        rng=Rng(1),
    )

    fight.begin("a")

    assert fight.fighters["a"].actions == 1


def test_no_actions_left_means_no_more_orders() -> None:
    fight = battle(fighter("a", (0, 0, 0)), foe("x", (0, 10, 0)), rng=Rng(1))
    fight.begin("a")
    fight.perform(Order("move", (0, 1, 0)))
    fight.perform(Order("aim"))

    with pytest.raises(CombatError):
        fight.perform(Order("aim"))


# --- Ataque ---------------------------------------------------------------------------


def test_an_attack_rolls_once_and_what_is_left_after_the_reaction_is_a_wound() -> None:
    wolf = foe("x", (0, 4, 2), defense=3, weapon="bite", limits={"body": 4})
    # Ataque 9 + 7 + 6 = 22: Sucesso, 6, e a espada 1 reforça: 7. O lobo bloqueia com
    # 6 + 6 + 3 = 15: Parcial, 2. Sobram 5, no braço (o dado da tabela de lugar deu 1).
    fight = battle(fighter("a", (0, 2, 2)), wolf, rng=FixedRng(9, 7, 6, 6, 1))
    fight.begin("a")

    fight.perform(Order("slash", (0, 4, 2)))

    assert wolf.conditions == (Condition("cut", 5, frozenset({"arm"})),)
    assert wolf.out == "down" and wolf.out_limit == "body"
    assert fight.winner == "party"


def test_the_area_hits_allies_too_with_the_same_dice() -> None:
    ally = fighter("b", (0, 5, 3), size=2)
    goblin = foe("x", (0, 4, 2), size=2)
    fight = battle(fighter("a", (0, 2, 2)), ally, goblin, rng=FixedRng(10, 10, 1, 1, 2, 1, 1, 3))
    fight.begin("a")

    fight.perform(Order("slash", (0, 4, 2)))

    totals = {e.detail.split(":")[1] for e in kinds(fight.log, "roll") if ":" in e.detail}
    # Uma soma só: 10 + 10 + 6, e +2 do tamanho (Médio contra Pequeno).
    assert totals == {"28"}
    assert any(c.definition == "cut" for c in ally.conditions)
    assert any(c.definition == "cut" for c in goblin.conditions)


def test_the_weapon_says_which_attacks_and_how_far() -> None:
    fight = battle(fighter("a", (0, 2, 2)), foe("x", (0, 4, 2)), rng=Rng(1))
    fight.begin("a")

    with pytest.raises(CombatError, match="não permite"):
        fight.perform(Order("crush", (0, 4, 2)))
    with pytest.raises(CombatError, match="alcance"):
        fight.perform(Order("slash", (0, 5, 2)))
    assert fight.fighters["a"].actions == 2


def test_a_tag_combination_turns_the_item_against_the_attack() -> None:
    # Corte na pedra: a espada 3 tira em vez de somar. 6 de Sucesso, menos 3.
    rock = foe("x", (0, 4, 2), tags=frozenset({"stone"}), armor=10)
    fight = battle(fighter("a", (0, 2, 2), level=3), rock, rng=FixedRng(9, 7))
    fight.begin("a")

    fight.perform(Order("slash", (0, 4, 2)))

    assert kinds(fight.log, "roll")[0].value == 3


def test_a_critical_failure_leaves_the_attacker_off_guard() -> None:
    fight = battle(fighter("a", (0, 2, 2), strike=0), foe("x", (0, 4, 2)), rng=FixedRng(1, 2))
    fight.begin("a")

    fight.perform(Order("slash", (0, 4, 2)))

    assert fight.fighters["a"].conditions == (Condition("distracted", 2),)
    assert not fight.fighters["x"].conditions


# --- Reação ---------------------------------------------------------------------------


def wolf_attacks(hero_fields: dict[str, object], faces: tuple[int, ...], **wolf: object):  # type: ignore[no-untyped-def]
    hero = fighter("a", (0, 2, 2), player=True, **hero_fields)
    attacker = foe("x", (0, 4, 2), **({"strike": 4, "weapon": "bite"} | wolf))
    fight = battle(hero, attacker, rng=FixedRng(*faces))
    fight.begin("a")
    fight.end_turn()
    fight.begin("x")
    return fight, hero


def test_the_player_chooses_the_reaction_and_the_timing_test_helps_only_the_roll() -> None:
    # Lobo: 10 + 10 + 4 = 24, Crítico: 8, e a mordida 1: Ameaça 9.
    fight, hero = wolf_attacks({}, (10, 10, 5, 5, 4))

    fight.perform(Order("pierce", (0, 2, 2)))
    assert fight.pending == Pending("a", "x", 9, "body", ("block", "dodge"))

    # Bloquear com o centro do teste: 5 + 5 + 4 + 5 = 19, Sucesso: o Poder segue 4.
    fight.respond(Reply("block", "center"))

    assert fight.pending is None
    assert hero.conditions == (Condition("puncture", 5),)


def test_the_panel_shows_what_each_reaction_leaves_in_each_outcome() -> None:
    fight, _ = wolf_attacks({}, (10, 10))
    fight.perform(Order("pierce", (0, 2, 2)))

    rows = {row.kind: row for row in fight.reaction_rows()}

    # Resistir só com armadura.
    assert "resist" not in rows
    block = {outcome: left for outcome, left, _ in rows["block"].left}
    # Bloquear com 4: no Crítico, 8 anulam 8; na Falha Crítica, nada se anula.
    assert block[Outcome.CRITICAL_SUCCESS] == 1
    assert block[Outcome.CRITICAL_FAILURE] == 9
    assert sum(chance for _, _, chance in rows["dodge"].left) == pytest.approx(1)


def test_each_roll_tells_its_dice() -> None:
    fight, _ = wolf_attacks({}, (10, 10, 5, 5, 4))
    fight.perform(Order("pierce", (0, 2, 2)))
    fight.respond(Reply("block"))

    roll, reaction = kinds(fight.log, "roll")[0], kinds(fight.log, "reaction")[0]
    assert (roll.dice, reaction.dice) == ((10, 10), (5, 5))  # type: ignore[attr-defined]


def test_without_the_timing_bonus_the_same_dice_give_less() -> None:
    fight, hero = wolf_attacks({}, (10, 10, 5, 5, 4))

    fight.perform(Order("pierce", (0, 2, 2)))
    fight.respond(Reply("block"))

    assert hero.conditions == (Condition("puncture", 7),)


def test_when_the_armor_holds_it_all_the_game_resolves_alone() -> None:
    fight, hero = wolf_attacks({"armor": 10}, (10, 10))

    fight.perform(Order("pierce", (0, 2, 2)))

    assert fight.pending is None
    assert kinds(fight.log, "reaction")[0].detail == "resist"
    assert not hero.conditions


def test_reacting_again_in_the_same_round_tires() -> None:
    faces = (10, 10, 5, 4, 4, 10, 10, 5, 4, 4)
    fight, hero = wolf_attacks({}, faces)

    fight.perform(Order("pierce", (0, 2, 2)))
    fight.respond(Reply("block"))
    fight.perform(Order("pierce", (0, 2, 2)))
    fight.respond(Reply("block"))

    first, second = kinds(fight.log, "reaction")
    # 5 + 4 + 4 = 13 é Parcial; na segunda, com -2, 11 é Falha.
    assert (first.value, second.value) == (2, 0)
    assert hero.reactions == 2


def test_a_dodge_that_cancels_everything_leaves_the_area() -> None:
    fight, hero = wolf_attacks({}, (8, 8, 8, 8), strike=1)

    fight.perform(Order("pierce", (0, 2, 2)))
    fight.respond(Reply("dodge"))

    assert hero.square != (0, 2, 2)
    assert not {(0, 2, 2), (0, 3, 2), (0, 2, 3), (0, 3, 3)} & set(hero.spot)
    assert not hero.conditions


def test_a_dodge_with_no_way_out_counts_as_a_block_without_armor() -> None:
    hero = fighter("a", (0, 0, 0), player=True, armor=2)
    wolf = foe("x", (0, 2, 0), strike=4, weapon="bite")
    fight = battle(hero, wolf, rng=FixedRng(10, 10, 5, 5, 4), grid=CombatGrid.open(4, 2))
    fight.begin("a")
    fight.end_turn()
    fight.begin("x")

    fight.perform(Order("pierce", (0, 0, 0)))
    fight.respond(Reply("dodge"))

    # Parcial, 2, sem os 2 da armadura: sobram 7 dos 9.
    assert hero.conditions == (Condition("puncture", 7),)


# --- Posição --------------------------------------------------------------------------


def advantage(fight, order: Order) -> int:  # type: ignore[no-untyped-def]
    fight.begin("a")
    return fight.preview(order)[0].advantage


def test_flanking_is_one_step_of_advantage() -> None:
    alone = battle(fighter("a", (0, 2, 2)), foe("x", (0, 4, 2)), rng=Rng(1))
    flanked = battle(
        fighter("a", (0, 2, 2)), fighter("b", (0, 6, 2)), foe("x", (0, 4, 2)), rng=Rng(1)
    )

    assert advantage(alone, Order("slash", (0, 4, 2))) == 0
    assert advantage(flanked, Order("slash", (0, 4, 2))) == 2


def test_cover_behind_a_low_wall_is_one_step_of_disadvantage() -> None:
    fight = battle(
        fighter("a", (0, 0, 2), weapon="bow"),
        foe("x", (0, 8, 2), weapon="bow"),
        rng=Rng(1),
        grid=low_wall(),
    )

    assert advantage(fight, Order("shoot", (0, 8, 2))) == -2


def test_shooting_from_the_floor_above_through_an_opening() -> None:
    fight = battle(
        fighter("a", (1, 0, 2), weapon="bow"),
        foe("x", (0, 10, 2), weapon="bow"),
        rng=Rng(1),
        grid=two_floors(),
    )

    assert advantage(fight, Order("shoot", (0, 10, 2))) == 2


def test_only_ranged_attacks_cross_floors() -> None:
    fight = battle(fighter("a", (1, 3, 2)), foe("x", (0, 5, 2)), rng=Rng(1), grid=two_floors())
    fight.begin("a")

    with pytest.raises(CombatError, match="andares"):
        fight.perform(Order("slash", (0, 5, 2)))


def test_reach_against_who_cannot_reach_back() -> None:
    fight = battle(
        fighter("a", (0, 1, 2), weapon="spear"), foe("x", (0, 5, 2), weapon="bite"), rng=Rng(1)
    )

    assert advantage(fight, Order("pierce", (0, 4, 2))) == 2


def test_size_helps_the_bigger_one_strike() -> None:
    fight = battle(fighter("a", (0, 1, 2), size=4), foe("x", (0, 4, 2)), rng=Rng(1))

    assert advantage(fight, Order("slash", (0, 4, 2))) == 2


# --- Empurrar -------------------------------------------------------------------------


def test_a_push_moves_the_target_away_up_to_five_squares() -> None:
    target = foe("x", (0, 4, 2), defense=0)
    fight = battle(fighter("a", (0, 2, 2)), target, rng=FixedRng(9, 7, 1, 1))
    fight.begin("a")

    fight.perform(Order("push", "x"))

    assert target.square == (0, 9, 2)


@pytest.mark.parametrize(("strike", "falls"), [(6, True), (5, False)])
def test_pushing_down_needs_six_left_after_the_reaction(strike: int, falls: bool) -> None:
    target = foe("x", (1, 4, 2), defense=0)
    fight = battle(
        fighter("a", (1, 2, 2), strike=strike),
        target,
        rng=FixedRng(9, 7, 1, 1),
        grid=two_floors(edge=8),
    )
    fight.begin("a")

    fight.perform(Order("push", "x"))

    if falls:
        # Queda de um andar: Ameaça 4, sem armadura; e uma ação a menos.
        assert target.square == (0, 7, 2)
        assert Condition("bruise", 4) in target.conditions
        assert target.lost_actions == 1
    else:
        assert target.square == (1, 6, 2)


# --- Combate e Interação sem dano -----------------------------------------------------


def test_preparing_a_defense_protects_an_ally_nearby() -> None:
    ally = fighter("b", (0, 4, 2))
    fight = battle(fighter("a", (0, 2, 2)), ally, foe("x", (0, 15, 2)), rng=FixedRng(9, 7))
    fight.begin("a")

    fight.perform(Order("defend", "b"))

    assert ally.conditions == (Condition("protected", 4),)


def test_preparing_a_defense_does_not_feed_on_its_own_protection() -> None:
    hero = fighter("a", (0, 2, 2), conditions=(Condition("protected", 6),))
    fight = battle(hero, foe("x", (0, 15, 2)), rng=FixedRng(9, 7))
    fight.begin("a")

    fight.perform(Order("defend", "a"))

    # 9 + 7 + 4 = 20: Sucesso, 4, sem os 6 do Protegido. Fica o maior: 6.
    assert hero.conditions == (Condition("protected", 6),)
    assert kinds(fight.log, "roll")[0].value == 4


def test_the_protection_adds_to_the_next_reaction_only() -> None:
    fight, hero = wolf_attacks(
        {"conditions": (Condition("protected", 4),)}, (10, 10, 5, 6, 4, 10, 10, 5, 6, 4)
    )

    # Ameaça 9. Bloquear: 5 + 6 + 4 + 4 do Protegido = 19, Sucesso: 8. Sobra 1.
    fight.perform(Order("pierce", (0, 2, 2)))
    fight.respond(Reply("block"))
    assert hero.conditions == (Condition("puncture", 1),)

    # Sem o Protegido e com o cansaço, os mesmos dados dão 5 + 6 + 4 - 2 = 13: Parcial, 1.
    fight.perform(Order("pierce", (0, 2, 2)))
    fight.respond(Reply("block"))
    assert hero.conditions == (Condition("puncture", 1), Condition("puncture", 8))


def test_aiming_adds_to_the_next_attack_only() -> None:
    hero = fighter("a", (0, 2, 2))
    fight = battle(hero, foe("x", (0, 4, 2), armor=12), rng=FixedRng(9, 7, 9, 7))
    fight.begin("a")

    fight.perform(Order("aim"))
    assert hero.conditions == (Condition("aiming", 1),)
    preview = fight.preview(Order("slash", (0, 4, 2)))[0]
    assert ("condition", "aiming", 1) in [(t.kind, t.key, t.value) for t in preview.terms]
    fight.perform(Order("slash", (0, 4, 2)))

    assert not hero.conditions


def test_persuading_until_the_mind_is_full_makes_the_enemy_give_up() -> None:
    target = foe("x", (0, 8, 2), defense=0, limits={"mind": 3})
    fight = battle(fighter("a", (0, 2, 2), talk=3), target, rng=FixedRng(12, 12, 1, 1))
    fight.begin("a")

    fight.perform(Order("persuade", "x"))

    assert Condition("hesitant", 6) in target.conditions
    assert target.out == "down" and target.out_limit == "mind"


def test_inspiring_reaches_allies_around_and_fear_consumes_it() -> None:
    near = fighter("b", (0, 4, 2))
    far = fighter("c", (0, 15, 2))
    fight = battle(
        fighter("a", (0, 2, 2), talk=3), near, far, foe("x", (0, 18, 8)), rng=FixedRng(9, 7)
    )
    fight.begin("a")

    fight.perform(Order("inspire"))
    assert near.conditions == (Condition("inspired", 3),)
    assert not far.conditions

    fight.afflict("b", "frightened", 2)
    assert near.conditions == (Condition("inspired", 1),)


# --- Magia ----------------------------------------------------------------------------


def mage(**fields: object):  # type: ignore[no-untyped-def]
    return fighter("m", (0, 2, 2), schools={"elementalism": 2}, forms=frozenset({"fire"}), **fields)


def test_a_spell_in_an_area_is_paid_once_and_leaves_a_zone() -> None:
    target = foe("x", (0, 8, 2))
    # 10 + 10 + 2 escolhidos + 2 da magia = 24: Crítico, 4. O alvo bloqueia e tropeça.
    fight = battle(mage(), target, rng=FixedRng(10, 10, 1, 1))
    fight.begin("m")

    fight.perform(Order("cast", (0, 8, 2), form="fire", method="po", power=2))

    assert Condition("burn", 4) in target.conditions
    assert fight.fighters["m"].conditions == (Condition("drained", 2),)
    assert fight.fighters["m"].actions == 1
    (zone,) = fight.zones
    assert zone.tags == {"fire"} and zone.rounds == 2


def test_the_power_cannot_pass_the_school_plus_a_magic_aspect() -> None:
    fight = battle(mage(), foe("x", (0, 8, 2)), rng=Rng(1))
    fight.begin("m")

    with pytest.raises(CombatError, match="fora de 1 a 2"):
        fight.perform(Order("cast", (0, 8, 2), form="fire", method="po", power=3))


def test_the_screen_asks_the_cap_of_the_power_before_casting() -> None:
    fight = battle(mage(), foe("x", (0, 8, 2)), rng=Rng(1))

    assert fight.cast_cap("m", "fire") == 2


def test_the_extra_action_spell_is_free_once_per_round() -> None:
    fight = battle(mage(), foe("x", (0, 15, 2)), rng=FixedRng(6, 6, 6, 6))
    hero = fight.fighters["m"]
    fight.begin("m")

    fight.perform(Order("cast", form="fire", method="en", power=1))
    assert hero.actions == 2 and hero.extra_used
    assert Condition("imbued", 1, frozenset({"fire"})) in hero.conditions
    fight.perform(Order("cast", form="fire", method="en", power=1))

    assert hero.actions == 1


def test_a_critical_failure_turns_the_spell_on_the_caster() -> None:
    fight = battle(mage(), foe("x", (0, 15, 2)), rng=FixedRng(1, 1))
    fight.begin("m")

    fight.perform(Order("cast", (0, 8, 2), form="fire", method="po", power=1))

    assert fight.fighters["m"].conditions == (Condition("burn", 1), Condition("drained", 1))
    assert not fight.zones


@pytest.mark.parametrize(("wet", "burns"), [(False, True), (True, False)])
def test_ending_the_turn_on_burning_ground_catches_fire_unless_wet(wet: bool, burns: bool) -> None:
    conditions = (Condition("wet", 3),) if wet else ()
    target = foe("x", (0, 8, 2), armor=12, conditions=conditions)
    fight = battle(mage(), target, rng=FixedRng(10, 10))
    fight.begin("m")
    fight.perform(Order("cast", (0, 8, 2), form="fire", method="po", power=1))
    fight.end_turn()

    fight.begin("x")
    fight.end_turn()

    assert any(c.definition == "burning" for c in target.conditions) is burns


# --- Chefe ----------------------------------------------------------------------------


def boss(category: str = "boss", **fields: object):  # type: ignore[no-untyped-def]
    phases = (
        Phase(text_key="phase.one"),
        Phase(
            text_key="phase.two",
            counts="fire",
            limit_scale=0.5,
            gains=(Gain(condition="protected", level=2),),
        ),
    )
    return foe("boss", (0, 10, 2), size=4, boss=BossState(category, phases), **fields)  # type: ignore[arg-type]


def test_the_boss_falls_only_by_filling_its_phases() -> None:
    big = boss()
    fight = battle(fighter("a", (0, 0, 0)), fighter("b", (0, 0, 4)), big, rng=Rng(1))
    state = big.boss
    assert state is not None
    # Chefe: 4 por personagem, 2 personagens.
    assert state.limit == 8

    fight.afflict("boss", "cut", 5)
    fight.afflict("boss", "cut", 7)
    assert state.phase == 1 and big.standing
    # Perde metade das Condições e ganha as da Fase nova; o Limite cai à metade.
    assert big.conditions == (Condition("cut", 2), Condition("cut", 3), Condition("protected", 2))
    assert state.limit == 4

    fight.afflict("boss", "cut", 6)
    assert state.progress == 0
    fight.afflict("boss", "burn", 4, action_tags=frozenset({"fire"}))
    assert big.out == "down"


def test_the_boss_rolls_three_dice_keeps_two_and_uses_one_aspect_up_to_six() -> None:
    big = boss(strike=8)
    big.square = (0, 4, 2)
    fight = battle(
        fighter("a", (0, 2, 2)), fighter("b", (0, 2, 6)), big, rng=FixedRng(3, 11, 8, 1, 1, 1)
    )
    fight.begin("a")
    fight.end_turn()
    fight.begin("boss")
    assert fight.fighters["boss"].actions == 1

    fight.perform(Order("slash", (0, 2, 2)))

    # 11 + 8 + 6 do Aspecto + 2 do tamanho = 27.
    assert ":27:" in kinds(fight.log, "roll")[0].detail


def test_the_boss_turns_follow_the_size_of_the_party() -> None:
    party = [fighter(name, (0, 0, row)) for name, row in (("a", 0), ("b", 3), ("c", 6))]
    big = boss()
    fight = battle(*party, big, rng=Rng(1))
    assert big.boss is not None and big.boss.turns == 2

    fight.begin("a")
    fight.end_turn()
    fight.begin("boss")
    fight.perform(Order("move", (0, 9, 2)))
    assert big.actions == 1
    fight.end_turn()

    assert fight.choosable() == ["b", "c"]


def test_the_legendary_action_does_not_take_the_turn_of_anyone() -> None:
    big = boss("legendary")
    fight = battle(fighter("a", (0, 0, 0)), fighter("b", (0, 0, 4)), big, rng=Rng(1))
    fight.begin("a")
    fight.end_turn()

    fight.legendary("boss")
    fight.end_turn()

    assert fight.side == "foes"
    fight.begin("boss")
    assert big.actions == 2
    with pytest.raises(CombatError):
        fight.legendary("boss")


# --- Movimento ------------------------------------------------------------------------


def test_walking_is_ten_squares_and_can_be_split_and_undone() -> None:
    fight = battle(fighter("a", (0, 0, 0)), foe("x", (0, 18, 10)), rng=Rng(1))
    hero = fight.fighters["a"]
    fight.begin("a")

    with pytest.raises(CombatError):
        fight.perform(Order("move", (0, 11, 0)))
    fight.perform(Order("move", (0, 4, 0)))
    fight.perform(Order("move", (0, 8, 0)))
    assert hero.actions == 1 and hero.move_left == 2

    fight.undo_move()
    assert hero.square == (0, 0, 0) and hero.actions == 2


def test_squares_next_to_an_enemy_cost_two() -> None:
    fight = battle(fighter("a", (0, 4, 0)), foe("x", (0, 10, 0)), rng=Rng(1))
    fight.begin("a")

    assert fight.reach("a")[(0, 7, 0)] == 4


def test_held_fighters_spend_an_action_to_break_free() -> None:
    hero = fighter("a", (0, 0, 0), conditions=(Condition("stuck", 3),))
    fight = battle(hero, foe("x", (0, 18, 10)), rng=FixedRng(9, 7))
    fight.begin("a")

    with pytest.raises(CombatError, match="preso"):
        fight.perform(Order("move", (0, 3, 0)))
    fight.perform(Order("break_free"))

    assert not hero.conditions


def test_fleeing_from_an_exit() -> None:
    grid = CombatGrid.open(20, 12)
    grid.exits = frozenset({(0, 0, 0)})
    fight = battle(fighter("a", (0, 0, 0)), foe("x", (0, 18, 10)), rng=Rng(1), grid=grid)
    fight.begin("a")

    fight.flee()

    assert fight.winner == "fled"


def test_the_same_seed_repeats_the_fight() -> None:
    def run(seed: int) -> list[object]:
        fight = battle(fighter("a", (0, 2, 2)), foe("x", (0, 4, 2)), rng=Rng(seed))
        fight.begin("a")
        fight.perform(Order("slash", (0, 4, 2)))
        return list(fight.log)

    assert run(7) == run(7)


def test_weapons_are_swapped_from_the_quick_bar() -> None:
    hero = fighter("a", (0, 0, 0), weapons=(Weapon("unarmed"),))
    hero.bag = [Stock("sword", hand="right"), Stock("bow", bar=2), Stock("spear")]
    fight = battle(hero, foe("x", (0, 18, 10)), rng=Rng(1))
    fight.begin("a")

    with pytest.raises(CombatError):
        fight.perform(Order("swap_weapon", item=2))  # na mochila, fora da barra
    fight.perform(Order("swap_weapon", item=1))

    assert fight.wielded("a", "left") == Weapon("bow", 1, "bow")  # o arco ocupa as duas
    assert (hero.bag[0].bar, hero.actions) == (2, 1)
