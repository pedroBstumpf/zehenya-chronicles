import json

from zehenya.domain.rng import Rng


def test_the_same_seed_gives_the_same_rolls() -> None:
    first, second = Rng(42), Rng(42)

    assert [first.roll(2, 12) for _ in range(20)] == [second.roll(2, 12) for _ in range(20)]


def test_every_die_stays_between_one_and_its_sides() -> None:
    rng = Rng(7)

    faces = [face for _ in range(500) for face in rng.roll(3, 6)]

    assert set(faces) == {1, 2, 3, 4, 5, 6}


def test_roll_returns_one_face_per_die() -> None:
    assert len(Rng(1).roll(3, 6)) == 3


def test_a_restored_state_goes_on_with_the_same_rolls() -> None:
    rng = Rng(3)
    rng.roll(5, 12)
    saved = json.loads(json.dumps(rng.state()))

    restored = Rng.from_state(saved)

    assert [restored.roll(2, 12) for _ in range(20)] == [rng.roll(2, 12) for _ in range(20)]
