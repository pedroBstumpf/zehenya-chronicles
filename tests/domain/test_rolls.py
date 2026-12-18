from collections import Counter
from itertools import product

import pytest
from fakes import CONDITIONS, TAGS, FixedRng

from zehenya.domain.labels import Condition
from zehenya.domain.rolls import (
    Outcome,
    Term,
    advantage_bonus,
    build_power,
    final_power,
    luck_value,
    outcome_odds,
    outcome_of,
    power_result,
    roll_luck,
    roll_power,
    sum_odds,
)


@pytest.mark.parametrize(
    ("total", "outcome"),
    [
        (6, Outcome.CRITICAL_FAILURE),
        (7, Outcome.FAILURE),
        (12, Outcome.FAILURE),
        (13, Outcome.PARTIAL),
        (18, Outcome.PARTIAL),
        (19, Outcome.SUCCESS),
        (23, Outcome.SUCCESS),
        (24, Outcome.CRITICAL_SUCCESS),
    ],
)
def test_the_total_picks_the_outcome(total: int, outcome: Outcome) -> None:
    assert outcome_of(total) is outcome


@pytest.mark.parametrize(
    ("power", "expected"),
    [
        # Falha Crítica, Falha, Parcial, Sucesso, Crítico
        (6, (-6, 0, 3, 6, 12)),
        (5, (-5, 0, 3, 5, 10)),
        (2, (-2, 0, 1, 2, 4)),
        # Abaixo de 2 conta como 2; na Falha Crítica, o Poder negativo pesa se for pior.
        (1, (-2, 0, 1, 2, 4)),
        (0, (-2, 0, 1, 2, 4)),
        (-3, (-3, 0, 1, 2, 4)),
    ],
)
def test_the_outcome_turns_the_power_into_the_result(power: int, expected: tuple[int, ...]) -> None:
    assert tuple(power_result(outcome, power) for outcome in Outcome) == expected


def test_the_floor_can_be_lowered_for_magic() -> None:
    results = tuple(power_result(outcome, 1, minimum=0) for outcome in Outcome)

    assert results == (-1, 0, 1, 1, 2)


def test_a_power_roll_adds_two_d12_to_the_power() -> None:
    roll = roll_power(4, FixedRng(9, 7))

    assert roll.dice == (9, 7)
    assert roll.total == 20
    assert roll.outcome is Outcome.SUCCESS
    assert roll.result == 4


def test_a_boss_rolls_more_dice_and_keeps_the_two_highest() -> None:
    roll = roll_power(4, FixedRng(3, 11, 8), dice=3)

    assert roll.dice == (3, 11, 8)
    assert roll.total == 23


def test_the_odds_match_the_table_in_docs_06() -> None:
    odds = dict(outcome_odds(6))

    assert round(100 * odds[Outcome.CRITICAL_SUCCESS]) == 19
    assert sum(odds.values()) == pytest.approx(1)


def test_keeping_the_two_highest_of_three_dice_raises_the_odds() -> None:
    assert dict(sum_odds(3))[24] > dict(sum_odds(2))[24]
    assert sum(chance for _, chance in sum_odds(4)) == pytest.approx(1)


@pytest.mark.parametrize(
    ("power", "table"),
    [
        (0, {"critical_failure": 10, "failure": 35, "partial": 40, "success": 14}),
        (6, {"failure": 10, "partial": 35, "success": 35, "critical_success": 19}),
    ],
)
def test_the_chances_match_the_table_in_docs_06(power: int, table: dict[str, int]) -> None:
    counts = Counter(outcome_of(a + b + power) for a, b in product(range(1, 13), repeat=2))

    for outcome, percent in table.items():
        assert round(100 * counts[Outcome(outcome)] / 144) == percent


def test_item_boosts_add_only_when_the_action_works() -> None:
    assert final_power(Outcome.PARTIAL, 3, boosts=2) == 5
    assert final_power(Outcome.FAILURE, 0, boosts=2) == 0
    assert final_power(Outcome.CRITICAL_FAILURE, -4, boosts=2) == -4


def test_each_step_of_advantage_is_worth_two_up_to_the_cap() -> None:
    assert advantage_bonus(2, cap=6) == 4
    assert advantage_bonus(5, cap=6) == 6
    assert advantage_bonus(-4, cap=6) == -6


def test_size_steps_stay_outside_the_cap() -> None:
    assert advantage_bonus(3, cap=6, size_steps=1) == 8


def power(situation: str, conditions: list[Condition], **kwargs: object) -> int:
    return build_power(
        situation,  # type: ignore[arg-type]
        conditions=conditions,
        condition_defs=CONDITIONS,
        tag_defs=TAGS,
        **kwargs,  # type: ignore[arg-type]
    ).power


def test_a_condition_weighs_only_where_its_tags_say() -> None:
    arm = [Condition("cut_wound", 3, extra_tags=frozenset({"arm"}))]

    assert power("strike", arm) == -3
    assert power("talk", arm) == 0


def test_a_wound_without_a_place_only_fills_the_limit() -> None:
    assert power("strike", [Condition("cut_wound", 3)]) == 0


def test_every_negative_condition_that_weighs_is_counted() -> None:
    wounds = [
        Condition("cut_wound", 3, extra_tags=frozenset({"arm"})),
        Condition("cut_wound", 2, extra_tags=frozenset({"arm"})),
        Condition("scared", 1),
    ]

    assert power("strike", wounds) == -6


def test_positive_conditions_add_and_opposites_cancel_out() -> None:
    assert power("talk", [Condition("inspired", 2), Condition("brave", 3)]) == 5
    assert power("talk", [Condition("brave", 3), Condition("scared", 2)]) == 1
    assert power("shoot", [Condition("inspired", 2)]) == 0


def test_two_aspects_at_most() -> None:
    aspects = [Term("aspect", "fury", 4), Term("aspect", "swords", 3)]

    assert power("strike", [], aspects=aspects) == 7

    with pytest.raises(ValueError, match="dois Aspectos"):
        power("strike", [], aspects=[*aspects, Term("aspect", "command", 1)])


def test_every_flaw_that_fits_subtracts() -> None:
    flaws = [Term("flaw", "clumsy", 1), Term("flaw", "coward", 2)]

    result = build_power(
        "strike", conditions=[], condition_defs=CONDITIONS, tag_defs=TAGS, flaws=flaws
    )

    assert result.terms == (Term("flaw", "clumsy", -1), Term("flaw", "coward", -2))
    assert result.power == -3


def test_the_sum_lists_each_term_for_the_preview() -> None:
    result = build_power(
        "strike",
        aspects=[Term("aspect", "fury", 4)],
        conditions=[Condition("aiming", 2)],
        condition_defs=CONDITIONS,
        tag_defs=TAGS,
        others=[Term("item", "good_sword", 1)],
        advantage=2,
    )

    assert result.terms == (
        Term("aspect", "fury", 4),
        Term("condition", "aiming", 2),
        Term("item", "good_sword", 1),
        Term("advantage", "advantage", 2),
    )
    assert result.power == 9


@pytest.mark.parametrize(("face", "value"), [(1, -2), (2, -2), (3, 0), (4, 0), (5, 2), (6, 2)])
def test_each_luck_die_is_read_alone(face: int, value: int) -> None:
    assert luck_value(face) == value


def test_a_luck_roll_sums_the_three_dice() -> None:
    roll = roll_luck(FixedRng(1, 4, 6))

    assert roll.dice == (1, 4, 6)
    assert roll.points == 0


def test_the_luck_chances_match_the_table_in_docs_06() -> None:
    counts = Counter(sum(map(luck_value, dice)) for dice in product(range(1, 7), repeat=3))

    chances = {points: round(100 * n / 216) for points, n in counts.items()}

    assert chances == {-6: 4, -4: 11, -2: 22, 0: 26, 2: 22, 4: 11, 6: 4}
