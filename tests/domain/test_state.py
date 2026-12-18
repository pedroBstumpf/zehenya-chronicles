from zehenya.domain.maps import Place
from zehenya.domain.state import GameState, Location, Spot


def test_state_goes_to_json_and_back() -> None:
    state = GameState(
        flags=frozenset({"sandbox.gate"}),
        location=Location(
            map="sandbox",
            leader="b",
            members=(
                Spot(id="a", place=Place(floor=0, at=(1.5, 2))),
                Spot(id="b", place=Place(floor=1, at=(3, 4))),
            ),
        ),
        explored={"sandbox": ("2x2:AAAA",)},
    )

    assert GameState.model_validate_json(state.model_dump_json()) == state


def test_a_new_game_has_no_location_and_nothing_explored() -> None:
    state = GameState()

    assert state.location is None
    assert state.explored == {}
