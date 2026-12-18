from zehenya.domain.aspects import Aspect, best_aspects
from zehenya.domain.rolls import Term

SWORDSMAN = Aspect("swordsman", 3, frozenset({"strike"}), needs=frozenset({"sword"}))
ANGRY = Aspect("angry", 2, frozenset({"strike", "talk"}))
COMMANDER = Aspect("commander", 4, frozenset({"talk"}))
GIANT = Aspect("giant", 6, frozenset({"strike"}))
BRUTE = Aspect("brute", 6, frozenset({"strike"}))
ASPECTS = (SWORDSMAN, ANGRY, COMMANDER)


def test_the_pair_that_adds_the_most_in_the_situation() -> None:
    assert best_aspects(ASPECTS, "strike", {"sword"}) == (
        Term("aspect", "swordsman", 3),
        Term("aspect", "angry", 2),
    )


def test_an_aspect_with_a_filter_needs_the_tag_of_the_action() -> None:
    assert best_aspects(ASPECTS, "strike", {"axe"}) == (Term("aspect", "angry", 2),)


def test_two_aspects_add_at_most_twelve() -> None:
    terms = best_aspects((GIANT, BRUTE, ANGRY), "strike")

    assert sum(term.value for term in terms) == 12


def test_the_boss_rolls_with_one_aspect_up_to_six() -> None:
    big = Aspect("horns", 8, frozenset({"strike"}))

    assert best_aspects((big, ANGRY), "strike", count=1, cap=6) == (Term("aspect", "horns", 6),)


def test_the_player_can_swap_the_pair() -> None:
    chosen = best_aspects(ASPECTS, "strike", {"sword"}, chosen=["angry"])

    assert chosen == (Term("aspect", "angry", 2),)
