"""Simulador de lutas (docs/09, "Metas de balanceamento").

Uso: `uv run python tools/simulate_combat.py [--fights 300] [--seed 1] [--bosses] [--bands]`

Joga lutas inteiras com as regras do domínio e a IA nos dois lados, na grade: os
inimigos são os de `data/creatures/`, e o grupo segue os perfis de referência do docs/09
(começo, meio e fim). Cada caso roda em campo aberto e com muretas no meio, para medir o
que o terreno muda. Imprime tabelas em Markdown, para colar no docs/09.

Os perfis e os chefes daqui são só medida: o conteúdo do jogo fica em `data/`.
"""

import argparse
import sys
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from pathlib import Path

from zehenya.content.loader import ContentRepository, combat_book, load
from zehenya.domain.aspects import Aspect
from zehenya.domain.combat import Battle, BossState, Fighter, Weapon, fighter_from
from zehenya.domain.combat_ai import run
from zehenya.domain.combat_rules import CreatureDef, Phase
from zehenya.domain.grid import CELLS, CombatGrid, Layer
from zehenya.domain.rng import Rng

ROOT = Path(__file__).resolve().parents[1]
COLUMNS, ROWS = 26, 18
WOUNDS = frozenset({"cut", "puncture", "bruise"})


@dataclass(frozen=True)
class Profile:
    """Um personagem de referência: os dois Aspectos já somados, como no docs/09."""

    attack: int
    reaction: int
    weapon_level: int
    armor: int
    body: int = 12


PROFILES = {
    "começo": Profile(attack=6, reaction=4, weapon_level=1, armor=0),
    "meio": Profile(attack=8, reaction=6, weapon_level=2, armor=1),
    "fim": Profile(attack=11, reaction=9, weapon_level=3, armor=2),
}
# Grupo de referência contra cada inimigo, como na tabela do docs/09.
CASES = (
    ("começo", "goblin"),
    ("começo", "raider"),
    ("meio", "raider"),
    ("meio", "soldier"),
    ("fim", "soldier"),
    ("fim", "corrupted_elite"),
)
SIZES = ((2, 3), (3, 4), (5, 7))


@dataclass(frozen=True)
class BossCase:
    category: str
    profile: str
    attack: int
    defense: int
    weapon_level: int
    armor: int
    size: int
    phases: int


BOSSES = (
    BossCase("minor", "começo", 6, 5, 2, 1, 4, 2),
    BossCase("boss", "meio", 6, 6, 3, 2, 4, 2),
    BossCase("legendary", "fim", 6, 6, 4, 3, 5, 3),
)
# Os chefes de `data/creatures/`, com Covil, Características Lendárias e Defeitos, e o
# grupo de referência de cada um.
DATA_BOSSES = (("minotaur", "começo"),)
# Os bandos de `data/encounters/` que o grupo do começo enfrenta, com 1 a 3 personagens.
DATA_BANDS = ("village_wolves", "village_goblins", "village_raiders")


@dataclass
class Tally:
    fights: int = 0
    wins: int = 0
    rounds: int = 0
    hits: int = 0
    hit_levels: int = 0

    def add(self, battle: Battle) -> None:
        self.fights += 1
        self.wins += battle.winner == "party"
        self.rounds += battle.round
        for event in battle.log:
            target = battle.fighters.get(event.fighter)
            if (
                event.kind == "condition"
                and event.detail in WOUNDS
                and target is not None
                and target.side == "foes"
            ):
                self.hits += 1
                self.hit_levels += event.value

    def row(self) -> tuple[str, str, str]:
        win = f"{100 * self.wins / max(self.fights, 1):.0f}%"
        rounds = f"{self.rounds / max(self.fights, 1):.1f}"
        hit = f"{self.hit_levels / max(self.hits, 1):.1f}"
        return win, rounds, hit


def hero(fighter_id: str, profile: Profile, row: int) -> Fighter:
    return Fighter(
        id=fighter_id,
        side="party",
        size=3,
        square=(0, 1, row),
        limits={"body": profile.body, "mind": 12, "spirit": 12},
        aspects=(
            Aspect("sim.attack", profile.attack, frozenset({"strike", "shoot"})),
            Aspect("sim.reaction", profile.reaction, frozenset({"block", "dodge", "resist"})),
        ),
        weapons=(Weapon("sword", profile.weapon_level),),
        armor=profile.armor,
        behavior="hunter",
    )


def rows(count: int, side: int) -> list[int]:
    """Linhas espaçadas para `count` espaços de lado `side`, centradas na arena."""
    gap = max(min((ROWS - side) // max(count - 1, 1), side + 1), side)
    start = max((ROWS - (count - 1) * gap - side) // 2, 0)
    return [start + i * gap for i in range(count)]


def arena(cover: bool) -> CombatGrid:
    """Campo aberto, ou com trechos de mureta no meio. As bordas da esquerda e da direita
    são saídas: quem foge sai por elas."""
    grid = CombatGrid.open(COLUMNS, ROWS)
    exits = frozenset((0, column, row) for column in (0, COLUMNS - 1) for row in range(ROWS))
    layer = grid.layers[0]
    low = layer.low.copy()
    if cover:
        for column in (10, 15):
            x = column * CELLS
            for start in range(2, ROWS, 5):
                low[start * CELLS : (start + 3) * CELLS, x - 1 : x + 1] = True
    layers = [Layer(layer.step, layer.sight, low, layer.ground)]
    return CombatGrid(COLUMNS, ROWS, layers, exits=exits)


def fight(
    content: ContentRepository,
    party: Sequence[Fighter],
    foes: Callable[[], list[Fighter]],
    cover: bool,
    seed: int,
) -> Battle:
    rng = Rng(seed)
    battle = Battle([*party, *foes()], arena(cover), combat_book(content), rng)
    run(battle, rng)
    return battle


def party_of(profile: Profile, count: int) -> list[Fighter]:
    return [hero(f"hero{i}", profile, row) for i, row in enumerate(rows(count, 2))]


def common_cases(content: ContentRepository, fights: int, seed: int) -> list[str]:
    lines = [
        "| Grupo | Inimigo | Terreno | 2 contra 3 | 3 contra 4 | 5 contra 7 | Rodadas "
        "| Golpe médio |",
        "|-------|---------|---------|:---:|:---:|:---:|:---:|:---:|",
    ]
    for profile_name, creature_id in CASES:
        creature = content.creatures[creature_id]
        for cover in (False, True):
            cells: list[str] = []
            overall = Tally()
            for party_size, foe_size in SIZES:
                tally = Tally()
                side = 2 if creature.size <= 3 else 3

                def foes(
                    count: int = foe_size, side: int = side, creature: CreatureDef = creature
                ) -> list[Fighter]:
                    return [
                        fighter_from(creature, f"foe{i}", (0, COLUMNS - 1 - side, row))
                        for i, row in enumerate(rows(count, side))
                    ]

                for number in range(fights):
                    party = party_of(PROFILES[profile_name], party_size)
                    battle = fight(content, party, foes, cover, seed + number)
                    tally.add(battle)
                    overall.add(battle)
                cells.append(tally.row()[0])
            _, rounds, hit = overall.row()
            terrain = "muretas" if cover else "aberto"
            name = content.texts[creature.name_key]
            lines.append(
                f"| {profile_name} | {name} | {terrain} | {' | '.join(cells)} | {rounds} | {hit} |"
            )
    return lines


def boss_cases(content: ContentRepository, fights: int, seed: int) -> list[str]:
    lines = [
        "| Chefe | Grupo | 2 | 3 | 4 | 5 | Rodadas |",
        "|-------|-------|:---:|:---:|:---:|:---:|:---:|",
    ]
    for case in BOSSES:
        cells: list[str] = []
        overall = Tally()
        for party_size in (2, 3, 4, 5):
            tally = Tally()

            def foes(case: BossCase = case) -> list[Fighter]:
                phases = tuple(Phase(text_key="sim.phase") for _ in range(case.phases))
                return [
                    Fighter(
                        id="boss",
                        side="foes",
                        size=case.size,
                        square=(0, COLUMNS - 6, ROWS // 2 - 2),
                        limits={"body": 12, "mind": 12, "spirit": 12},
                        aspects=(
                            Aspect("sim.attack", case.attack, frozenset({"strike"})),
                            Aspect("sim.defense", case.defense, frozenset({"block", "dodge"})),
                        ),
                        weapons=(Weapon("sword", case.weapon_level),),
                        armor=case.armor,
                        behavior="hunter",
                        boss=BossState(case.category, phases),  # type: ignore[arg-type]
                    )
                ]

            for number in range(fights):
                party = party_of(PROFILES[case.profile], party_size)
                battle = fight(content, party, foes, False, seed + number)
                tally.add(battle)
                overall.add(battle)
            cells.append(tally.row()[0])
        lines.append(
            f"| {case.category} | {case.profile} | {' | '.join(cells)} | {overall.row()[1]} |"
        )
    lines += [
        "",
        "| Chefe de `data/` | Grupo | 2 | 3 | 4 | 5 | Rodadas |",
        "|-------|-------|:---:|:---:|:---:|:---:|:---:|",
    ]
    for creature_id, profile in DATA_BOSSES:
        creature = content.creatures[creature_id]
        name = content.texts[creature.name_key]
        for known in (False, True):
            flaws = (
                frozenset(f.id for f in creature.boss.flaws)
                if known and creature.boss
                else frozenset()
            )
            cells, overall = [], Tally()
            for party_size in (2, 3, 4, 5):
                tally = Tally()

                def data_foes(
                    creature: CreatureDef = creature, flaws: frozenset[str] = flaws
                ) -> list[Fighter]:
                    return [
                        fighter_from(creature, "boss", (0, COLUMNS - 6, ROWS // 2 - 2), known=flaws)
                    ]

                for number in range(fights):
                    party = party_of(PROFILES[profile], party_size)
                    battle = fight(content, party, data_foes, False, seed + number)
                    tally.add(battle)
                    overall.add(battle)
                win, rounds, _ = tally.row()
                cells.append(f"{win} em {rounds}")
            label = f"{name}, Defeitos {'conhecidos' if known else 'escondidos'}"
            lines.append(f"| {label} | {profile} | {' | '.join(cells)} | {overall.row()[1]} |")
    return lines


def band_cases(content: ContentRepository, fights: int, seed: int) -> list[str]:
    """Os bandos de `DATA_BANDS` como estão nos dados, contra o grupo do começo."""
    lines = [
        "| Bando de `data/` | 1 | 2 | 3 | Rodadas |",
        "|-------|:---:|:---:|:---:|:---:|",
    ]
    for band_id in DATA_BANDS:
        creatures = [content.creatures[m.creature] for m in content.encounters[band_id].members]
        side = max(2 if c.size <= 3 else 3 for c in creatures)

        def foes(creatures: list[CreatureDef] = creatures, side: int = side) -> list[Fighter]:
            return [
                fighter_from(creature, f"foe{i}", (0, COLUMNS - 1 - side, row))
                for i, (creature, row) in enumerate(
                    zip(creatures, rows(len(creatures), side), strict=True)
                )
            ]

        cells, overall = [], Tally()
        for party_size in (1, 2, 3):
            tally = Tally()
            for number in range(fights):
                party = party_of(PROFILES["começo"], party_size)
                battle = fight(content, party, foes, False, seed + number)
                tally.add(battle)
                overall.add(battle)
            win, rounds, _ = tally.row()
            cells.append(f"{win} em {rounds}")
        lines.append(f"| {band_id} | {' | '.join(cells)} | {overall.row()[1]} |")
    return lines


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--fights", type=int, default=300)
    parser.add_argument("--seed", type=int, default=1)
    parser.add_argument("--bosses", action="store_true", help="só os chefes")
    parser.add_argument("--bands", action="store_true", help="só os bandos de data/")
    args = parser.parse_args(argv)
    content = load(ROOT / "data")
    if args.bands:
        lines = band_cases(content, args.fights, args.seed)
    else:
        lines = [] if args.bosses else common_cases(content, args.fights, args.seed)
        lines += ["", *boss_cases(content, args.fights, args.seed)]
        lines += ["", *band_cases(content, args.fights, args.seed)]
    sys.stdout.write("\n".join(lines) + "\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
