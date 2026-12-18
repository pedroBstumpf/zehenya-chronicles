"""Aplicar Poder, duração das Condições e barras de Limite (docs/06 §2, docs/09).

As funções não alteram nada: recebem as Condições de alguém e devolvem as novas.
"""

import math
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, replace
from typing import Literal

from zehenya.domain.labels import Condition, ConditionDef, LimitName

Conditions = tuple[Condition, ...]
Defs = Mapping[str, ConditionDef]

# Uma Condição vai do Nível 1 ao 12 (livro, p. 41, subentendido; docs/09).
MAX_LEVEL = 12


def split_power(power: int, shares: Sequence[float]) -> list[int]:
    """Reparte o Poder pela divisão padrão da ação; a sobra vai para os primeiros."""
    levels = [math.floor(max(power, 0) * share) for share in shares]
    for i in range(max(power, 0) - sum(levels)):
        levels[i % len(levels)] += 1
    return levels


def afflict(
    conditions: Conditions,
    definition: str,
    level: int,
    defs: Defs,
    extra_tags: frozenset[str] = frozenset(),
) -> Conditions:
    """Cada ponto de Poder vira 1 Nível, até o 12. A mesma Condição de novo é outra, à parte.

    Opostas se consomem ao chegar: os Níveis da menor saem da maior, e só a sobra fica
    (Pedro, 17/12/2026). A que chega gasta as opostas presentes, uma a uma, na ordem.
    Uma positiva que já está não vira outra: fica a de Nível maior (proposta).
    """
    if level <= 0:
        return conditions
    if defs[definition].positive:
        for index, present in enumerate(conditions):
            if present.definition == definition and present.extra_tags == extra_tags:
                renewed = replace(present, level=min(max(present.level, level), MAX_LEVEL))
                return (*conditions[:index], renewed, *conditions[index + 1 :])
    opposite = defs[definition].opposite
    kept: list[Condition] = []
    for present in conditions:
        if level > 0 and present.definition == opposite:
            spent = min(level, present.level)
            level -= spent
            if present.level > spent:
                kept.append(replace(present, level=present.level - spent))
        else:
            kept.append(present)
    if level > 0:
        kept.append(Condition(definition, min(level, MAX_LEVEL), extra_tags))
    return tuple(kept)


def treat(conditions: Conditions, index: int, power: int) -> Conditions:
    """Cada ponto de Poder tira 1 Nível da Condição; no zero, ela some."""
    target = conditions[index]
    left = target.level - power
    kept = (replace(target, level=left),) if left > 0 else ()
    return (*conditions[:index], *kept, *conditions[index + 1 :])


def end_round(conditions: Conditions, defs: Defs) -> Conditions:
    """Fim da rodada: as passageiras perdem 1 Nível; as Crescentes por rodada pioram."""
    return _tick(conditions, defs, "round")


def end_period(conditions: Conditions, defs: Defs) -> Conditions:
    """Fim do período do dia, fora do combate: vale uma rodada para as passageiras."""
    return _tick(conditions, defs, "period")


@dataclass(frozen=True)
class LimitBar:
    """Uma barra de Limite. A tela mostra `remaining`: começa no teto e desce."""

    cap: int
    used: int

    @property
    def remaining(self) -> int:
        return max(self.cap - self.used, 0)

    @property
    def reached(self) -> bool:
        """Chegar a 0 é alcançar o Limite: leva à Rolagem de Morte."""
        return self.used >= self.cap


def limit_bar(limit: LimitName, base: int, conditions: Conditions, defs: Defs) -> LimitBar:
    """As negativas que danificam o Limite enchem a barra; a maior positiva aumenta o teto.

    As positivas não se somam: só a de Nível mais alto passa o teto do máximo.
    """
    boost, used = 0, 0
    for condition in conditions:
        definition = defs[condition.definition]
        if definition.limit != limit or not definition.affects_bar:
            continue
        if definition.positive:
            boost = max(boost, condition.level)
        else:
            used += condition.level
    return LimitBar(base + boost, used)


def _tick(conditions: Conditions, defs: Defs, clock: Literal["round", "period"]) -> Conditions:
    """As passageiras perdem 1 Nível e somem no zero; as a tratar esperam o tratamento."""
    result: list[Condition] = []
    for condition in conditions:
        definition = defs[condition.definition]
        level = condition.level
        if definition.duration == "fades":
            level -= 1
        elif definition.growth is not None and definition.growth.every == clock:
            level = min(level + definition.growth.amount, MAX_LEVEL)
        if level > 0:
            result.append(replace(condition, level=level))
    return tuple(result)
