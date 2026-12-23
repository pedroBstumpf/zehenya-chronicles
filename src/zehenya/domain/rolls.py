"""Rolagem de Poder e Rolagem de Sorte (docs/06 §2 e §9)."""

import math
from collections import Counter
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from enum import StrEnum
from functools import cache
from itertools import product
from typing import Literal

from zehenya.domain.labels import Condition, ConditionDef, Situation, TagDef
from zehenya.domain.rng import Rng

# Poder abaixo disto conta como isto (Pedro, 16/12/2026; docs/06 §2).
MIN_POWER = 2
# Somam-se sempre dois dados; o chefe rola mais e fica com os maiores (docs/09, "Chefes").
KEPT_DICE = 2
SIDES = 12


class Outcome(StrEnum):
    CRITICAL_FAILURE = "critical_failure"
    FAILURE = "failure"
    PARTIAL = "partial"
    SUCCESS = "success"
    CRITICAL_SUCCESS = "critical_success"


def outcome_of(total: int) -> Outcome:
    """O grau do resultado pelo total de 2d12 + Poder."""
    if total <= 6:
        return Outcome.CRITICAL_FAILURE
    if total <= 12:
        return Outcome.FAILURE
    if total <= 18:
        return Outcome.PARTIAL
    if total <= 23:
        return Outcome.SUCCESS
    return Outcome.CRITICAL_SUCCESS


def power_result(outcome: Outcome, power: int, *, minimum: int = MIN_POWER) -> int:
    """O que o Poder vira em cada grau. Negativo: quem rolou recebe uma Condição desse Nível.

    `minimum` é o piso do Poder; a magia não tem piso (docs/06 §14).
    """
    if outcome is Outcome.CRITICAL_FAILURE:
        return -max(abs(power), minimum)
    if outcome is Outcome.FAILURE:
        return 0
    power = max(power, minimum)
    if outcome is Outcome.PARTIAL:
        return math.ceil(power / 2)
    if outcome is Outcome.SUCCESS:
        return power
    return 2 * power


def final_power(outcome: Outcome, result: int, boosts: int) -> int:
    """Soma os Rótulos de item que só reforçam o efeito. Sem efeito, nada a reforçar."""
    worked = outcome in (Outcome.PARTIAL, Outcome.SUCCESS, Outcome.CRITICAL_SUCCESS)
    return result + boosts if worked else result


@dataclass(frozen=True)
class PowerRoll:
    dice: tuple[int, ...]
    power: int
    total: int
    outcome: Outcome
    result: int


def kept_sum(dice: Sequence[int]) -> int:
    """A soma dos dois maiores dados."""
    return sum(sorted(dice)[-KEPT_DICE:])


def roll_power(power: int, rng: Rng, dice: int = KEPT_DICE) -> PowerRoll:
    """2d12 + Poder. Com `dice` maior, rola mais d12 e soma os dois maiores."""
    faces = rng.roll(dice, SIDES)
    total = kept_sum(faces) + power
    outcome = outcome_of(total)
    return PowerRoll(faces, power, total, outcome, power_result(outcome, power))


@cache
def sum_odds(dice: int = KEPT_DICE) -> tuple[tuple[int, float], ...]:
    """A chance de cada soma dos dois maiores de `dice` d12, em ordem."""
    counts = Counter(kept_sum(faces) for faces in product(range(1, SIDES + 1), repeat=dice))
    whole = SIDES**dice
    return tuple((total, counts[total] / whole) for total in sorted(counts))


@cache
def outcome_odds(modifier: int, dice: int = KEPT_DICE) -> tuple[tuple[Outcome, float], ...]:
    """A chance de cada grau com `modifier` somado aos dados: a prévia e a IA usam."""
    chances = dict.fromkeys(Outcome, 0.0)
    for total, chance in sum_odds(dice):
        chances[outcome_of(total + modifier)] += chance
    return tuple((outcome, chance) for outcome, chance in chances.items() if chance)


def advantage_bonus(steps: int, *, cap: int, size_steps: int = 0) -> int:
    """±2 por passo, até o teto; os passos de Tamanho ficam fora do teto."""
    return max(-cap, min(cap, 2 * steps)) + 2 * size_steps


TermKind = Literal[
    "aspect",
    "condition",
    "flaw",
    "weakness",
    "item",
    "bond",
    "species",
    "background",
    "title",
    "advantage",
    "ability",
]


@dataclass(frozen=True)
class Term:
    """Uma parcela do Poder, para a prévia mostrar a conta."""

    kind: TermKind
    key: str
    value: int


@dataclass(frozen=True)
class PowerSum:
    terms: tuple[Term, ...]

    @property
    def power(self) -> int:
        return sum(term.value for term in self.terms)


def build_power(
    situation: Situation,
    *,
    conditions: Sequence[Condition],
    condition_defs: Mapping[str, ConditionDef],
    tag_defs: Mapping[str, TagDef],
    aspects: Sequence[Term] = (),
    flaws: Sequence[Term] = (),
    others: Sequence[Term] = (),
    advantage: int = 0,
) -> PowerSum:
    """Soma o Poder de uma rolagem.

    - `aspects`: no máximo dois.
    - Condições: todas as que pesam nesta situação, pelas tags. Positivas somam,
      negativas subtraem; as opostas já se consumiram ao chegar.
    - `flaws`: os Defeitos que cabem na Cena ou na ação, com o Nível positivo. Todos subtraem.
    - `others`: item que ajuda, Laço, Espécie e Título, já com o sinal.
    """
    if len(aspects) > 2:
        raise ValueError("No máximo dois Aspectos por rolagem")
    terms = list(aspects)
    for condition in conditions:
        if any(situation in tag_defs[t].situations for t in condition.tags(condition_defs)):
            sign = 1 if condition_defs[condition.definition].positive else -1
            terms.append(Term("condition", condition.definition, sign * condition.level))
    terms.extend(Term("flaw", flaw.key, -flaw.value) for flaw in flaws)
    terms.extend(others)
    if advantage:
        terms.append(Term("advantage", "advantage", advantage))
    return PowerSum(tuple(terms))


def luck_value(face: int) -> int:
    """Cada dado da Sorte é lido sozinho: 1 ou 2 vale -2, 3 ou 4 vale 0, 5 ou 6 vale +2."""
    if face <= 2:
        return -2
    if face <= 4:
        return 0
    return 2


@dataclass(frozen=True)
class LuckRoll:
    dice: tuple[int, ...]
    points: int


def roll_luck(rng: Rng) -> LuckRoll:
    """3d6, de -6 a +6 Pontos de Sorte."""
    dice = rng.roll(3, 6)
    return LuckRoll(dice, sum(luck_value(face) for face in dice))
