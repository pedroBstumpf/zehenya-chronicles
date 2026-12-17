import pytest

from zehenya.engine.tween import Tween, ease_in, ease_out


def test_tween_goes_from_start_to_end_with_time() -> None:
    tween = Tween(0, 10, 2)

    assert tween.value == 0 and not tween.done
    assert tween.update(1) == pytest.approx(5)
    assert tween.update(5) == pytest.approx(10)
    assert tween.done


def test_eases_change_the_way_not_the_ends() -> None:
    assert ease_in(0.5) < 0.5 < ease_out(0.5)
    for ease in (ease_in, ease_out):
        assert ease(0) == 0 and ease(1) == 1


def test_retarget_leaves_from_where_it_is_without_a_jump() -> None:
    tween = Tween(255, 40, 1)
    tween.update(0.5)
    middle = tween.value

    tween.retarget(255, 1)

    assert tween.value == pytest.approx(middle)
    assert tween.end == 255
    tween.update(1)
    assert tween.value == pytest.approx(255)


def test_zero_duration_starts_at_the_end() -> None:
    assert Tween(0, 1, 0).value == 1
