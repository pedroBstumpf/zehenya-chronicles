from typing import Any

import pytest
from pydantic import ValidationError
from test_vocabulary import party_state

from zehenya.domain.interaction import Interactions, Npc, Target, gone_flag
from zehenya.domain.maps import MapDef, Place, PropDef, Wall
from zehenya.domain.state import GameState

RADIUS = 0.7
REACH = 1.0
PROPS = {
    "chest": PropDef(
        id="chest",
        image="props/chest",
        used_image="props/chest_open",
        size=(1, 0.7),
        wall="window",
        use="open",
    ),
    "lever": PropDef(
        id="lever", image="props/lever", used_image="props/lever_on", size=(0.6, 0.6), use="toggle"
    ),
    "rock": PropDef(id="rock", image="props/rock", size=(1, 1), wall="wall"),
}


def game_map(**floor: Any) -> MapDef:
    """Térreo de 20 por 20 m: uma porta, um portão trancado que a alavanca abre, um baú."""
    walls = [
        {"id": "d1", "kind": "door", "shape": "line", "points": [[10, 5], [12, 5]]},
        {
            "id": "d2",
            "kind": "door",
            "shape": "line",
            "points": [[14, 5], [16, 5]],
            "locked": True,
            "flag": "test.p2",
        },
    ]
    props = [
        {"id": "p1", "prop": "chest", "at": [5, 10], "text_key": "test.chest_empty"},
        {"id": "p2", "prop": "lever", "at": [8, 10]},
        {"id": "p3", "prop": "rock", "at": [2, 2]},
    ]
    upper = {"name_key": "map.test.upper", "props": [{"id": "p9", "prop": "lever", "at": [5, 12]}]}
    base = {"name_key": "map.test.ground", "walls": walls, "props": props}
    return MapDef.model_validate(
        {"id": "test", "size": [20, 20], "floors": [{**base, **floor}, upper]}
    )


def interactions(test_map: MapDef | None = None, npcs: tuple[Npc, ...] = ()) -> Interactions:
    return Interactions(test_map or game_map(), PROPS, npcs, radius=RADIUS, reach=REACH)


def door(test_map: MapDef, wall_id: str) -> Wall:
    return next(w for f in test_map.floors for w in f.walls if w.id == wall_id)


def target(kind: str, id_: str, at: tuple[float, float], floor: int = 0) -> Target:
    return Target(kind=kind, id=id_, floor=floor, at=at)  # type: ignore[arg-type]


EMPTY = GameState()
D1 = target("door", "d1", (11, 5))
D2 = target("door", "d2", (15, 5))
CHEST = target("prop", "p1", (5, 10))
LEVER = target("prop", "p2", (8, 10))


def test_the_flag_turns_the_door_from_what_the_map_says() -> None:
    test_map = game_map()
    things = interactions(test_map)

    assert not things.is_open(door(test_map, "d1"), EMPTY)
    assert things.is_open(door(test_map, "d1"), GameState(flags=frozenset({"test.d1"})))

    open_door = {"id": "d1", "kind": "door", "shape": "line", "points": [[10, 5], [12, 5]]}
    opened = game_map(walls=[{**open_door, "open": True}])
    flagged = GameState(flags=frozenset({"test.d1"}))
    assert interactions(opened).is_open(door(opened, "d1"), EMPTY)
    assert not interactions(opened).is_open(door(opened, "d1"), flagged)


def test_using_a_door_opens_it_and_using_again_closes_it() -> None:
    things = interactions()

    opened = things.use(D1, EMPTY, [Place(floor=0, at=(11, 3))])
    assert opened.notice is None
    assert opened.state.flags == {"test.d1"}

    closed = things.use(D1, opened.state, [Place(floor=0, at=(11, 3))])
    assert closed.state == EMPTY


def test_the_live_map_has_the_doors_as_the_state_says() -> None:
    things = interactions()
    state = GameState(flags=frozenset({"test.d1"}))

    live = things.live_map(state)

    assert door(live, "d1").open
    assert not door(live, "d2").open
    assert things.live_map(EMPTY) == game_map()


def test_a_prop_destroyed_in_a_fight_leaves_the_live_map() -> None:
    things = interactions()
    state = GameState(flags=frozenset({gone_flag("test", "p3")}))

    live = things.live_map(state)

    assert [p.id for p in live.floors[0].props] == ["p1", "p2"]


def test_a_locked_door_does_not_open_by_hand_but_the_lever_with_its_flag_opens_it() -> None:
    things = interactions()
    test_map = game_map()

    by_hand = things.use(D2, EMPTY, [])
    assert by_hand.notice == "locked"
    assert by_hand.state == EMPTY

    pulled = things.use(LEVER, EMPTY, [])
    assert things.is_open(door(test_map, "d2"), pulled.state)
    assert things.is_used(test_map.floors[0].props[1], pulled.state)


def test_a_door_does_not_close_on_someone_in_the_doorway() -> None:
    things = interactions()
    state = GameState(flags=frozenset({"test.d1"}))

    blocked = things.use(D1, state, [Place(floor=0, at=(11, 5.3))])
    assert blocked.notice == "blocked"
    assert blocked.state == state

    upstairs = things.use(D1, state, [Place(floor=1, at=(11, 5.3))])
    assert upstairs.notice is None


def test_the_chest_opens_once_and_says_its_text() -> None:
    things = interactions()
    here = Place(floor=0, at=(5, 11.2))

    used = things.use(CHEST, EMPTY, [])

    assert used.text_key == "test.chest_empty"
    assert used.state.flags == {"test.p1"}
    assert things.used_props(used.state) == {"p1"}
    assert things.nearest(here, EMPTY) == CHEST
    assert things.nearest(here, used.state) is None


def test_a_chest_gives_what_it_holds_to_the_party_only_once() -> None:
    state, repository = party_state()
    chest = {"id": "p1", "prop": "chest", "at": [5, 10], "items": ["healing_potion"]}
    things = Interactions(
        game_map(props=[chest]), PROPS, radius=RADIUS, reach=REACH, items=repository.items
    )
    before = len(state.party[0].items)

    used = things.use(CHEST, state, [])
    again = things.use(CHEST, things.use(CHEST, used.state, []).state, [])

    assert used.found == ("healing_potion",)
    assert [c.item for c in used.state.party[0].items[before:]] == ["healing_potion"]
    assert again.found == () and len(again.state.party[0].items) == before + 1


def test_the_lever_goes_back_and_forth() -> None:
    things = interactions()

    on = things.use(LEVER, EMPTY, [])
    off = things.use(LEVER, on.state, [])

    assert on.state.flags == {"test.p2"}
    assert off.state == EMPTY


def test_nearest_is_the_closest_in_reach_on_the_same_floor() -> None:
    hermit = Npc(id="hermit", place=Place(floor=0, at=(7, 14)))
    things = interactions(npcs=(hermit,))

    assert things.nearest(Place(floor=0, at=(6.5, 11)), EMPTY) == CHEST
    assert things.nearest(Place(floor=0, at=(7.5, 11)), EMPTY) == LEVER
    assert things.nearest(Place(floor=0, at=(7, 15.5)), EMPTY) == target("npc", "hermit", (7, 14))
    assert things.nearest(Place(floor=0, at=(11, 3.5)), EMPTY) == D1
    assert things.nearest(Place(floor=0, at=(11, 2)), EMPTY) is None  # longe demais
    assert things.nearest(Place(floor=1, at=(5, 11)), EMPTY) == target("prop", "p9", (5, 12), 1)


def test_the_verb_says_what_using_does_now() -> None:
    things = interactions(npcs=(Npc(id="hermit", place=Place(floor=0, at=(7, 14))),))
    opened = GameState(flags=frozenset({"test.d1"}))

    assert things.verb(D1, EMPTY) == "door_open"
    assert things.verb(D1, opened) == "door_close"
    assert things.verb(CHEST, EMPTY) == "open"
    assert things.verb(LEVER, EMPTY) == "toggle"
    assert things.verb(target("npc", "hermit", (7, 14)), EMPTY) == "talk"


def test_a_rock_without_use_is_not_a_target() -> None:
    assert interactions().nearest(Place(floor=0, at=(2, 3.5)), EMPTY) is None


def test_a_click_finds_the_door_line_the_prop_box_and_the_npc() -> None:
    hermit = Npc(id="hermit", place=Place(floor=0, at=(7, 14)))
    things = interactions(npcs=(hermit,))

    assert things.at_point(0, (11.5, 5.2), EMPTY) == D1
    assert things.at_point(0, (5.4, 10.2), EMPTY) == CHEST
    assert things.at_point(0, (7.3, 14.3), EMPTY) == target("npc", "hermit", (7, 14))
    assert things.at_point(0, (11.5, 7), EMPTY) is None
    assert things.at_point(1, (5.4, 10.2), EMPTY) is None


def test_the_approach_to_a_door_is_on_the_side_of_who_comes() -> None:
    things = interactions()

    north = things.approach(D1, (11, 1))
    south = things.approach(D1, (11, 9))

    assert north[1] < 5 < south[1]
    assert north[0] == pytest.approx(11)


def test_only_a_door_opens_locks_or_has_a_flag() -> None:
    with pytest.raises(ValidationError):
        Wall(id="w1", kind="wall", shape="line", points=((0, 0), (1, 0)), locked=True)
    with pytest.raises(ValidationError):
        PropDef(id="x", image="props/x", size=(1, 1), used_image="props/x_on")
