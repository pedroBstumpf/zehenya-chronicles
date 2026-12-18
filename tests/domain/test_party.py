import math

import pytest
from movement_fakes import game_map, navigator, rules, upper

from zehenya.domain.exploration import Party
from zehenya.domain.maps import Place

DT = 1 / 60
LADDER = {
    "id": "l1",
    "kind": "ladder",
    "from": {"floor": 0, "at": [3, 10]},
    "to": {"floor": 1, "at": [3, 5]},
}


def run(party: Party, seconds: float, direction: tuple[float, float] = (0, 0), **kw: bool) -> list:
    events = []
    for _ in range(round(seconds / DT)):
        events += party.update(DT, direction, **kw)
    return events


def party_on(
    test_map_fields: dict | None = None, start: Place | None = None, ids: int = 3
) -> Party:
    test_map = game_map(**(test_map_fields or {}))
    start = start or Place(floor=0, at=(10, 15))
    return Party(navigator(test_map), rules(), [f"m{i}" for i in range(ids)], start)


def test_leader_walks_7_squares_per_second_and_runs_12_5() -> None:
    party = party_on(start=Place(floor=0, at=(2, 15)), ids=1)

    run(party, 1, (1, 0))
    assert party.leader.at[0] == pytest.approx(2 + 5.25, abs=0.01)
    run(party, 0.5, (-1, 0), running=True)
    assert party.leader.at[0] == pytest.approx(7.25 - 9.375 / 2, abs=0.01)


def test_diagonal_is_as_fast_as_straight() -> None:
    party = party_on(start=Place(floor=0, at=(2, 2)), ids=1)

    run(party, 1, (1, 1))

    assert math.dist(party.leader.at, (2, 2)) == pytest.approx(5.25, abs=0.01)


def test_click_walks_the_path_to_the_goal() -> None:
    party = party_on(ids=1)

    assert party.go_to(Place(floor=0, at=(16, 4)))
    run(party, 3)

    assert party.leader.at == pytest.approx((16, 4), abs=0.2)


def test_stop_ends_the_walk_of_the_click_where_the_leader_is() -> None:
    party = party_on(ids=1)
    party.go_to(Place(floor=0, at=(16, 4)))
    run(party, 0.5)
    assert party.walking

    party.stop()
    here = party.leader.at
    run(party, 1)

    assert not party.walking
    assert party.leader.at == here


def test_wasd_cancels_the_path_of_the_click() -> None:
    party = party_on(ids=1)
    party.go_to(Place(floor=0, at=(16, 4)))

    run(party, 0.5, (-1, 0))
    run(party, 2)

    assert party.leader.at[0] < 10


def test_followers_keep_their_distance_behind_the_leader() -> None:
    party = party_on(start=Place(floor=0, at=(2, 10)))

    run(party, 2, (1, 0))
    run(party, 1)

    leader, first, second = party.leader, *party.followers
    assert leader.at[0] > first.at[0] > second.at[0]
    assert leader.at[0] - first.at[0] == pytest.approx(1.6, abs=0.3)
    assert first.at[0] - second.at[0] == pytest.approx(1.6, abs=0.3)


def test_followers_go_around_the_wall_the_leader_went_around() -> None:
    walls = [{"id": "w1", "kind": "wall", "shape": "line", "points": [[10, 0], [10, 15]]}]
    ground = {"name_key": "map.test.ground", "base": {"texture": "textures/grass"}}
    party = party_on({"floors": [{**ground, "walls": walls}]}, start=Place(floor=0, at=(5, 5)))

    party.go_to(Place(floor=0, at=(15, 5)))
    run(party, 8)

    for follower in party.followers:
        assert follower.at[0] > 10  # passaram pelo vão, não atravessaram a parede
        assert math.dist(follower.at, party.leader.at) < 4


def test_walking_into_a_link_climbs_and_changes_floor_halfway() -> None:
    party = party_on(
        {"upper": [upper()], "links": [LADDER]}, start=Place(floor=0, at=(3, 13)), ids=1
    )

    run(party, 0.6, (0, -1))  # entra na ponta de baixo, em (3, 10)
    leader = party.leader
    assert leader.passage is not None
    floors = []
    while leader.passage is not None:
        party.update(DT)
        floors.append(leader.floor)
    assert floors[0] == 0 and floors[-1] == 1
    assert 0.3 < floors.index(1) / len(floors) < 0.7  # troca no meio
    assert leader.at == pytest.approx((3, 5))


def test_arriving_on_a_link_end_does_not_send_back() -> None:
    party = party_on(
        {"upper": [upper()], "links": [LADDER]}, start=Place(floor=0, at=(3, 13)), ids=1
    )
    run(party, 0.6, (0, -1))
    run(party, 6)

    run(party, 0.1, (1, 0))

    assert party.leader.floor == 1 and party.leader.passage is None


def test_followers_take_the_same_link() -> None:
    party = party_on(
        {"upper": [upper()], "links": [LADDER]}, start=Place(floor=0, at=(3, 15)), ids=2
    )

    run(party, 1.2, (0, -1))
    run(party, 6)
    run(party, 1.5, (1, 0))
    run(party, 6)

    assert party.followers[0].floor == 1


def test_click_on_another_floor_goes_by_the_link() -> None:
    party = party_on({"upper": [upper()], "links": [LADDER]}, ids=1)

    assert party.go_to(Place(floor=1, at=(15, 5)))
    run(party, 15)

    assert party.leader.floor == 1
    assert party.leader.at == pytest.approx((15, 5), abs=0.2)


def test_pushing_the_edge_offers_a_jump_and_never_falls_by_itself() -> None:
    party = party_on({"upper": [upper()]}, start=Place(floor=1, at=(10, 5)), ids=1)

    run(party, 0.3, (0, 1))
    assert party.jump_offer is None
    run(party, 0.5, (0, 1))
    assert party.jump_offer == (0, 1)
    assert party.leader.floor == 1

    run(party, 0.1, (1, 0))  # andou para o lado: a oferta some
    assert party.jump_offer is None


def test_jumping_falls_to_the_floor_below_with_a_threat_of_4() -> None:
    party = party_on({"upper": [upper()]}, start=Place(floor=1, at=(10, 5)), ids=1)
    run(party, 1, (0, 1))

    event = party.jump()

    assert event is not None and event.floors == 1 and event.threat == 4
    leader = party.leader
    assert leader.floor == 0 and leader.at[1] > 6
    assert leader.fall is not None
    run(party, 0.2, (1, 0))
    assert leader.at[0] == pytest.approx(10, abs=0.01)  # caindo, não anda
    run(party, 1)
    assert leader.fall is None


def test_followers_jump_after_the_leader() -> None:
    party = party_on({"upper": [upper()]}, start=Place(floor=1, at=(4, 5)), ids=2)
    run(party, 1, (1, 0))
    run(party, 1, (0, 1))

    party.jump()
    events = run(party, 4)

    assert [event.member for event in events] == ["m1"]
    assert party.followers[0].floor == 0


def test_declining_keeps_the_leader_on_the_edge() -> None:
    party = party_on({"upper": [upper()]}, start=Place(floor=1, at=(10, 5)), ids=1)
    run(party, 1, (0, 1))

    party.decline()

    assert party.jump_offer is None and party.jump() is None
    assert party.leader.floor == 1


def test_low_wall_is_crossed_at_half_speed() -> None:
    fence = [{"id": "w1", "kind": "low", "shape": "line", "points": [[6, 0], [6, 20]]}]
    ground = {"name_key": "map.test.ground", "base": {"texture": "textures/grass"}}
    party = party_on({"floors": [{**ground, "walls": fence}]}, start=Place(floor=0, at=(2, 10)))
    free = party_on(start=Place(floor=0, at=(2, 10)))

    run(party, 1.5, (1, 0))
    run(free, 1.5, (1, 0))

    assert 6 < party.leader.at[0] < free.leader.at[0] - 0.5


def test_selecting_another_member_makes_it_the_leader() -> None:
    party = party_on(start=Place(floor=0, at=(2, 10)))
    run(party, 2, (1, 0))
    run(party, 1)

    party.select("m2")
    run(party, 2, (0, 1))
    run(party, 2)

    assert party.leader.id == "m2"
    for follower in party.followers:
        assert math.dist(follower.at, party.leader.at) < 4


def test_saved_places_put_each_member_back_and_the_leader_leads() -> None:
    test_map = game_map()
    places = {"m1": Place(floor=0, at=(4, 4)), "m2": Place(floor=0, at=(12, 6))}
    party = Party(
        navigator(test_map), rules(), ["m0", "m1", "m2"], Place(floor=0, at=(10, 15)), places
    )
    party.select("m1")

    location = party.location("test")

    assert location.leader == "m1"
    assert [(s.id, s.place.at) for s in location.members] == [
        ("m0", (10, 15)),
        ("m1", (4, 4)),
        ("m2", (12, 6)),
    ]


def test_a_saved_place_out_of_reach_moves_to_the_nearest_free_spot() -> None:
    nav = navigator(game_map())
    blocked = Place(floor=0, at=(-5, 10))  # fora do mapa, como depois de o mapa encolher

    party = Party(nav, rules(), ["m0"], Place(floor=0, at=(10, 15)), {"m0": blocked})

    assert nav.is_free(0, party.leader.at)
    assert party.leader.at[0] > 0
