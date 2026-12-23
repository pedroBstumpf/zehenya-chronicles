"""O chefe além das Fases (docs/09, "Chefes"): Covil, Características Lendárias e
Defeitos escondidos."""

import pytest
from combat_fakes import battle, fighter
from fakes import FixedRng

from zehenya.domain import combat_ai
from zehenya.domain.combat import BossState, CombatError, Fighter, Order, fighter_from
from zehenya.domain.combat_rules import CreatureDef, HiddenFlaw, Phase, flaw_flag
from zehenya.domain.rng import Rng
from zehenya.domain.story import StoryLabelDef

DUST = StoryLabelDef(
    id="dust", name_key="lair.dust", text_key="lair.dust.text", effect="zone", tags=("fog",), area=2
)
CEILING = StoryLabelDef(
    id="ceiling",
    name_key="lair.ceiling",
    text_key="lair.ceiling.text",
    effect="trap",
    condition="bruise",
    area=3,
)
FLANK = HiddenFlaw(
    id="blind_eye", name_key="flaw.blind", text_key="flaw.blind.t", level=3, flank=True
)


def creature(**boss: object) -> CreatureDef:
    return CreatureDef.model_validate(
        {
            "id": "minotaur",
            "name_key": "creature.minotaur.name",
            "portrait": "portraits/creature/minotaur",
            "size": 4,
            "level": 3,
            "limits": {"body": 12, "mind": 12, "spirit": 12},
            "aspects": [
                {"name_key": "a", "level": 6, "supports": ["strike"]},
                {"name_key": "d", "level": 2, "supports": ["block", "dodge", "resist"]},
            ],
            "weapon": {"id": "claws", "level": 1},
            "behavior": "brute",
            "boss": {"category": "minor", "phases": [{"text_key": "phase.one"}]} | boss,
        }
    )


def lair_boss(*labels: StoryLabelDef) -> Fighter:
    state = BossState("minor", (Phase(text_key="phase.one"),), lair=labels)
    return fighter("boss", (0, 12, 2), side="foes", size=4, boss=state)


def to_boss_turn(fight: object) -> None:
    fight.begin("a")  # type: ignore[attr-defined]
    fight.end_turn()  # type: ignore[attr-defined]
    fight.begin("boss")  # type: ignore[attr-defined]


# --- Covil ----------------------------------------------------------------------------


def test_the_lair_makes_a_label_once_a_round_without_an_action() -> None:
    big = lair_boss(DUST, CEILING)
    fight = battle(fighter("a", (0, 2, 2)), fighter("b", (0, 2, 8)), big, rng=FixedRng(8, 8))
    to_boss_turn(fight)
    assert fight.lair_label("boss") == DUST

    fight.lair("boss", (0, 3, 3))

    # 8 + 8 + 6 do melhor Aspecto: Sucesso, Nível 6.
    zone = fight.zones[0]
    assert zone.tags == frozenset({"fog"}) and zone.rounds == 6
    assert fight.actions_left("boss") == 1
    assert fight.lair_label("boss") is None
    with pytest.raises(CombatError):
        fight.lair("boss", (0, 3, 3))


def test_the_lair_ceiling_falls_at_once_on_who_stands_under_it() -> None:
    big = lair_boss(CEILING)
    hero = fighter("a", (0, 2, 2))
    # O Covil rola 8 e 8; o herói reage com 1 e 1, com -2 da armadilha: Falha Crítica.
    fight = battle(hero, fighter("b", (0, 2, 8)), big, rng=FixedRng(8, 8, 1, 1))
    to_boss_turn(fight)

    fight.lair("boss", (0, 2, 2))

    assert ("bruise", 6) in [(c.definition, c.level) for c in hero.conditions]
    assert not fight.traps


def test_the_ai_boss_uses_its_lair_on_the_most_enemies() -> None:
    big = lair_boss(DUST)
    party = [fighter("a", (0, 2, 2)), fighter("b", (0, 2, 4))]
    fight = battle(*party, big, rng=Rng(3))
    to_boss_turn(fight)

    combat_ai.act(fight, Rng(3))

    assert big.boss is not None and big.boss.lair_used
    if fight.zones:
        squares = fight.zones[0].squares
        assert all(set(f.spot) & squares for f in party)


# --- Características Lendárias --------------------------------------------------------


def traits_creature() -> CreatureDef:
    return creature(
        traits=[
            {"id": "horns", "name_key": "t.horns", "weapon": 2, "durability": 3, "loot": "horn"},
            {"id": "hide", "name_key": "t.hide", "armor": 1, "durability": 6, "loot": "hide"},
        ]
    )


def test_legendary_traits_reinforce_the_weapon_and_the_armor() -> None:
    big = fighter_from(traits_creature(), "boss", (0, 8, 2))

    assert big.weapon.level == 3 and big.armor == 1


def test_aiming_at_a_trait_wears_it_instead_of_the_phase_and_breaks_it() -> None:
    big = fighter_from(traits_creature(), "boss", (0, 8, 2))
    hero = fighter("a", (0, 6, 2))
    # O herói rola 12 e 12; o chefe reage com 1 e 1: Falha Crítica, não segura nada.
    fight = battle(hero, fighter("b", (0, 0, 9)), big, rng=FixedRng(12, 12, 1, 1))
    fight.begin("a")

    fight.perform(Order("slash", (0, 8, 2), aim="horns"))

    state = big.boss
    assert state is not None
    assert "horns" in state.broken and big.weapon.level == 1
    assert not any(c.definition == "cut" for c in big.conditions)

    fight.winner, big.out = "party", "down"
    assert fight.loot() == ["hide"]


def test_aiming_at_a_trait_the_boss_lacks_spends_nothing() -> None:
    big = fighter_from(traits_creature(), "boss", (0, 8, 2))
    fight = battle(fighter("a", (0, 6, 2)), big, rng=FixedRng())
    fight.begin("a")

    with pytest.raises(CombatError):
        fight.perform(Order("slash", (0, 8, 2), aim="wings"))

    assert fight.actions_left("a") == 2


# --- Defeitos escondidos --------------------------------------------------------------


def weakness(fight: object, order: Order) -> list[int]:
    previews = fight.preview(order)  # type: ignore[attr-defined]
    return [
        t.value for p in previews if p.target == "boss" for t in p.terms if t.kind == "weakness"
    ]


def test_a_hidden_flaw_shows_once_a_blow_explores_it_and_adds_from_then_on() -> None:
    big = fighter_from(creature(flaws=[FLANK.model_dump()]), "boss", (0, 8, 2))
    hero, ally = fighter("a", (0, 6, 2)), fighter("b", (0, 11, 2))
    # O golpe rola 5 e 5 (Parcial, para o chefe ficar de pé); ele reage com 6 e 6; o
    # último dado é o lugar do ferimento.
    fight = battle(hero, ally, big, rng=FixedRng(5, 5, 6, 6, 1))
    fight.begin("a")
    slash = Order("slash", (0, 8, 2))
    assert weakness(fight, slash) == []

    fight.perform(slash)

    assert big.boss is not None and big.boss.known == {"blind_eye"}
    assert [e.detail for e in fight.log if e.kind == "weakness"] == ["blind_eye"]
    assert weakness(fight, slash) == [3]


def test_the_talk_in_the_village_makes_the_flaw_known_from_the_start() -> None:
    big = fighter_from(
        creature(flaws=[FLANK.model_dump()]), "boss", (0, 8, 2), known=frozenset({"blind_eye"})
    )
    fight = battle(fighter("a", (0, 6, 2)), fighter("b", (0, 11, 2)), big, rng=Rng(1))
    fight.begin("a")

    assert weakness(fight, Order("slash", (0, 8, 2))) == [3]
    assert flaw_flag("minotaur", "blind_eye") == "minotaur.flaw.blind_eye"


def test_a_flaw_needs_a_way_to_be_explored() -> None:
    with pytest.raises(ValueError, match="tags ou flank"):
        HiddenFlaw(id="x", name_key="x", text_key="x", level=2)
