"""Criação de personagem (docs/06 §12): o rascunho, o Sortear e o grupo do novo jogo."""

from dataclasses import replace
from functools import cache
from pathlib import Path

from zehenya.content.loader import ContentRepository, creation_book, load
from zehenya.domain.abilities import problems as ability_problems
from zehenya.domain.characters import AbilityPick, Trait, problems
from zehenya.domain.creation import (
    CreationBook,
    Draft,
    abilities_owed,
    ability_options,
    build,
    finish,
    form_options,
    forms_left,
    lower_level,
    missing,
    new_draft,
    partners,
    points_left,
    raise_level,
    random_draft,
    rename_theme,
    set_age,
    set_flaw,
    set_kit,
    set_voluntary,
    suggested,
    supports_each_other,
    toggle_ability,
    toggle_age_flaw,
    toggle_aspect,
    toggle_background,
    toggle_form,
    toggle_item,
)
from zehenya.domain.rng import Rng

ROOT = Path(__file__).resolve().parents[2]
NAMES = ("Alda", "Bento")


@cache
def content() -> ContentRepository:
    return load(ROOT / "data")


@cache
def book() -> CreationBook:
    return creation_book(content())


def blank() -> Draft:
    return new_draft("hero", "portraits/hero/hero_1", book().rules)


def sorted_draft(seed: int = 1) -> Draft:
    return random_draft(Rng(seed), book(), "hero", NAMES)


def keys(draft: Draft) -> list[str]:
    return [key for key, _ in missing(draft, book())]


def test_a_blank_draft_says_everything_that_is_missing() -> None:
    assert keys(blank()) == [
        "creation.missing.name",
        "creation.missing.backgrounds",
        *[
            key
            for _ in range(3)
            for key in (
                "creation.missing.theme_name",
                "creation.missing.aspects",
                "creation.missing.flaw",
            )
        ],
        "creation.missing.points",
        "creation.missing.items",
        "creation.missing.kit",
    ]


def test_random_drafts_always_make_valid_sheets() -> None:
    data = content()
    for seed in range(40):
        draft = sorted_draft(seed)
        assert missing(draft, book()) == [], seed
        character = build(draft, book())
        assert problems(character, book().rules, data.aspects, data.flaws, data.backgrounds) == []
        assert (
            ability_problems(character, data.aspects, data.abilities, book().rules.ability_levels)
            == []
        )


def test_an_aspect_goes_in_one_theme_only_and_three_per_theme() -> None:
    draft = toggle_aspect(blank(), 0, "swordsman", book())
    assert toggle_aspect(draft, 1, "swordsman", book()) == draft
    for aspect in ("axeman", "spearman"):
        draft = toggle_aspect(draft, 0, aspect, book())
    assert toggle_aspect(draft, 0, "archer", book()) == draft
    assert draft.themes[0].aspects == ("swordsman", "axeman", "spearman")
    assert toggle_aspect(draft, 0, "axeman", book()).themes[0].aspects == ("swordsman", "spearman")


def test_the_theme_is_named_after_the_archetype_with_most_aspects() -> None:
    draft = toggle_aspect(blank(), 0, "archer", book())
    assert draft.themes[0].name == "Caçador"
    draft = toggle_aspect(draft, 0, "swordsman", book())
    assert draft.themes[0].name == "Caçador"  # empate: o do primeiro Aspecto
    draft = toggle_aspect(draft, 0, "axeman", book())
    assert draft.themes[0].name == "Guerreiro"
    for aspect in ("archer", "swordsman", "axeman"):
        draft = toggle_aspect(draft, 0, aspect, book())
    assert draft.themes[0].name == ""


def test_a_theme_name_written_by_the_player_stays() -> None:
    draft = rename_theme(toggle_aspect(blank(), 0, "archer", book()), 0, "Olhos da mata")
    for aspect in ("swordsman", "axeman"):
        draft = toggle_aspect(draft, 0, aspect, book())
    assert draft.themes[0].name == "Olhos da mata"


def test_points_stop_at_the_age_and_at_level_four() -> None:
    draft = toggle_aspect(blank(), 0, "swordsman", book())
    for _ in range(5):
        draft = raise_level(draft, "swordsman", book())
    assert draft.level("swordsman") == 4
    assert points_left(draft, book()) == 3
    draft = toggle_aspect(draft, 0, "axeman", book())
    for _ in range(5):
        draft = raise_level(draft, "axeman", book())
    assert points_left(draft, book()) == 0
    assert draft.level("axeman") == 4
    assert raise_level(draft, "axeman", book()) == draft
    assert lower_level(draft, "axeman", book()).level("axeman") == 3


def test_removing_an_aspect_gives_its_points_back() -> None:
    draft = raise_level(toggle_aspect(blank(), 0, "swordsman", book()), "swordsman", book())

    draft = toggle_aspect(draft, 0, "swordsman", book())

    assert points_left(draft, book()) == 6


def test_a_younger_age_with_points_spent_gives_them_back() -> None:
    draft = toggle_aspect(blank(), 0, "swordsman", book())
    for _ in range(3):
        draft = toggle_aspect(draft, 1, ("axeman", "spearman", "archer")[_], book())
        draft = raise_level(draft, draft.themes[1].aspects[-1], book())
    draft = raise_level(raise_level(draft, "swordsman", book()), "swordsman", book())

    young = set_age(draft, "young", book())

    assert young.points == {}
    assert set_age(draft, "child", book()) == draft  # só NPCs


def test_older_ages_ask_for_their_flaws() -> None:
    old = set_age(blank(), "old", book())
    assert "creation.missing.age_flaws" in keys(old)
    old = toggle_age_flaw(old, "coward", book())
    assert old.age_flaws == ("coward",)
    assert toggle_age_flaw(old, "winded", book()) == old
    assert set_age(old, "adult", book()).age_flaws == ()


def test_a_flaw_is_used_once_and_flaws_waiting_for_the_clock_are_refused() -> None:
    draft = set_flaw(blank(), 0, "winded", book())
    assert set_flaw(draft, 1, "winded", book()) == draft
    assert set_flaw(draft, 1, "late_sleeper", book()) == draft
    assert set_flaw(draft, 0, "winded", book()).themes[0].flaw is None


def test_the_voluntary_flaw_gives_points_and_lowering_it_takes_them_back() -> None:
    draft = set_voluntary(blank(), "coward", 3, book())
    assert points_left(draft, book()) == 9
    assert set_voluntary(blank(), "fatalist", 2, book()) == blank()  # voluntary: false
    assert set_voluntary(blank(), "coward", 4, book()) == blank()
    for aspect in ("swordsman", "axeman", "spearman"):
        draft = toggle_aspect(draft, 0, aspect, book())
    for _ in range(3):
        draft = raise_level(raise_level(draft, "swordsman", book()), "axeman", book())
    draft = raise_level(draft, "spearman", book())
    assert points_left(draft, book()) == 2

    assert set_voluntary(draft, "coward", 2, book()).points == draft.points
    assert set_voluntary(draft, None, 0, book()).points == {}


def test_backgrounds_three_different() -> None:
    draft = blank()
    for background in ("smith_child", "deserter", "wanderer", "fisher"):
        draft = toggle_background(draft, background, book())
    assert [p.id for p in draft.backgrounds] == ["smith_child", "deserter", "wanderer"]
    draft = toggle_background(draft, "deserter", book())
    assert [p.id for p in draft.backgrounds] == ["smith_child", "wanderer"]


def test_aspects_that_add_up_in_the_same_roll_are_partners() -> None:
    aspects = book().aspects

    assert supports_each_other(aspects["swordsman"], aspects["choleric"])
    assert not supports_each_other(aspects["swordsman"], aspects["axeman"])
    assert supports_each_other(aspects["elementalism"], aspects["pyromancer"])
    draft = toggle_aspect(blank(), 0, "swordsman", book())
    assert partners(draft, "choleric", book()) == ("swordsman",)


def test_a_school_gives_one_form_per_level_from_the_ready_ones() -> None:
    draft = toggle_aspect(blank(), 0, "elementalism", book())
    draft = raise_level(draft, "elementalism", book())
    assert forms_left(draft, "elementalism", book()) == 2
    assert all(f.grade == 1 for f in form_options(draft, "elementalism", book()))
    for form in ("fire", "water", "lightning"):
        draft = toggle_form(draft, form, book())
    assert draft.forms == ("fire", "water")
    assert "creation.missing.forms" not in keys(draft)

    lowered = lower_level(draft, "elementalism", book())

    assert lowered.forms == ("fire",)
    assert toggle_aspect(lowered, 0, "elementalism", book()).forms == ()


def test_items_are_the_common_ones_without_repeats_and_one_kit() -> None:
    draft = blank()
    for item in ("sword", "healing_potion", "shield", "bow", "spear"):
        draft = toggle_item(draft, item, book())
    assert draft.items == ("sword", "shield", "bow")
    assert toggle_item(draft, "sword", book()).items == ("shield", "bow")  # de novo: tira
    draft = set_kit(set_kit(draft, "sword", book()), "healer_kit", book())
    assert draft.kit == "healer_kit"


def test_the_aspects_suggest_their_weapon_shield_and_kit() -> None:
    draft = toggle_aspect(blank(), 0, "swordsman", book())
    draft = toggle_aspect(draft, 0, "shieldbearer", book())
    draft = toggle_aspect(draft, 0, "medic", book())

    found = suggested(draft, book())

    assert {"sword", "shield", "healer_kit"} <= found
    assert "bow" not in found


def test_the_backpack_fills_the_hands_and_the_quick_bar() -> None:
    draft = toggle_background(blank(), "smith_child", book())
    draft = set_kit(replace(draft, items=("sword", "shield", "stone")), "hunter_kit", book())

    carried = build(
        replace(sorted_draft(), items=draft.items, kit=draft.kit, backgrounds=draft.backgrounds),
        book(),
    ).items

    # A segunda espada, a do Background, vai para a barra: troca-se na luta.
    assert [(c.item, c.hand, c.bar, c.uses) for c in carried] == [
        ("sword", "right", None, None),
        ("shield", "left", None, None),
        ("stone", None, 0, None),
        ("hunter_kit", None, None, 5),
        ("sharp_sword", None, 1, None),
    ]


def test_finish_bonds_the_created_ones_and_rolls_silver_for_each() -> None:
    hero = sorted_draft(1)
    friend = replace(sorted_draft(2), id="companion_1")

    party, silver = finish([hero, friend], Rng(7), book())

    assert [c.id for c in party] == ["hero", "companion_1"]
    assert [(b.id, b.level) for b in party[0].bonds] == [("companion_1", 2)]
    assert [(b.id, b.level) for b in party[1].bonds] == [("hero", 2)]
    assert [(c.level, c.story_points) for c in party] == [(1, 1), (1, 1)]
    assert (
        silver % 100
        == sum(book().backgrounds[p.id].silver for d in (hero, friend) for p in d.backgrounds) % 100
    )
    assert silver >= 200


def test_a_draft_flaw_trait_keeps_its_level() -> None:
    draft = set_voluntary(blank(), "coward", 2, book())

    assert draft.voluntary == Trait(id="coward", level=2)


# --- Habilidades -------------------------------------------------------------------------


def three_swordsman() -> Draft:
    draft = toggle_aspect(blank(), 0, "swordsman", book())
    for _ in range(2):
        draft = raise_level(draft, "swordsman", book())
    return draft


def test_an_aspect_at_level_three_chooses_an_ability() -> None:
    draft = three_swordsman()

    assert abilities_owed(draft, book()) == {"swordsman": 1}
    assert "creation.missing.abilities" in keys(draft)
    assert "counterattack" in {a.id for a in ability_options(draft, "swordsman", book())}

    chosen = toggle_ability(draft, "swordsman", "counterattack", book())

    assert chosen.abilities == (AbilityPick(aspect="swordsman", ability="counterattack"),)
    assert abilities_owed(chosen, book()) == {}
    assert toggle_ability(chosen, "swordsman", "quickness", book()) == chosen
    assert toggle_ability(chosen, "swordsman", "counterattack", book()).abilities == ()


def test_an_ability_that_does_not_fit_or_without_room_is_refused() -> None:
    draft = three_swordsman()

    assert toggle_ability(draft, "swordsman", "curer", book()) == draft
    assert (
        toggle_ability(
            lower_level(draft, "swordsman", book()), "swordsman", "quickness", book()
        ).abilities
        == ()
    )


def test_lowering_the_aspect_or_removing_it_drops_its_ability() -> None:
    draft = toggle_ability(three_swordsman(), "swordsman", "counterattack", book())

    assert lower_level(draft, "swordsman", book()).abilities == ()
    assert toggle_aspect(draft, 0, "swordsman", book()).abilities == ()


def test_the_sheet_keeps_the_chosen_abilities() -> None:
    draft = sorted_draft(3)

    assert build(draft, book()).abilities == draft.abilities
