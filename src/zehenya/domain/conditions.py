"""Aplicar Poder, duração das Condições e barras de Limite (docs/06 §2, docs/09).

As funções não alteram nada: recebem as Condições de alguém e devolvem as novas.
"""

import math
from collections.abc import Collection, Mapping, Sequence
from dataclasses import dataclass, replace

from zehenya.domain.labels import Condition, ConditionDef, Duration, LimitName

Conditions = tuple[Condition, ...]
Defs = Mapping[str, ConditionDef]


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
    """Cada ponto de Poder vira 1 Nível. A mesma Condição de novo é outra, à parte."""
    if level <= 0:
        return conditions
    rounds = level if defs[definition].duration == "rounds" else None
    return (*conditions, Condition(definition, level, extra_tags, rounds))


def treat(conditions: Conditions, index: int, power: int) -> Conditions:
    """Cada ponto de Poder tira 1 Nível da Condição; no zero, ela some."""
    target = conditions[index]
    left = target.level - power
    kept = (replace(target, level=left),) if left > 0 else ()
    return (*conditions[:index], *kept, *conditions[index + 1 :])


def end_round(conditions: Conditions, defs: Defs) -> Conditions:
    """Fim da rodada: as de rodada contam uma a menos; as Crescentes por rodada pioram."""
    result: list[Condition] = []
    for condition in conditions:
        if defs[condition.definition].duration == "rounds":
            left = (condition.rounds_left or condition.level) - 1
            if left > 0:
                result.append(replace(condition, rounds_left=left))
        else:
            result.append(_grown(condition, defs, "round"))
    return tuple(result)


def end_period(conditions: Conditions, defs: Defs) -> Conditions:
    """Fim do período do dia: as Crescentes por período pioram."""
    return tuple(_grown(condition, defs, "period") for condition in conditions)


def end_scene(conditions: Conditions, defs: Defs) -> Conditions:
    """Fim da Cena: somem as de Cena e as de rodada, que só contam dentro dela."""
    return _without(conditions, defs, {"rounds", "scene"})


def rest(conditions: Conditions, defs: Defs) -> Conditions:
    """Dormir: somem as de Descanso, e também as de Cena e de rodada."""
    return _without(conditions, defs, {"rounds", "scene", "rest"})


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
    """As negativas do Limite enchem a barra; as positivas ligadas a ele aumentam o teto."""
    cap, used = base, 0
    for condition in conditions:
        definition = defs[condition.definition]
        if definition.limit != limit:
            continue
        if definition.positive:
            cap += condition.level
        else:
            used += condition.level
    return LimitBar(cap, used)


def _grown(condition: Condition, defs: Defs, clock: str) -> Condition:
    growth = defs[condition.definition].growth
    if growth is None or growth.every != clock:
        return condition
    return replace(condition, level=condition.level + growth.amount)


def _without(conditions: Conditions, defs: Defs, durations: Collection[Duration]) -> Conditions:
    return tuple(c for c in conditions if defs[c.definition].duration not in durations)
