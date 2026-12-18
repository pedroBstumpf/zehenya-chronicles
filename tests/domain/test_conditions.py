import pytest
from fakes import CONDITIONS

from zehenya.domain.conditions import (
    MAX_LEVEL,
    afflict,
    end_period,
    end_round,
    limit_bar,
    split_power,
    treat,
)
from zehenya.domain.labels import Condition


@pytest.mark.parametrize(
    ("power", "shares", "levels"),
    [
        (4, [1.0], [4]),
        (5, [0.5, 0.5], [3, 2]),
        (5, [0.5, 0.25, 0.25], [3, 1, 1]),
        (0, [0.5, 0.5], [0, 0]),
    ],
)
def test_the_default_split_hands_out_every_point(
    power: int, shares: list[float], levels: list[int]
) -> None:
    assert split_power(power, shares) == levels


def test_each_point_of_power_becomes_one_level() -> None:
    assert afflict((), "cut_wound", 3, CONDITIONS) == (Condition("cut_wound", 3),)


def test_a_repeated_condition_is_a_second_one() -> None:
    first = afflict((), "cut_wound", 3, CONDITIONS)

    assert afflict(first, "cut_wound", 2, CONDITIONS) == (
        Condition("cut_wound", 3),
        Condition("cut_wound", 2),
    )


def test_a_condition_never_goes_above_level_twelve() -> None:
    assert MAX_LEVEL == 12
    assert afflict((), "cut_wound", 15, CONDITIONS) == (Condition("cut_wound", 12),)


def test_no_power_applies_nothing() -> None:
    assert afflict((), "cut_wound", 0, CONDITIONS) == ()


def test_the_place_of_the_wound_rides_along() -> None:
    (cut,) = afflict((), "cut_wound", 2, CONDITIONS, extra_tags=frozenset({"arm"}))

    assert cut.extra_tags == {"arm"}


def test_a_positive_condition_received_again_keeps_the_highest_level() -> None:
    present = (Condition("brave", 3),)

    assert afflict(present, "brave", 2, CONDITIONS) == (Condition("brave", 3),)
    assert afflict(present, "brave", 5, CONDITIONS) == (Condition("brave", 5),)


def test_opposite_conditions_consume_each_other_on_arrival() -> None:
    # Corajoso 3 e Amedrontado 2 viram Corajoso 1, e o contrário (docs/09).
    assert afflict((Condition("brave", 3),), "scared", 2, CONDITIONS) == (Condition("brave", 1),)
    assert afflict((Condition("scared", 3),), "brave", 2, CONDITIONS) == (Condition("scared", 1),)


def test_equal_opposites_leave_nothing() -> None:
    assert afflict((Condition("brave", 2),), "scared", 2, CONDITIONS) == ()


def test_an_arrival_consumes_every_opposite_it_can() -> None:
    present = (Condition("brave", 1), Condition("cut_wound", 2), Condition("brave", 2))
    assert afflict(present, "scared", 4, CONDITIONS) == (
        Condition("cut_wound", 2),
        Condition("scared", 1),
    )


def test_treating_removes_one_level_per_point() -> None:
    wounds = (Condition("cut_wound", 3), Condition("scared", 2))

    assert treat(wounds, 0, 2) == (Condition("cut_wound", 1), Condition("scared", 2))
    assert treat(wounds, 0, 5) == (Condition("scared", 2),)


def test_a_fading_condition_loses_one_level_per_round_until_it_is_gone() -> None:
    conditions = (Condition("scared", 2), Condition("brave", 1))

    conditions = end_round(conditions, CONDITIONS)
    assert conditions == (Condition("scared", 1),)

    assert end_round(conditions, CONDITIONS) == ()


def test_out_of_combat_each_period_counts_as_a_round() -> None:
    conditions = (Condition("tired", 3), Condition("inspired", 1))

    assert end_period(conditions, CONDITIONS) == (Condition("tired", 2),)


def test_wounds_and_curses_wait_for_treatment() -> None:
    conditions = (Condition("cut_wound", 4), Condition("cursed", 2))

    assert end_round(conditions, CONDITIONS) == conditions
    assert end_period(conditions, CONDITIONS) == conditions


def test_a_growing_condition_worsens_on_its_own_clock() -> None:
    conditions = afflict(afflict((), "burning", 2, CONDITIONS), "poisoned", 1, CONDITIONS)

    after_round = end_round(conditions, CONDITIONS)
    assert after_round == (Condition("burning", 4), Condition("poisoned", 1))

    assert end_period(after_round, CONDITIONS) == (
        Condition("burning", 4),
        Condition("poisoned", 2),
    )


def test_a_growing_condition_stops_at_level_twelve() -> None:
    assert end_round((Condition("burning", 11),), CONDITIONS) == (Condition("burning", 12),)


def test_the_bar_shows_what_is_left_of_the_limit() -> None:
    conditions = (Condition("cut_wound", 5), Condition("tired", 3), Condition("scared", 2))

    body = limit_bar("body", 12, conditions, CONDITIONS)

    assert (body.cap, body.used, body.remaining, body.reached) == (12, 8, 4, False)
    assert limit_bar("mind", 12, conditions, CONDITIONS).remaining == 10


def test_a_positive_condition_tied_to_a_limit_raises_its_cap() -> None:
    conditions = (Condition("blessed", 2), Condition("cursed", 5))

    spirit = limit_bar("spirit", 12, conditions, CONDITIONS)

    assert (spirit.cap, spirit.remaining) == (14, 9)


def test_only_the_highest_positive_condition_raises_the_cap() -> None:
    conditions = (Condition("blessed", 2), Condition("hopeful", 3), Condition("blessed", 1))

    assert limit_bar("spirit", 12, conditions, CONDITIONS).cap == 15


def test_wet_and_frozen_are_of_the_body_but_stay_off_its_bar() -> None:
    conditions = (Condition("wet", 3), Condition("frozen", 2), Condition("cut_wound", 4))

    body = limit_bar("body", 12, conditions, CONDITIONS)

    assert (body.cap, body.used) == (12, 4)
    assert CONDITIONS["wet"].limit == CONDITIONS["frozen"].limit == "body"


def test_reaching_zero_is_reaching_the_limit() -> None:
    bar = limit_bar("body", 12, (Condition("cut_wound", 9), Condition("cut_wound", 5)), CONDITIONS)

    assert (bar.remaining, bar.reached) == (0, True)
