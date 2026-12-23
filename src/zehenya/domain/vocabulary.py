"""Condições (`when`) e efeitos que o conteúdo compartilha (docs/07).

Costumes, Defeitos, eventos, diálogos, missões, mapas e itens usam o mesmo
vocabulário. Aqui estão os tipos básicos; os outros entram quando duas peças de
conteúdo precisarem deles.
"""

from collections.abc import Iterable, Mapping
from typing import Annotated, Literal

from pydantic import Field

from zehenya.domain.characters import receive
from zehenya.domain.goals import GoalBook, GoalEvent, mark
from zehenya.domain.items import ItemDef
from zehenya.domain.labels import Definition
from zehenya.domain.state import GameState


class HasFlag(Definition):
    type: Literal["has_flag"]
    flag: str


class NotFlag(Definition):
    type: Literal["not_flag"]
    flag: str


class HasBackground(Definition):
    """Alguém do grupo tem o Background: a fala reage ao passado (docs/06 §12)."""

    type: Literal["has_background"]
    background: str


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


When = Annotated[
    HasFlag | NotFlag | HasBackground | AllOf | AnyOf | Not, Field(discriminator="type")
]

# As três citam `When`, que só existe agora.
for _model in (AllOf, AnyOf, Not):
    _model.model_rebuild()


def holds(when: When, state: GameState) -> bool:
    match when:
        case HasFlag():
            return when.flag in state.flags
        case NotFlag():
            return when.flag not in state.flags
        case HasBackground():
            return any(
                pick.id == when.background for member in state.party for pick in member.backgrounds
            )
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


class MarkGoal(Definition):
    """Conta um fato aos Objetivos do grupo (docs/06 §5): `clue` com o id do segredo marca
    quem quer descobri-lo. Serve aos sistemas da Fase 3: missões, Laços, Postura."""

    type: Literal["mark_goal"]
    event: GoalEvent
    target: str


class GiveItem(Definition):
    """Um item para o grupo: entra na mochila do protagonista (`characters.receive`)."""

    type: Literal["give_item"]
    item: str


Effect = Annotated[SetFlag | ClearFlag | MarkGoal | GiveItem, Field(discriminator="type")]


def apply_effects(
    effects: Iterable[Effect],
    state: GameState,
    goals: GoalBook | None = None,
    items: Mapping[str, ItemDef] | None = None,
) -> GameState:
    """Aplica os efeitos em ordem e devolve o estado novo. `goals`: os modelos de Objetivo,
    que o `mark_goal` precisa; `items`, as Cartas de Item, que o `give_item` precisa."""
    for effect in effects:
        match effect:
            case SetFlag():
                state = state.model_copy(update={"flags": state.flags | {effect.flag}})
            case ClearFlag():
                state = state.model_copy(update={"flags": state.flags - {effect.flag}})
            case MarkGoal():
                if goals is None:
                    raise ValueError("mark_goal precisa dos modelos de Objetivo")
                party = tuple(mark(c, effect.event, effect.target, goals) for c in state.party)
                state = state.model_copy(update={"party": party})
            case GiveItem():
                if items is None:
                    raise ValueError("give_item precisa das Cartas de Item")
                party = receive(state.party, [effect.item], items)
                state = state.model_copy(update={"party": party})
    return state
