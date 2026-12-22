"""Evolução (docs/06 §5): Treino, Forma por Treino, XP, Nível e Pontos de Estória."""

from functools import cache
from pathlib import Path

import pytest

from zehenya.content.loader import evolution_book, load, starting_party
from zehenya.domain.characters import Bond, Character, Training, Trait
from zehenya.domain.evolution import (
    EvolutionBook,
    EvolutionError,
    Growth,
    Practice,
    after_scene,
    gain_xp,
    needed,
    pending_abilities,
    pending_forms,
    pick_ability,
    pick_form,
    progress,
    raise_limit,
    reducible_flaws,
    scene_gains,
    set_training,
    spend_on_flaw,
    spend_on_training,
    train,
    trainable,
    xp_to_next,
)
from zehenya.domain.rolls import Outcome

ROOT = Path(__file__).resolve().parents[2]


@cache
def book() -> EvolutionBook:
    return evolution_book(load(ROOT / "data"))


@cache
def party() -> tuple[Character, ...]:
    members, _ = starting_party(load(ROOT / "data"))
    return members


def warrior() -> Character:
    return party()[0]


def mage() -> Character:
    return party()[2]


def level_of(character: Character, aspect: str) -> int | None:
    return next((a.level for a in character.aspects() if a.id == aspect), None)


def with_slot(character: Character, theme: int, *slots: Training) -> Character:
    themes = list(character.themes)
    themes[theme] = themes[theme].model_copy(update={"training": slots})
    return character.model_copy(update={"themes": tuple(themes)})


def with_school(character: Character, level: int) -> Character:
    first = character.themes[0]
    aspects = tuple(
        Trait(id=a.id, level=level) if a.id == "elementalism" else a for a in first.aspects
    )
    themes = (first.model_copy(update={"aspects": aspects}), *character.themes[1:])
    return character.model_copy(update={"themes": themes})


# --- Sucessos por rolagem ----------------------------------------------------------------


def test_successes_follow_the_table_and_the_scene_cap() -> None:
    practices = [
        Practice("a", frozenset({"swordsman", "armored"}), Outcome.CRITICAL_SUCCESS),
        Practice("a", frozenset({"swordsman"}), Outcome.PARTIAL),
        Practice("a", frozenset({"armored"}), Outcome.CRITICAL_FAILURE),
        Practice("a", frozenset({"choleric"}), Outcome.FAILURE),
    ] + [Practice("a", frozenset({"runner"}), Outcome.CRITICAL_SUCCESS)] * 5

    gains = scene_gains(practices, book().rules)

    assert gains["a"] == {"swordsman": 3, "armored": 1, "choleric": 0, "runner": 6}


def test_needed_successes_grow_with_the_level() -> None:
    rules = book().rules

    assert [needed(level, rules) for level in range(6)] == [3, 6, 12, 18, 24, 30]


# --- Treino ------------------------------------------------------------------------------


def test_training_an_aspect_raises_it_and_gives_xp() -> None:
    hero = with_slot(warrior(), 0, Training(aspect="armored", successes=10))

    trained, growth = train(hero, {"armored": 3}, book())

    assert level_of(trained, "armored") == 3
    assert trained.themes[0].training == (Training(aspect="armored", successes=1),)
    assert trained.xp == 3
    assert Growth("aspect", "armored", 3) in growth


def test_progress_without_reaching_the_next_level_is_shown() -> None:
    hero = with_slot(warrior(), 0, Training(aspect="swordsman"))

    trained, growth = train(hero, {"swordsman": 5, "choleric": 4}, book())

    assert trained.themes[0].training[0].successes == 5
    assert growth == (Growth("progress", "swordsman", 5, 24),)


def test_successes_never_go_below_zero() -> None:
    hero = with_slot(warrior(), 0, Training(aspect="armored", successes=1))

    trained, _ = train(hero, {"armored": -3}, book())

    assert trained.themes[0].training[0].successes == 0


def test_a_new_aspect_joins_the_theme_at_level_one() -> None:
    hero = with_slot(warrior(), 1, Training(aspect="axeman", successes=1))

    trained, growth = train(hero, {"axeman": 2}, book())

    assert [a.id for a in trained.themes[1].aspects][-1] == "axeman"
    assert level_of(trained, "axeman") == 1
    assert trained.xp == 1
    assert Growth("learned", "axeman", 1) in growth
    assert trained.themes[1].training == (Training(aspect="axeman"),)


def test_choosing_what_to_train() -> None:
    hero = set_training(warrior(), 0, 0, book(), aspect="swordsman")
    hero = set_training(hero, 0, 1, book(), aspect="axeman")

    assert hero.themes[0].training == (Training(aspect="swordsman"), Training(aspect="axeman"))
    with pytest.raises(EvolutionError):
        set_training(hero, 0, 0, book(), aspect="axeman")  # já está no outro espaço
    with pytest.raises(EvolutionError):
        set_training(hero, 0, 0, book(), aspect="survivor")  # é de outro Tema
    with pytest.raises(EvolutionError):
        set_training(hero, 0, 2, book(), aspect="armored")  # só dois espaços
    cleared = set_training(hero, 0, 0, book())
    assert cleared.themes[0].training == (Training(), Training(aspect="axeman"))


def test_changing_the_slot_starts_from_zero() -> None:
    hero = with_slot(warrior(), 0, Training(aspect="swordsman", successes=9))

    changed = set_training(hero, 0, 0, book(), aspect="armored")

    assert changed.themes[0].training == (Training(aspect="armored"),)


def test_an_aspect_at_the_top_does_not_train() -> None:
    top = book().rules.max_level
    hero = with_school(mage(), top)

    assert "elementalism" not in trainable(hero, 0, book(), party())
    with pytest.raises(EvolutionError):
        set_training(hero, 0, 0, book(), aspect="elementalism")


def test_magic_poison_and_lore_need_someone_who_knows() -> None:
    hero = warrior()

    assert "pyromancer" not in trainable(hero, 0, book(), party())
    assert "poisoner" not in trainable(hero, 0, book(), party())
    with pytest.raises(EvolutionError):
        set_training(hero, 0, 0, book(), aspect="pyromancer", party=party())
    # Um Laço com quem sabe ensina.
    bonded = hero.model_copy(update={"bonds": (Bond(id=mage().id, level=2),)})
    assert "pyromancer" in trainable(bonded, 0, book(), party())
    taught = set_training(bonded, 0, 0, book(), aspect="pyromancer", party=party())
    assert taught.themes[0].training == (Training(aspect="pyromancer"),)


# --- Forma por Treino --------------------------------------------------------------------


def test_after_level_six_a_form_trains_with_the_school() -> None:
    top = book().rules.max_level
    hero = with_school(mage(), top)
    assert "form:earth" in trainable(hero, 0, book(), party())
    hero = set_training(hero, 0, 0, book(), form="earth")

    trained, growth = train(hero, {"elementalism": 3}, book())

    assert "earth" in trained.forms
    assert trained.themes[0].training == ()  # o espaço fica livre
    assert Growth("form", "earth", 1) in growth


def test_a_form_does_not_train_before_level_six() -> None:
    with pytest.raises(EvolutionError):
        set_training(mage(), 0, 0, book(), form="earth")
    assert not any(t.startswith("form:") for t in trainable(mage(), 0, book(), party()))


def test_a_school_level_brings_a_form_choice() -> None:
    hero = with_school(mage(), 4)

    assert pending_forms(hero, book()) == {"elementalism": 1}
    chosen = pick_form(hero, "earth", book())
    assert "earth" in chosen.forms
    assert pending_forms(chosen, book()) == {}
    with pytest.raises(EvolutionError):
        pick_form(chosen, "air", book())


# --- XP e Nível --------------------------------------------------------------------------


def test_xp_raises_the_level_with_a_story_point_and_bar_points() -> None:
    hero = warrior().model_copy(update={"story_points": 0})

    grown, growth = gain_xp(hero, 32, book().rules)

    assert (grown.level, grown.xp) == (3, 2)  # 10 para o 2, mais 20 para o 3
    assert grown.story_points == 2
    assert grown.bar_points == 4
    assert [g for g in growth if g.kind == "level"] == [
        Growth("level", "", 2),
        Growth("level", "", 3),
    ]


def test_a_third_story_point_is_lost() -> None:
    hero = warrior().model_copy(update={"story_points": 2})

    grown, growth = gain_xp(hero, 10, book().rules)

    assert grown.story_points == 2
    assert Growth("lost_point") in growth


def test_bar_points_raise_a_limit() -> None:
    hero = warrior().model_copy(update={"bar_points": 2})

    raised = raise_limit(raise_limit(hero, "spirit", book()), "body", book())

    assert raised.limits == {"body": 13, "mind": 12, "spirit": 13}
    assert raised.bar_points == 0
    with pytest.raises(EvolutionError):
        raise_limit(raised, "mind", book())


def test_starting_characters_have_one_story_point() -> None:
    assert all(member.story_points == 1 for member in party())
    assert warrior().level == 1


# --- Pontos de Estória -------------------------------------------------------------------


def test_a_story_point_gives_four_successes() -> None:
    hero = with_slot(warrior(), 0, Training(aspect="armored", successes=1))

    spent, growth = spend_on_training(hero, 0, 0, book())

    assert spent.story_points == 0
    assert spent.themes[0].training[0].successes == 5
    assert growth == (Growth("progress", "armored", 5, 12),)
    with pytest.raises(EvolutionError):
        spend_on_training(spent, 0, 0, book())  # sem PE


def test_a_story_point_teaches_a_new_aspect_at_once() -> None:
    hero = with_slot(warrior(), 2, Training(aspect="axeman"))

    spent, growth = spend_on_training(hero, 2, 0, book())

    assert level_of(spent, "axeman") == 1
    assert Growth("learned", "axeman", 1) in growth


def test_a_story_point_lowers_a_flaw_that_is_not_voluntary() -> None:
    hero = warrior()
    flaws = reducible_flaws(hero)
    assert [t.id for t in flaws] == ["winded", "proud", "overconfident"]

    spent = spend_on_flaw(hero, 0, book())

    assert spent.themes[0].flaw.level == 1  # 2 - 2, no mínimo 1
    assert spent.story_points == 0


# --- Depois da Cena ----------------------------------------------------------------------


def test_after_a_scene_each_one_trains_what_it_practiced() -> None:
    hero = with_slot(warrior(), 0, Training(aspect="swordsman"))
    practices = [Practice(hero.id, frozenset({"swordsman"}), Outcome.CRITICAL_SUCCESS)] * 4

    party, growth = after_scene((hero, mage()), practices, book())

    assert party[0].themes[0].training[0].successes == 6  # 8, com o teto de 6
    assert party[1] == mage()
    assert growth == {hero.id: (Growth("progress", "swordsman", 6, 24),)}


def test_progress_of_each_slot_and_xp_to_the_next_level() -> None:
    top = book().rules.max_level
    hero = with_slot(warrior(), 0, Training(aspect="swordsman", successes=5))
    hero = with_slot(hero, 1, Training(), Training(aspect="axeman", successes=1))
    sage = set_training(with_school(mage(), top), 0, 0, book(), form="earth")

    assert progress(hero, 0, 0, book()) == (5, 24)
    assert progress(hero, 1, 0, book()) is None
    assert progress(hero, 1, 1, book()) == (1, 3)
    assert progress(sage, 0, 0, book()) == (0, 3)
    assert xp_to_next(1, book().rules) == 10
    assert xp_to_next(3, book().rules) == 30


# --- Habilidades -------------------------------------------------------------------------


def test_reaching_level_three_brings_an_ability_to_choose() -> None:
    hero = with_slot(warrior(), 0, Training(aspect="armored", successes=10))

    trained, growth = train(hero, {"armored": 3}, book())

    assert Growth("ability", "armored", 3) in growth
    assert pending_abilities(trained, book()) == {"armored": 1}
    chosen = pick_ability(trained, "armored", "defender", book())
    assert pending_abilities(chosen, book()) == {}


def test_an_ability_that_does_not_fit_is_refused() -> None:
    hero = with_slot(warrior(), 0, Training(aspect="armored", successes=10))
    trained, _ = train(hero, {"armored": 3}, book())

    with pytest.raises(EvolutionError):
        pick_ability(trained, "armored", "curer", book())
    with pytest.raises(EvolutionError):
        pick_ability(trained, "choleric", "quickness", book())
