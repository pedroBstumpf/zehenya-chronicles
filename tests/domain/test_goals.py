"""Objetivos e Realização (docs/06 §5, "Objetivo e Realização")."""

from functools import cache
from pathlib import Path

import pytest

from zehenya.content.loader import evolution_book, load, starting_party
from zehenya.domain.characters import Character, Goal, Training, Trait
from zehenya.domain.evolution import (
    EvolutionBook,
    EvolutionError,
    Growth,
    alter_theme,
    choose_goal,
    create_theme,
    goal_targets,
    realizations,
    reducible_flaws,
    set_training,
    spend_on_flaw,
    spend_on_goal,
    spend_on_training,
    train,
)
from zehenya.domain.goals import GoalDef, completed, mark
from zehenya.domain.state import GameState
from zehenya.domain.vocabulary import MarkGoal, apply_effects

ROOT = Path(__file__).resolve().parents[2]


@cache
def book() -> EvolutionBook:
    return evolution_book(load(ROOT / "data"))


def warrior() -> Character:
    """Soldado da vila: Espadachim 4, Blindado 2, Colérico 1; 1 PE."""
    members, _ = starting_party(load(ROOT / "data"))
    return members[0]


def with_goal(character: Character, theme: int, target: str, track: int = 0) -> Character:
    themes = list(character.themes)
    goal = Goal(model="master", target=target, name="Ser o melhor", track=track)
    themes[theme] = themes[theme].model_copy(update={"goal": goal})
    return character.model_copy(update={"themes": tuple(themes)})


def with_slot(character: Character, theme: int, *slots: Training) -> Character:
    themes = list(character.themes)
    themes[theme] = themes[theme].model_copy(update={"training": slots})
    return character.model_copy(update={"themes": tuple(themes)})


def track(character: Character, theme: int = 0) -> int | None:
    goal = character.themes[theme].goal
    return goal.track if goal is not None else None


def level_of(character: Character, aspect: str) -> int | None:
    return next((a.level for a in character.aspects() if a.id == aspect), None)


# --- Modelos e trilha --------------------------------------------------------------------


def test_an_event_marks_only_the_goal_of_its_target() -> None:
    hero = with_goal(with_goal(warrior(), 0, "armored"), 1, "commander")

    marked = mark(hero, "aspect_level", "armored", book().goal_book)

    assert (track(marked, 0), track(marked, 1)) == (1, 0)


def test_abandon_walks_the_track_backwards() -> None:
    hero = with_goal(warrior(), 0, "armored", track=1)

    marked = mark(hero, "training_dropped", "armored", book().goal_book)

    assert track(marked) == 0


def test_an_event_the_model_ignores_changes_nothing() -> None:
    hero = with_goal(warrior(), 0, "armored")

    assert mark(hero, "clue", "armored", book().goal_book) == hero


def test_a_completed_goal_waits_and_does_not_move() -> None:
    hero = with_goal(warrior(), 0, "armored", track=-6)

    marked = mark(hero, "aspect_level", "armored", book().goal_book)

    assert track(marked) == -6
    assert completed(marked.themes[0].goal, 6) == "abandon"
    assert realizations(marked, book()) == {0: "abandon"}


def test_a_model_cannot_mark_both_sides_with_one_event() -> None:
    with pytest.raises(ValueError, match="um lado só"):
        GoalDef.model_validate(
            {
                "id": "x",
                "name_key": "k",
                "text_key": "k",
                "target": "aspect",
                "advance": ["clue"],
                "abandon": ["clue"],
                "points": 2,
            }
        )


# --- Escolher ----------------------------------------------------------------------------


def test_master_targets_every_aspect_below_the_top() -> None:
    hero = warrior()
    top = Trait(id="armored", level=6)
    themes = list(hero.themes)
    themes[0] = themes[0].model_copy(update={"aspects": (themes[0].aspects[0], top)})
    hero = hero.model_copy(update={"themes": tuple(themes)})

    targets = goal_targets(hero, "master", book())

    assert "swordsman" in targets and "pyromancer" in targets
    assert "armored" not in targets


def test_models_that_wait_for_a_system_have_no_target() -> None:
    assert goal_targets(warrior(), "protect", book()) == []


def test_choosing_a_goal_names_it_and_starts_at_zero() -> None:
    hero = choose_goal(warrior(), 0, "master", "swordsman", "  Lâmina da vila ", book())

    assert hero.themes[0].goal == Goal(model="master", target="swordsman", name="Lâmina da vila")


@pytest.mark.parametrize(
    ("model", "target", "name"),
    [("protect", "swordsman", "x"), ("master", "nobody", "x"), ("master", "swordsman", " ")],
)
def test_a_goal_needs_an_open_model_a_valid_target_and_a_name(
    model: str, target: str, name: str
) -> None:
    with pytest.raises(EvolutionError):
        choose_goal(warrior(), 0, model, target, name, book())


def test_a_theme_has_one_goal_at_a_time() -> None:
    hero = with_goal(warrior(), 0, "armored")

    with pytest.raises(EvolutionError, match="já tem"):
        choose_goal(hero, 0, "master", "swordsman", "x", book())


# --- O que marca sozinho -----------------------------------------------------------------


def test_a_level_from_training_marks_the_goal_and_is_shown() -> None:
    hero = with_goal(
        with_slot(warrior(), 0, Training(aspect="armored", successes=10)), 0, "armored"
    )

    trained, growth = train(hero, {"armored": 3}, book())

    assert track(trained) == 1
    assert Growth("goal", "Ser o melhor", 1, 6) in growth


def test_the_sixth_mark_completes_the_goal() -> None:
    hero = with_slot(warrior(), 0, Training(aspect="armored", successes=10))
    hero = with_goal(hero, 0, "armored", track=5)

    trained, growth = train(hero, {"armored": 3}, book())

    assert Growth("goal_done", "Ser o melhor", 6, 6) in growth
    assert realizations(trained, book()) == {0: "advance"}


def test_a_story_point_on_training_that_raises_the_aspect_marks_it() -> None:
    hero = with_slot(warrior(), 0, Training(aspect="armored", successes=10))
    hero = with_goal(hero, 0, "armored")

    spent, growth = spend_on_training(hero, 0, 0, book())

    assert track(spent) == 1
    assert Growth("goal", "Ser o melhor", 1, 6) in growth


def test_dropping_the_training_of_the_target_marks_abandon() -> None:
    hero = with_goal(with_slot(warrior(), 0, Training(aspect="armored", successes=4)), 0, "armored")

    changed = set_training(hero, 0, 0, book(), aspect="choleric")

    assert track(changed) == -1


def test_restarting_the_same_training_is_not_abandon() -> None:
    hero = with_goal(with_slot(warrior(), 0, Training(aspect="armored", successes=4)), 0, "armored")

    changed = set_training(hero, 0, 0, book(), aspect="armored")

    assert track(changed) == 0


# --- Ponto de Estória --------------------------------------------------------------------


def test_a_story_point_marks_one_advance() -> None:
    hero = with_goal(warrior(), 0, "armored", track=2)

    spent = spend_on_goal(hero, 0, book())

    assert track(spent) == 3
    assert spent.story_points == hero.story_points - 1


def test_the_last_mark_never_comes_from_a_story_point() -> None:
    hero = with_goal(warrior(), 0, "armored", track=5)

    with pytest.raises(EvolutionError, match="último"):
        spend_on_goal(hero, 0, book())


def test_a_story_point_needs_a_goal_in_progress() -> None:
    with pytest.raises(EvolutionError):
        spend_on_goal(warrior(), 0, book())


# --- Realização --------------------------------------------------------------------------


def test_realization_by_advance_adds_an_aspect_at_two_with_a_point_and_xp() -> None:
    hero = with_goal(warrior(), 0, "armored", track=6)

    realized, growth = alter_theme(hero, 0, book(), new_aspect="axeman")

    assert level_of(realized, "axeman") == 2
    assert realized.themes[0].goal is None
    assert realized.story_points == hero.story_points + 1
    assert realized.xp == 5
    assert Growth("learned", "axeman", 2) in growth


def test_realization_by_abandon_gives_no_xp() -> None:
    hero = with_goal(warrior(), 0, "armored", track=-6)

    realized, _ = alter_theme(hero, 0, book(), raise_aspect="armored")

    assert level_of(realized, "armored") == 3
    assert realized.xp == 0
    assert realized.story_points == hero.story_points + 1


def test_raising_to_an_ability_level_asks_for_the_ability() -> None:
    hero = with_goal(warrior(), 0, "armored", track=6)

    _, growth = alter_theme(hero, 0, book(), raise_aspect="armored")

    assert Growth("ability", "armored", 3) in growth


def test_the_flaw_can_be_swapped_or_removed() -> None:
    hero = with_goal(warrior(), 0, "armored", track=6)

    swapped, _ = alter_theme(hero, 0, book(), raise_aspect="armored", new_flaw="vengeful")
    removed, _ = alter_theme(hero, 0, book(), raise_aspect="armored", remove_flaw=True)

    assert swapped.themes[0].flaw == Trait(id="vengeful", level=2)
    assert removed.themes[0].flaw is None


@pytest.mark.parametrize(
    "options",
    [
        {},
        {"new_aspect": "axeman", "raise_aspect": "armored"},
        {"new_aspect": "swordsman"},
        {"raise_aspect": "survivor"},
        {"raise_aspect": "armored", "new_flaw": "proud"},
        {"raise_aspect": "armored", "new_flaw": "vengeful", "remove_flaw": True},
    ],
)
def test_alter_theme_refuses_what_does_not_fit(options: dict[str, object]) -> None:
    hero = with_goal(warrior(), 0, "armored", track=6)

    with pytest.raises(EvolutionError):
        alter_theme(hero, 0, book(), **options)  # type: ignore[arg-type]


def test_realization_waits_for_a_completed_goal() -> None:
    hero = with_goal(warrior(), 0, "armored", track=5)

    with pytest.raises(EvolutionError, match="não se completou"):
        alter_theme(hero, 0, book(), raise_aspect="armored")


def test_a_point_past_the_maximum_is_lost() -> None:
    hero = with_goal(warrior(), 0, "armored", track=-6).model_copy(update={"story_points": 2})

    realized, growth = alter_theme(hero, 0, book(), raise_aspect="armored")

    assert realized.story_points == 2
    assert Growth("lost_point") in growth


def test_a_level_from_realization_marks_another_goal() -> None:
    hero = with_goal(with_goal(warrior(), 0, "armored", track=6), 1, "armored")

    realized, growth = alter_theme(hero, 0, book(), raise_aspect="armored")

    assert track(realized, 1) == 1
    assert Growth("goal", "Ser o melhor", 1, 6) in growth


NEW_ASPECTS = (
    Trait(id="axeman", level=2),
    Trait(id="pugilist", level=2),
    Trait(id="scout", level=1),
)
"""Os 2 pontos de Dominar um Aspecto, acima do Nível 1."""


def test_realization_can_create_a_theme_with_the_points_of_the_model() -> None:
    hero = with_goal(warrior(), 0, "armored", track=6)

    realized, growth = create_theme(
        hero, 0, book(), name="Veterano", aspects=NEW_ASPECTS, flaw="vengeful"
    )

    new = realized.themes[3]
    assert (new.name, new.aspects, new.flaw) == (
        "Veterano",
        NEW_ASPECTS,
        Trait(id="vengeful", level=2),
    )
    assert new.goal is None and realized.themes[0].goal is None
    assert Growth("theme", "Veterano") in growth
    assert realized.xp == 5


@pytest.mark.parametrize(
    ("name", "aspects", "flaw"),
    [
        ("Veterano", (Trait(id="axeman", level=3), *NEW_ASPECTS[1:]), "vengeful"),
        ("Veterano", (Trait(id="axeman", level=1), *NEW_ASPECTS[1:]), "vengeful"),
        ("Veterano", (Trait(id="swordsman", level=2), *NEW_ASPECTS[1:]), "vengeful"),
        ("Veterano", NEW_ASPECTS[:2], "vengeful"),
        ("Veterano", NEW_ASPECTS, "proud"),
        (" ", NEW_ASPECTS, "vengeful"),
    ],
)
def test_create_theme_refuses_what_does_not_fit(
    name: str, aspects: tuple[Trait, ...], flaw: str
) -> None:
    hero = with_goal(warrior(), 0, "armored", track=6)

    with pytest.raises(EvolutionError):
        create_theme(hero, 0, book(), name=name, aspects=aspects, flaw=flaw)


def test_there_are_at_most_five_themes() -> None:
    hero = with_goal(warrior(), 0, "armored", track=6)
    extra = (hero.themes[1], hero.themes[2])
    hero = hero.model_copy(update={"themes": (*hero.themes, *extra)})

    with pytest.raises(EvolutionError, match="5 Temas"):
        create_theme(hero, 0, book(), name="Mais", aspects=NEW_ASPECTS, flaw="vengeful")


def test_a_theme_without_flaw_skips_it_when_lowering_flaws() -> None:
    hero = with_goal(warrior(), 0, "armored", track=6)
    removed, _ = alter_theme(hero, 0, book(), raise_aspect="armored", remove_flaw=True)
    themes = list(removed.themes)
    themes[1] = themes[1].model_copy(update={"flaw": Trait(id="proud", level=4)})
    removed = removed.model_copy(update={"themes": tuple(themes)})

    lowered = spend_on_flaw(removed, 0, book())

    assert reducible_flaws(removed)[0].id == "proud"
    assert lowered.themes[1].flaw == Trait(id="proud", level=2)


# --- O efeito mark_goal ------------------------------------------------------------------


def test_the_mark_goal_effect_marks_the_party() -> None:
    state = GameState(party=(with_goal(warrior(), 0, "armored"),))
    effect = MarkGoal(type="mark_goal", event="teacher_found", target="armored")

    marked = apply_effects([effect], state, book().goal_book)

    assert track(marked.party[0]) == 1


def test_the_mark_goal_effect_needs_the_models() -> None:
    effect = MarkGoal(type="mark_goal", event="teacher_found", target="armored")

    with pytest.raises(ValueError, match="mark_goal"):
        apply_effects([effect], GameState())
