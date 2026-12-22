"""Lutadores e livro de regras para os testes do combate, com os dados reais de `data/`."""

from dataclasses import replace
from functools import cache
from pathlib import Path
from typing import Any

from zehenya.content.loader import combat_book, load
from zehenya.domain.aspects import Aspect
from zehenya.domain.combat import Battle, CombatBook, Fighter, Side, Weapon
from zehenya.domain.grid import CombatGrid, Square
from zehenya.domain.rng import Rng

ROOT = Path(__file__).resolve().parents[2]
LIMITS = {"body": 12, "mind": 12, "spirit": 12}


@cache
def full_book() -> CombatBook:
    """O livro inteiro, com a Rolagem de Morte de quem cai (`test_death.py`)."""
    return combat_book(load(ROOT / "data"))


@cache
def book() -> CombatBook:
    """O livro sem a Rolagem de Morte: quem cai só sai da luta, e os dados combinados dos
    testes não precisam contar os três da Sorte."""
    return replace(full_book(), death=None)


def fighter(
    fighter_id: str,
    square: Square,
    *,
    side: Side = "party",
    strike: int = 6,
    defense: int = 4,
    talk: int = 0,
    weapon: str = "sword",
    level: int = 1,
    size: int = 3,
    **fields: Any,
) -> Fighter:
    """Um lutador com um Aspecto de ataque, um de defesa e, se `talk`, um de falar."""
    aspects = [
        Aspect("test.attack", strike, frozenset({"strike", "shoot"})),
        Aspect("test.defense", defense, frozenset({"block", "dodge", "resist"})),
    ]
    if talk:
        aspects.append(Aspect("test.talk", talk, frozenset({"talk"})))
    return Fighter(
        id=fighter_id,
        side=side,
        size=size,
        square=square,
        limits=dict(LIMITS) | fields.pop("limits", {}),
        aspects=tuple(a for a in aspects if a.level > 0),
        weapons=fields.pop("weapons", (Weapon(weapon, level),)),
        **fields,
    )


def foe(fighter_id: str, square: Square, **fields: Any) -> Fighter:
    return fighter(fighter_id, square, side="foes", **fields)


def battle(*fighters: Fighter, rng: Rng, grid: CombatGrid | None = None, **options: Any) -> Battle:
    return Battle(fighters, grid or CombatGrid.open(20, 12), book(), rng, **options)
