from typing import Any

import pytest
from fakes import FixedRng
from pydantic import ValidationError

from zehenya.domain.magic import (
    FormDef,
    Infliction,
    MagicRules,
    action_tags,
    cast,
    inflictions,
    max_power,
)
from zehenya.domain.rolls import Outcome

RULES = MagicRules(roll_bonus=2, zone_rounds=2)


def method(reach: str = "touch", split: Any = (("burn", 1.0),), **extra: Any) -> dict[str, Any]:
    data: dict[str, Any] = {
        "text_key": "form.test.text",
        "reach": reach,
        "split": [
            {"condition": c, "share": s, **({"carries_tags": True} if c == "imbued" else {})}
            for c, s in split
        ],
    }
    if reach == "ranged":
        data.update(range=12, area=2)
    data.update(extra)
    return data


def form(id_: str, grade: int = 1, school: str = "elementalism", **fields: Any) -> FormDef:
    data: dict[str, Any] = {
        "id": id_,
        "school": school,
        "grade": grade,
        "name_key": f"form.{id_}.name",
    }
    data.update(fields)
    return FormDef.model_validate(data)


FIRE = form(
    "fire",
    tags=["fire"],
    methods={
        "en": method("self", (("imbued", 1.0),), extra_action=True),
        "po": method("ranged", (("burn", 1.0),)),
        "in": method("touch", (("burning", 1.0),)),
    },
)
LIGHTNING = form(
    "lightning",
    tags=["lightning"],
    methods={"in": method("touch", (("stunned", 0.5), ("burn", 0.5)))},
)
EARTH = form("earth", tags=["earth"], methods={"po": method("ranged", tags=["impact"])})


def test_success_turns_the_chosen_power_into_effect() -> None:
    result = cast(4, 5, 0, FixedRng(7, 6), RULES)

    assert (result.total, result.outcome) == (19, Outcome.SUCCESS)
    assert (result.power, result.cost) == (4, 4)


def test_critical_doubles_without_extra_cost() -> None:
    result = cast(4, 5, 0, FixedRng(12, 10), RULES)

    assert (result.outcome, result.power, result.cost) == (Outcome.CRITICAL_SUCCESS, 8, 4)


def test_partial_rounds_half_up() -> None:
    result = cast(5, 5, 0, FixedRng(5, 5), RULES)

    assert (result.total, result.outcome, result.power) == (17, Outcome.PARTIAL, 3)


def test_failure_still_costs() -> None:
    result = cast(4, 5, 0, FixedRng(3, 3), RULES)

    assert (result.total, result.outcome) == (12, Outcome.FAILURE)
    assert (result.power, result.cost) == (0, 4)


def test_critical_failure_backfires_at_the_chosen_power() -> None:
    result = cast(3, 5, -3, FixedRng(1, 1), RULES)

    assert (result.total, result.outcome) == (4, Outcome.CRITICAL_FAILURE)
    assert (result.power, result.cost) == (-3, 3)


def test_no_floor_of_two_in_magic() -> None:
    result = cast(1, 5, 0, FixedRng(10, 9), RULES)

    assert (result.outcome, result.power) == (Outcome.SUCCESS, 1)


def test_modifiers_change_the_roll_not_the_cost() -> None:
    plain = cast(2, 5, 0, FixedRng(6, 6), RULES)
    helped = cast(2, 5, 4, FixedRng(6, 6), RULES)

    assert helped.total == plain.total + 4
    assert helped.cost == plain.cost == 2


def test_boosts_add_up_to_the_chosen_power() -> None:
    success = cast(2, 5, 0, FixedRng(10, 9), RULES, boosts=5)
    failure = cast(2, 5, 0, FixedRng(3, 3), RULES, boosts=5)

    assert (success.outcome, success.power) == (Outcome.SUCCESS, 4)
    assert (failure.outcome, failure.power) == (Outcome.FAILURE, 0)


@pytest.mark.parametrize("chosen", [0, -1, 6])
def test_chosen_power_must_be_between_one_and_the_cap(chosen: int) -> None:
    with pytest.raises(ValueError, match="Poder"):
        cast(chosen, 5, 0, FixedRng(6, 6), RULES)


def test_max_power_adds_school_and_helper() -> None:
    assert max_power(3, 2) == 5
    assert max_power(3) == 3


def test_inflictions_follow_the_split() -> None:
    assert inflictions(LIGHTNING, "in", 5) == (
        Infliction("stunned", 3, frozenset()),
        Infliction("burn", 2, frozenset()),
    )


def test_inflictions_leave_out_zero_levels() -> None:
    assert inflictions(LIGHTNING, "in", 1) == (Infliction("stunned", 1, frozenset()),)


def test_carried_tags_go_with_the_condition() -> None:
    assert inflictions(FIRE, "en", 3) == (Infliction("imbued", 3, frozenset({"fire"})),)


def test_action_tags_join_form_and_method() -> None:
    assert action_tags(EARTH, "po") == frozenset({"earth", "impact"})


def test_a_form_without_methods_is_not_available() -> None:
    assert form("memory", 5, "illusion").available is False
    assert FIRE.available is True


def test_ranged_needs_a_range() -> None:
    with pytest.raises(ValidationError, match="range"):
        form("bad", methods={"po": method("ranged", range=0)})


def test_touch_has_no_range() -> None:
    with pytest.raises(ValidationError, match="range"):
        form("bad", methods={"in": method("touch", range=3)})


def test_the_split_must_add_up_to_one() -> None:
    with pytest.raises(ValidationError, match="split"):
        form("bad", methods={"in": method("touch", (("burn", 0.5), ("stunned", 0.4)))})


def test_grade_goes_from_one_to_six() -> None:
    with pytest.raises(ValidationError):
        form("bad", 7)


def test_unknown_method_is_rejected() -> None:
    with pytest.raises(ValidationError):
        form("bad", methods={"as": method()})
