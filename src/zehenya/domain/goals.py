"""Objetivos (docs/06 §5, "Objetivo e Realização"), com os modelos de `data/goals/`.

Cada Tema tem um Objetivo (`characters.Goal`): um modelo, um alvo e o nome que o jogador
deu. Os sistemas do jogo contam o que aconteceu como **eventos** (`GoalEvent`) com um
sujeito: `aspect_level` com `swordsman` quando o Espadachim sobe. O modelo diz, nos dados,
que eventos marcam Avanço e quais marcam Abandono; o alvo do Objetivo tem de ser o sujeito.

A trilha vai de `-marks` a `+marks`: Avanço soma 1, Abandono tira 1. Num dos extremos o
Objetivo está completo e espera a Realização (`evolution.py`).

Um modelo cujo sistema ainda não existe tem `waits_key` e aparece apagado, como os Rótulos
de Estória: ninguém escolhe um Objetivo que não teria como andar.
"""

from collections.abc import Mapping
from dataclasses import dataclass
from typing import Annotated, Literal, Self

from pydantic import Field, model_validator

from zehenya.domain.characters import Character, Goal
from zehenya.domain.labels import Entry

GoalTarget = Literal["aspect", "place", "person", "enemy", "secret", "possession", "debt"]
"""O tipo de alvo de cada modelo."""

LISTED: frozenset[GoalTarget] = frozenset({"aspect"})
"""Os alvos que o jogo já sabe listar (`evolution.goal_targets`). Um modelo com outro alvo
precisa de `waits_key` até o sistema dele chegar; o `check_content.py` confere."""

GoalEvent = Literal[
    # Dominar Aspecto.
    "aspect_level",
    "teacher_found",
    "training_dropped",
    # Ser alguém num lugar.
    "standing_up",
    "quest_done",
    "crime",
    "quest_failed",
    # Proteger alguém.
    "bond_up",
    "danger_averted",
    "left_in_danger",
    "promise_broken",
    # Derrotar um inimigo e descobrir um segredo.
    "clue",
    "servant_defeated",
    "confrontation",
    "pact",
    "lied",
    "clue_sold",
    # Possuir uma montaria ou item raro.
    "saved_up",
    "bargained",
    "bought",
    "big_spend",
    # Pagar uma dívida de honra.
    "amends",
    "repeated_wrong",
]
"""Os fatos que os sistemas contam aos Objetivos. Quem os emite: o Treino, hoje; os
sistemas da Fase 3, pelo efeito `mark_goal` (`vocabulary.py`)."""

Side = Literal["advance", "abandon"]


class GoalDef(Entry):
    """Um modelo de Objetivo. `points`: os pontos do Tema que a Realização pode criar, pela
    grandeza do Objetivo (docs/06 §5)."""

    name_key: str
    text_key: str
    target: GoalTarget
    advance: tuple[GoalEvent, ...] = Field(min_length=1)
    abandon: tuple[GoalEvent, ...] = Field(min_length=1)
    points: Annotated[int, Field(ge=2, le=9)]
    waits_key: str | None = None

    @model_validator(mode="after")
    def _apart(self) -> Self:
        if set(self.advance) & set(self.abandon):
            raise ValueError("advance e abandon: um evento marca um lado só")
        return self


@dataclass(frozen=True)
class GoalBook:
    """Os modelos e quantos marcos levam a um extremo da trilha."""

    models: Mapping[str, GoalDef]
    marks: int


def completed(goal: Goal | None, marks: int) -> Side | None:
    """O lado em que o Objetivo se completou, ou None se ainda anda (ou não há)."""
    if goal is None:
        return None
    if goal.track >= marks:
        return "advance"
    if goal.track <= -marks:
        return "abandon"
    return None


def mark(character: Character, event: GoalEvent, subject: str, book: GoalBook) -> Character:
    """O evento marca os Objetivos que o aceitam e cujo alvo é `subject`. Um Objetivo
    completo espera a Realização e não anda mais."""
    themes = list(character.themes)
    for index, theme in enumerate(themes):
        goal = theme.goal
        if goal is None or goal.target != subject or completed(goal, book.marks):
            continue
        model = book.models[goal.model]
        step = 1 if event in model.advance else -1 if event in model.abandon else 0
        if step:
            moved = goal.model_copy(update={"track": goal.track + step})
            themes[index] = theme.model_copy(update={"goal": moved})
    return character.model_copy(update={"themes": tuple(themes)})
