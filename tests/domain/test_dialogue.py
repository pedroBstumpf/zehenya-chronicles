from typing import Any

import pytest
from pydantic import ValidationError

from zehenya.domain.dialogue import Conversation, DialogueDef, Shown, problems
from zehenya.domain.maps import MapDef
from zehenya.domain.npcs import NpcDef, standing_place
from zehenya.domain.state import GameState

OPENED = {"type": "has_flag", "flag": "chest_open"}


def dialogue(**changes: Any) -> DialogueDef:
    """Olá → (portão | baú vazio, só com o baú aberto | tchau); portão → tchau."""
    data: dict[str, Any] = {
        "id": "hermit",
        "start": "hello",
        "nodes": [
            {
                "id": "hello",
                "lines": [
                    {"text_key": "hermit.hello_after", "when": [OPENED]},
                    {"text_key": "hermit.hello"},
                ],
                "choices": [
                    {"text_key": "hermit.ask_gate", "next": "gate"},
                    {
                        "text_key": "hermit.tell_empty",
                        "when": [OPENED],
                        "unavailable_key": "hermit.open_first",
                        "effects": [{"type": "set_flag", "flag": "told_hermit"}],
                    },
                    {"text_key": "hermit.secret", "when": [{"type": "has_flag", "flag": "x"}]},
                    {"text_key": "hermit.bye", "effects": [{"type": "set_flag", "flag": "met"}]},
                ],
            },
            {"id": "gate", "lines": [{"text_key": "hermit.gate"}]},
        ],
    }
    data.update(changes)
    return DialogueDef.model_validate(data)


EMPTY = GameState()
WITH_CHEST = GameState(flags=frozenset({"chest_open"}))


def test_the_line_is_the_first_whose_conditions_hold() -> None:
    talk = Conversation(dialogue())

    assert talk.line(EMPTY) == "hermit.hello"
    assert talk.line(WITH_CHEST) == "hermit.hello_after"


def test_a_choice_that_teaches_shows_unavailable_and_the_others_hide() -> None:
    talk = Conversation(dialogue())

    assert talk.choices(EMPTY) == [
        Shown(0, "hermit.ask_gate"),
        Shown(1, "hermit.tell_empty", "hermit.open_first"),
        Shown(3, "hermit.bye"),
    ]
    assert talk.choices(WITH_CHEST)[1] == Shown(1, "hermit.tell_empty")


def test_choosing_applies_the_effects_and_goes_to_the_next_node() -> None:
    talk = Conversation(dialogue())

    state = talk.choose(0, EMPTY)
    assert talk.node == "gate"
    assert talk.choices(state) == []
    assert state == EMPTY

    talk.end()
    assert talk.over


def test_a_choice_without_next_ends_the_conversation() -> None:
    talk = Conversation(dialogue())

    state = talk.choose(3, EMPTY)

    assert talk.over
    assert state.flags == {"met"}


def test_an_unavailable_choice_changes_nothing() -> None:
    talk = Conversation(dialogue())

    assert talk.choose(1, EMPTY) == EMPTY
    assert talk.node == "hello"


def test_start_and_next_must_exist_and_the_last_line_has_no_condition() -> None:
    with pytest.raises(ValidationError, match="'nowhere'"):
        dialogue(start="nowhere")
    with pytest.raises(ValidationError, match="'gone'"):
        dialogue(
            nodes=[
                {
                    "id": "hello",
                    "lines": [{"text_key": "a"}],
                    "choices": [{"text_key": "b", "next": "gone"}],
                }
            ]
        )
    with pytest.raises(ValidationError, match="última fala"):
        dialogue(nodes=[{"id": "hello", "lines": [{"text_key": "a", "when": [OPENED]}]}])
    with pytest.raises(ValidationError, match="repetido"):
        dialogue(nodes=[{"id": "hello", "lines": [{"text_key": "a"}]}] * 2)


def test_a_node_has_up_to_four_choices() -> None:
    choice = {"text_key": "b"}
    with pytest.raises(ValidationError):
        dialogue(nodes=[{"id": "hello", "lines": [{"text_key": "a"}], "choices": [choice] * 5}])


def test_problems_find_nodes_out_of_reach_or_without_an_exit() -> None:
    loop = [{"text_key": "again", "next": "loop"}]
    broken = dialogue(
        nodes=[
            {
                "id": "hello",
                "lines": [{"text_key": "a"}],
                "choices": [{"text_key": "b", "next": "loop"}],
            },
            {"id": "loop", "lines": [{"text_key": "c"}], "choices": loop},
            {"id": "lost", "lines": [{"text_key": "d"}]},
        ]
    )

    assert problems(broken) == [
        "o nó 'hello' não chega a um fim",
        "o nó 'loop' não chega a um fim",
        "o nó 'lost' não se alcança do começo",
    ]
    assert problems(dialogue()) == []


def npc(**changes: Any) -> NpcDef:
    data = {
        "id": "hermit",
        "name_key": "npc.hermit.name",
        "portrait": "portraits/npc/hermit",
        "home_map": "test",
        "points": {"work": "work_1"},
        "dialogue": "hermit",
    }
    return NpcDef.model_validate({**data, **changes})


def test_a_resident_stands_at_the_work_point_until_the_routine() -> None:
    test_map = MapDef.model_validate(
        {
            "id": "test",
            "size": [20, 20],
            "floors": [
                {"name_key": "a"},
                {"name_key": "b", "points": [{"id": "work_1", "kind": "work", "at": [4, 6]}]},
            ],
        }
    )

    place = standing_place(npc(), test_map)

    assert place is not None
    assert (place.floor, place.at) == (1, (4, 6))
    assert standing_place(npc(points={"work": "work_9"}), test_map) is None


def test_a_resident_needs_a_work_point() -> None:
    with pytest.raises(ValidationError, match="work"):
        npc(points={"bed": "bed_1"})
