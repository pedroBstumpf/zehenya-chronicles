"""Condições (`when`) e efeitos que o conteúdo compartilha (docs/07).

Costumes, Defeitos, eventos, diálogos, missões, mapas e itens usam o mesmo
vocabulário. Aqui estão os tipos básicos; os outros entram quando duas peças de
conteúdo precisarem deles.
"""

from collections.abc import Iterable
from typing import Annotated, Literal

from pydantic import Field

from zehenya.domain.labels import Definition
from zehenya.domain.state import GameState


class HasFlag(Definition):
    type: Literal["has_flag"]
    flag: str


class NotFlag(Definition):
    type: Literal["not_flag"]
    flag: str


class AllOf(Definition):
    """Vale se todas valem. Vazia, vale."""

    type: Literal["all_of"]
    conditions: tuple["When", ...]


class AnyOf(Definition):
    """Vale se alguma vale. Vazia, não vale."""

    type: Literal["any_of"]
    conditions: tuple["When", ...]


class Not(Definition):
    type: Literal["not"]
    condition: "When"


When = Annotated[HasFlag | NotFlag | AllOf | AnyOf | Not, Field(discriminator="type")]

# As três citam `When`, que só existe agora.
for _model in (AllOf, AnyOf, Not):
    _model.model_rebuild()


def holds(when: When, state: GameState) -> bool:
    match when:
        case HasFlag():
            return when.flag in state.flags
        case NotFlag():
            return when.flag not in state.flags
        case AllOf():
            return all(holds(c, state) for c in when.conditions)
        case AnyOf():
            return any(holds(c, state) for c in when.conditions)
        case Not():
            return not holds(when.condition, state)


class SetFlag(Definition):
    type: Literal["set_flag"]
    flag: str


class ClearFlag(Definition):
    type: Literal["clear_flag"]
    flag: str


Effect = Annotated[SetFlag | ClearFlag, Field(discriminator="type")]


def apply_effects(effects: Iterable[Effect], state: GameState) -> GameState:
    """Aplica os efeitos em ordem e devolve o estado novo."""
    flags = set(state.flags)
    for effect in effects:
        match effect:
            case SetFlag():
                flags.add(effect.flag)
            case ClearFlag():
                flags.discard(effect.flag)
    return state.model_copy(update={"flags": frozenset(flags)})
