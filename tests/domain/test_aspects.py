from zehenya.domain.aspects import Aspect, Context, Support, best_aspects, pick_aspects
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


# --- Filtros dos Aspectos de data/aspects/ (docs/07, "Aspecto") ------------------------


def test_a_support_filters_by_the_weapon_in_hand() -> None:
    swordsman = Aspect("s", 3, filtered=(Support(situation="strike", weapons=("sword",)),))

    assert swordsman.fits("strike", Context(weapon="sword"))
    assert not swordsman.fits("strike", Context(weapon="spear"))
    assert not swordsman.fits("block", Context(weapon="sword"))


def test_a_support_filters_by_gear_target_and_ground() -> None:
    shield = Support(situation="block", worn=("shield",))
    beasts = Support(situation="talk", targets=("beast",))
    forest = Support(situation="hide", places=("forest",))

    assert shield.fits("block", Context(worn=frozenset({"shield", "armor"})))
    assert not shield.fits("block", Context(worn=frozenset({"armor"})))
    assert beasts.fits("talk", Context(target=frozenset({"beast"})))
    assert not beasts.fits("talk", Context(target=frozenset({"person"})))
    assert forest.fits("hide", Context(place=frozenset({"forest", "water"})))
    assert not forest.fits("hide", Context())


def test_a_support_filters_by_any_of_the_tags_and_by_the_magic() -> None:
    rooter = Support(situation="magic", tags=("earth", "plant"))
    shapeshifter = Support(situation="magic", method="en")
    devout = Support(situation="magic", school="thaumaturgy")

    assert rooter.fits("magic", Context(tags=frozenset({"plant"})))
    assert not rooter.fits("magic", Context(tags=frozenset({"fire"})))
    assert shapeshifter.fits("magic", Context(method="en"))
    assert not shapeshifter.fits("magic", Context(method="po"))
    assert devout.fits("magic", Context(school="thaumaturgy"))
    assert not devout.fits("magic", Context(school="arcanism"))


def test_hidden_supports_need_the_roller_hidden() -> None:
    sneak = Support(situation="strike", hidden=True)

    assert not sneak.fits("strike", Context())
    assert sneak.fits("strike", Context(hidden=True))


def test_filtered_and_plain_aspects_compete_for_the_pair() -> None:
    swordsman = Aspect("s", 4, filtered=(Support(situation="strike", weapons=("sword",)),))
    context = Context(weapon="sword")

    picked = pick_aspects((swordsman, ANGRY, GIANT), "strike", context)

    assert [a.key for a in picked] == ["giant", "s"]
