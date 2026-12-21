from typing import Any

import pytest
from fakes import CONDITIONS
from pydantic import ValidationError

from zehenya.domain.combinations import Combination, react
from zehenya.domain.labels import Condition


def combo(
    id_: str, incoming: str, present: str | None, *effects: dict[str, Any], **extra: Any
) -> Combination:
    data: dict[str, Any] = {
        "id": id_,
        "incoming": incoming,
        "present": present,
        "effects": effects,
        "reason_key": f"combination.{id_}",
    }
    data.update(extra)
    return Combination.model_validate(data)


def apply(condition: str, level: int | str) -> dict[str, Any]:
    return {"type": "apply_condition", "condition": condition, "level": level}


def remove(condition: str) -> dict[str, Any]:
    return {"type": "remove_condition", "condition": condition}


ADD_LEVEL = {"type": "add_present_level"}

# As linhas da tabela do docs/06 §1 que não dependem do mapa.
TABLE = [
    combo("fire_ignites_flammable", "fire", "flammable", apply("burning", 2), spreads=True),
    combo("fire_melts_frozen", "fire", "frozen", remove("frozen"), apply("wet", 2)),
    combo("water_puts_out_burning", "water", "burning", remove("burning"), priority=-1),
    combo("water_wets_anyone", "water", None, apply("wet", 2)),
    combo("lightning_on_wet", "lightning", "wet", ADD_LEVEL),
    combo("ice_freezes_wet", "ice", "wet", apply("frozen", "present")),
    combo("impact_shatters_frozen", "impact", "frozen", ADD_LEVEL, remove("frozen")),
    combo("light_burns_corrupted", "light", "corrupted", {"type": "advantage", "steps": 1}),
    combo("lightning_through_metal", "lightning", "metallic", {"type": "ignore_armor"}),
    combo("slash_dulls_on_stone", "slash", "stone", {"type": "invert_item"}),
]


def hit(incoming: set[str], tags: set[str] = frozenset(), conditions=(), table=TABLE):  # type: ignore[no-untyped-def]
    return react(incoming, tags, conditions, table, CONDITIONS)


def test_fire_on_something_flammable_sets_it_burning() -> None:
    result = hit({"fire", "strike"}, {"flammable", "organic"})

    assert result.fired == ("fire_ignites_flammable",)
    assert result.conditions == (Condition("burning", 2),)


def test_nothing_happens_without_a_match() -> None:
    result = hit({"fire"}, {"stone"})

    assert (result.fired, result.conditions, result.power_bonus) == ((), (), 0)


def test_combinations_run_by_priority_then_id() -> None:
    result = hit({"water"}, conditions=(Condition("burning", 4),))

    assert result.fired == ("water_puts_out_burning", "water_wets_anyone")
    assert result.conditions == (Condition("wet", 2),)


def test_lightning_adds_the_level_of_wet() -> None:
    result = hit({"lightning"}, conditions=(Condition("wet", 3),))

    assert result.power_bonus == 3


def test_ice_freezes_at_the_level_of_wet() -> None:
    result = hit({"ice"}, conditions=(Condition("wet", 3),))

    assert result.conditions == (Condition("wet", 3), Condition("frozen", 3))


def test_impact_adds_frozen_and_breaks_it() -> None:
    result = hit({"impact"}, conditions=(Condition("frozen", 2),))

    assert (result.power_bonus, result.conditions) == (2, ())


def test_fire_melts_frozen_into_wet() -> None:
    result = hit({"fire"}, conditions=(Condition("frozen", 2),))

    assert result.conditions == (Condition("wet", 2),)


def test_light_against_the_corrupted_is_an_advantage() -> None:
    assert hit({"light"}, {"corrupted"}).advantage_steps == 1


def test_lightning_through_metal_ignores_armor() -> None:
    assert hit({"lightning"}, {"metallic"}).ignore_armor is True


def test_slash_on_stone_inverts_the_item() -> None:
    assert hit({"slash"}, {"stone"}).item_inverted is True


def test_armor_and_item_stay_as_they_are_without_a_match() -> None:
    result = hit({"fire"}, {"metallic", "stone"})

    assert (result.ignore_armor, result.item_inverted) == (False, False)


def test_tags_made_now_do_not_trigger_another_combination() -> None:
    # Gelo cria Congelado; o impacto da mesma ação não o quebra.
    result = hit({"ice", "impact"}, conditions=(Condition("wet", 2),))

    assert result.fired == ("ice_freezes_wet",)


def test_tags_made_by_a_spreading_combination_do_trigger() -> None:
    table = [
        *TABLE,
        combo("fire_feeds_burning", "fire", "burning", {"type": "advantage", "steps": 1}),
    ]

    result = hit({"fire"}, {"flammable"}, table=table)

    assert result.fired == ("fire_ignites_flammable", "fire_feeds_burning")
    assert result.advantage_steps == 1


def test_each_combination_fires_once_per_target() -> None:
    loop = combo("burning_feeds_itself", "fire", "burning", apply("burning", 1), spreads=True)

    result = hit({"fire"}, conditions=(Condition("burning", 2),), table=[loop])

    assert result.fired == ("burning_feeds_itself",)
    assert result.conditions == (Condition("burning", 2), Condition("burning", 1))


def test_lightning_on_wet_says_how_far_and_how_strong_it_jumps() -> None:
    jump = {"type": "jump", "squares": 4, "scale": 0.5}
    table = [combo("lightning_on_wet", "lightning", "wet", ADD_LEVEL, jump)]

    result = hit({"lightning"}, conditions=(Condition("wet", 2),), table=table)

    assert result.jump is not None
    assert (result.jump.squares, result.jump.scale, result.jump.tag) == (4, 0.5, "wet")
    assert hit({"lightning"}, table=table).jump is None


def test_fire_on_something_explosive_bursts() -> None:
    burst = {"type": "burst", "area": 2, "power": 6, "tags": ["fire"], "condition": "burn"}
    table = [combo("fire_detonates_explosive", "fire", "explosive", burst)]

    result = hit({"fire"}, {"explosive", "flammable"}, table=table)

    assert result.burst is not None
    assert (result.burst.area, result.burst.power, result.burst.tags) == (2, 6, ("fire",))


def test_jumping_needs_a_present_tag() -> None:
    with pytest.raises(ValidationError, match="present"):
        combo("bad", "lightning", None, {"type": "jump", "squares": 4, "scale": 0.5})


def test_unknown_fields_are_rejected() -> None:
    with pytest.raises(ValidationError):
        combo("typo", "fire", "flammable", apply("burning", 2), prority=3)


def test_the_present_level_needs_a_present_tag() -> None:
    with pytest.raises(ValidationError, match="present"):
        combo("bad", "ice", None, apply("frozen", "present"))
