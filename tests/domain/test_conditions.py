import pytest
from fakes import CONDITIONS

from zehenya.domain.conditions import (
    afflict,
    end_period,
    end_round,
    end_scene,
    limit_bar,
    rest,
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


def test_no_power_applies_nothing() -> None:
    assert afflict((), "cut_wound", 0, CONDITIONS) == ()


def test_the_place_of_the_wound_rides_along() -> None:
    (cut,) = afflict((), "cut_wound", 2, CONDITIONS, extra_tags=frozenset({"arm"}))

    assert cut.extra_tags == {"arm"}


def test_treating_removes_one_level_per_point() -> None:
    wounds = (Condition("cut_wound", 3), Condition("scared", 2, rounds_left=2))

    assert treat(wounds, 0, 2) == (
        Condition("cut_wound", 1),
        Condition("scared", 2, rounds_left=2),
    )
    assert treat(wounds, 0, 5) == (Condition("scared", 2, rounds_left=2),)


def test_a_round_condition_lasts_as_many_rounds_as_its_level() -> None:
    conditions = afflict((), "scared", 2, CONDITIONS)

    conditions = end_round(conditions, CONDITIONS)
    assert conditions == (Condition("scared", 2, rounds_left=1),)

    assert end_round(conditions, CONDITIONS) == ()


def test_a_growing_condition_worsens_on_its_own_clock() -> None:
    conditions = afflict(afflict((), "burning", 2, CONDITIONS), "poisoned", 1, CONDITIONS)

    after_round = end_round(conditions, CONDITIONS)
    assert after_round == (Condition("burning", 4), Condition("poisoned", 1))

    assert end_period(after_round, CONDITIONS) == (
        Condition("burning", 4),
        Condition("poisoned", 2),
    )


def test_the_end_of_the_scene_and_rest_clear_what_they_should() -> None:
    conditions = (
        Condition("scared", 3, rounds_left=3),
        Condition("brave", 2),
        Condition("tired", 2),
        Condition("cut_wound", 4),
        Condition("burning", 2),
    )

    assert end_scene(conditions, CONDITIONS) == (
        Condition("tired", 2),
        Condition("cut_wound", 4),
        Condition("burning", 2),
    )
    assert rest(conditions, CONDITIONS) == (Condition("cut_wound", 4), Condition("burning", 2))


def test_the_bar_shows_what_is_left_of_the_limit() -> None:
    conditions = (Condition("cut_wound", 5), Condition("tired", 3), Condition("scared", 2))

    body = limit_bar("body", 12, conditions, CONDITIONS)

    assert (body.cap, body.used, body.remaining, body.reached) == (12, 8, 4, False)
    assert limit_bar("mind", 12, conditions, CONDITIONS).remaining == 10


def test_a_positive_condition_tied_to_a_limit_raises_its_cap() -> None:
    conditions = (Condition("blessed", 2), Condition("cursed", 5))

    spirit = limit_bar("spirit", 12, conditions, CONDITIONS)

    assert (spirit.cap, spirit.remaining) == (14, 9)


def test_reaching_zero_is_reaching_the_limit() -> None:
    bar = limit_bar("body", 12, (Condition("cut_wound", 9), Condition("cut_wound", 5)), CONDITIONS)

    assert (bar.remaining, bar.reached) == (0, True)
