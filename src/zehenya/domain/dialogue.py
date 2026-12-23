"""Diálogos com condições (docs/08, "Diálogo"; docs/07, "Condições e efeitos").

Um diálogo é uma rede de **nós**. Cada nó tem uma fala e até 4 escolhas.

- **A fala** muda com o estado sem diálogo novo: entre as `lines`, vale a primeira
  cujas condições valem. A última não tem condição, para sempre haver uma.
- **Uma escolha** aparece se as condições dela valem. Se não valem, ela some, salvo
  se tiver `unavailable_key`: aí aparece apagada, com o motivo, porque ensina algo
  ("Abram o baú primeiro").
- Escolher aplica os `effects` e vai ao nó `next`; sem `next`, a conversa acaba. Nó
  sem escolhas também é um fim.

`problems` confere o que o `check_content` pede: todo nó se alcança do começo e chega
a um fim. Rolagem nas escolhas chega com a conversa da F3-02.
"""

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from typing import Self

from pydantic import Field, model_validator

from zehenya.domain.goals import GoalBook
from zehenya.domain.items import ItemDef
from zehenya.domain.labels import Definition, Entry
from zehenya.domain.state import GameState
from zehenya.domain.vocabulary import Effect, When, apply_effects, holds

MAX_CHOICES = 4


class Line(Definition):
    text_key: str
    when: tuple[When, ...] = ()


class Choice(Definition):
    text_key: str
    when: tuple[When, ...] = ()
    unavailable_key: str | None = None
    effects: tuple[Effect, ...] = ()
    next: str | None = None


class Node(Definition):
    id: str
    lines: tuple[Line, ...] = Field(min_length=1)
    choices: tuple[Choice, ...] = Field(default=(), max_length=MAX_CHOICES)

    @model_validator(mode="after")
    def _always_a_line(self) -> Self:
        if self.lines[-1].when:
            raise ValueError("a última fala não tem condição: sempre há o que dizer")
        return self


class DialogueDef(Entry):
    """Uma conversa de `data/dialogues/`, com o nó por onde começa."""

    start: str
    nodes: tuple[Node, ...] = Field(min_length=1)

    @model_validator(mode="after")
    def _links(self) -> Self:
        ids = [node.id for node in self.nodes]
        repeated = sorted({i for i in ids if ids.count(i) > 1})
        if repeated:
            raise ValueError(f"nó repetido: {', '.join(repeated)}")
        cited = [self.start, *(c.next for n in self.nodes for c in n.choices if c.next)]
        missing = [i for i in dict.fromkeys(cited) if i not in ids]
        if missing:
            raise ValueError(f"nó que não existe: {', '.join(repr(i) for i in missing)}")
        return self

    def node(self, node_id: str) -> Node:
        return next(node for node in self.nodes if node.id == node_id)


@dataclass(frozen=True)
class Shown:
    """Uma escolha na tela: o índice dela no nó e, se indisponível, o motivo."""

    index: int
    text_key: str
    unavailable_key: str | None = None


class Conversation:
    """Uma conversa em andamento. `node` é None quando ela acabou. `goals`: os modelos de
    Objetivo, para uma escolha com `mark_goal`; `items`, as Cartas de Item, para o
    `give_item`."""

    def __init__(
        self,
        dialogue: DialogueDef,
        goals: GoalBook | None = None,
        items: Mapping[str, ItemDef] | None = None,
    ) -> None:
        self.dialogue = dialogue
        self.node: str | None = dialogue.start
        self._goals = goals
        self._items = items

    @property
    def over(self) -> bool:
        return self.node is None

    def line(self, state: GameState) -> str:
        """A chave da fala do nó, a primeira cujas condições valem."""
        node = self._current()
        return next(line.text_key for line in node.lines if _all(line.when, state))

    def choices(self, state: GameState) -> list[Shown]:
        shown = []
        for index, choice in enumerate(self._current().choices):
            if _all(choice.when, state):
                shown.append(Shown(index, choice.text_key))
            elif choice.unavailable_key is not None:
                shown.append(Shown(index, choice.text_key, choice.unavailable_key))
        return shown

    def choose(self, index: int, state: GameState) -> GameState:
        """Escolhe pelo índice no nó. Indisponível, não muda nada."""
        choice = self._current().choices[index]
        if not _all(choice.when, state):
            return state
        self.node = choice.next
        return apply_effects(choice.effects, state, self._goals, self._items)

    def end(self) -> None:
        self.node = None

    def _current(self) -> Node:
        if self.node is None:
            raise ValueError("a conversa acabou")
        return self.dialogue.node(self.node)


def problems(dialogue: DialogueDef) -> list[str]:
    """Nós fora do alcance do começo, ou de onde não se chega a um fim."""
    following = {node.id: [c.next for c in node.choices if c.next] for node in dialogue.nodes}
    reached = {dialogue.start}
    frontier = [dialogue.start]
    while frontier:
        for nxt in following[frontier.pop()]:
            if nxt not in reached:
                reached.add(nxt)
                frontier.append(nxt)
    # Chega a um fim: é um fim, ou leva a quem chega. Repete até nada mudar.
    ends = {
        node.id
        for node in dialogue.nodes
        if not node.choices or any(c.next is None for c in node.choices)
    }
    grew = True
    while grew:
        grew = False
        for node_id, nexts in following.items():
            if node_id not in ends and any(n in ends for n in nexts):
                ends.add(node_id)
                grew = True
    found = []
    for node in dialogue.nodes:
        if node.id not in reached:
            found.append(f"o nó '{node.id}' não se alcança do começo")
        elif node.id not in ends:
            found.append(f"o nó '{node.id}' não chega a um fim")
    return found


def _all(conditions: Sequence[When], state: GameState) -> bool:
    return all(holds(when, state) for when in conditions)
