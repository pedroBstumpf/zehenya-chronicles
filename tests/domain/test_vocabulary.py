import pytest
from pydantic import TypeAdapter, ValidationError
from test_characters import content, hero

from zehenya.content.loader import ContentRepository
from zehenya.domain.state import GameState
from zehenya.domain.vocabulary import Effect, When, apply_effects, holds

WHEN = TypeAdapter(When)
EFFECTS = TypeAdapter(tuple[Effect, ...])

STATE = GameState(flags=frozenset({"met_baker"}))


def when(data: object) -> When:
    return WHEN.validate_python(data)


def test_has_flag_and_not_flag_read_the_flags() -> None:
    assert holds(when({"type": "has_flag", "flag": "met_baker"}), STATE)
    assert not holds(when({"type": "has_flag", "flag": "saw_wolf"}), STATE)
    assert holds(when({"type": "not_flag", "flag": "saw_wolf"}), STATE)
    assert not holds(when({"type": "not_flag", "flag": "met_baker"}), STATE)


def test_all_of_any_of_and_not_combine_other_conditions() -> None:
    met = {"type": "has_flag", "flag": "met_baker"}
    saw = {"type": "has_flag", "flag": "saw_wolf"}

    assert not holds(when({"type": "all_of", "conditions": [met, saw]}), STATE)
    assert holds(when({"type": "any_of", "conditions": [met, saw]}), STATE)
    assert holds(when({"type": "not", "condition": saw}), STATE)
    nested = {"type": "all_of", "conditions": [met, {"type": "not", "condition": saw}]}
    assert holds(when(nested), STATE)


def test_empty_all_of_holds_and_empty_any_of_does_not() -> None:
    assert holds(when({"type": "all_of", "conditions": []}), STATE)
    assert not holds(when({"type": "any_of", "conditions": []}), STATE)


def test_unknown_type_or_field_is_an_error() -> None:
    with pytest.raises(ValidationError):
        when({"type": "has_flagg", "flag": "met_baker"})
    with pytest.raises(ValidationError):
        when({"type": "has_flag", "flag": "met_baker", "extra": 1})


def test_effects_set_and_clear_flags_in_order_without_changing_the_old_state() -> None:
    effects = EFFECTS.validate_python(
        [
            {"type": "set_flag", "flag": "saw_wolf"},
            {"type": "clear_flag", "flag": "met_baker"},
            {"type": "set_flag", "flag": "met_baker"},
        ]
    )

    new = apply_effects(effects, STATE)

    assert new.flags == {"met_baker", "saw_wolf"}
    assert STATE.flags == {"met_baker"}


def test_clearing_a_missing_flag_changes_nothing() -> None:
    effects = EFFECTS.validate_python([{"type": "clear_flag", "flag": "saw_wolf"}])

    assert apply_effects(effects, STATE) == STATE


def party_state() -> tuple[GameState, ContentRepository]:
    return GameState(party=(hero(),)), content()


def test_has_background_looks_at_everyone_in_the_party() -> None:
    state, _ = party_state()
    owned = state.party[0].backgrounds[0].id

    assert holds(when({"type": "has_background", "background": owned}), state)
    assert not holds(when({"type": "has_background", "background": "nobody_has_it"}), state)


def test_give_item_puts_it_in_the_bag_of_the_first_of_the_party() -> None:
    state, repository = party_state()
    before = len(state.party[0].items)
    effects = EFFECTS.validate_python([{"type": "give_item", "item": "healer_kit"}])

    after = apply_effects(effects, state, items=repository.items)

    found = after.party[0].items[before:]
    assert [(c.item, c.uses, c.equipped) for c in found] == [("healer_kit", 5, False)]
    with pytest.raises(ValueError, match="Cartas de Item"):
        apply_effects(effects, state)
