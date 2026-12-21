"""Combinações de tags: quando uma tag encontra outra, acontece um efeito (docs/06 §1).

Aqui só a reação de um alvo. O que depende do mapa (o fogo que passa de zona em
zona, o raio que salta, a explosão em volta) fica no combate: a reação só diz que
aconteceu, com os números de `jump` e `burst`.
"""

from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass
from typing import Annotated, Literal, Self

from pydantic import Field, model_validator

from zehenya.domain.conditions import afflict
from zehenya.domain.labels import Condition, ConditionDef, Definition, Entry


class ApplyCondition(Definition):
    """Aplica uma Condição. `"present"` usa o Nível da Condição encontrada."""

    type: Literal["apply_condition"]
    condition: str
    level: int | Literal["present"]


class RemoveCondition(Definition):
    type: Literal["remove_condition"]
    condition: str


class AddPresentLevel(Definition):
    """Soma ao Poder o Nível da Condição encontrada, como o raio no Molhado."""

    type: Literal["add_present_level"]


class GainAdvantage(Definition):
    type: Literal["advantage"]
    steps: int


class IgnoreArmor(Definition):
    """A armadura do alvo não soma na Reação, como o raio no metal."""

    type: Literal["ignore_armor"]


class InvertItem(Definition):
    """O Rótulo do item da ação subtrai em vez de somar: ferramenta errada, como corte na pedra."""

    type: Literal["invert_item"]


class Jump(Definition):
    """Salta para os outros que têm a tag encontrada, a até `squares` quadrados, com
    `scale` do Poder, como o raio de molhado em molhado."""

    type: Literal["jump"]
    squares: Annotated[int, Field(ge=1)]
    scale: Annotated[float, Field(gt=0, lt=1)]


class Burst(Definition):
    """Explode: Ameaça de `power`, com `tags`, em volta, a até `area` quadrados. O que
    sobra da Reação vira `condition`. Um objeto que explode some."""

    type: Literal["burst"]
    area: Annotated[int, Field(ge=1)]
    power: Annotated[int, Field(ge=1)]
    tags: tuple[str, ...] = ()
    condition: str


Effect = Annotated[
    ApplyCondition
    | RemoveCondition
    | AddPresentLevel
    | GainAdvantage
    | IgnoreArmor
    | InvertItem
    | Jump
    | Burst,
    Field(discriminator="type"),
]


class Combination(Entry):
    """`incoming` vem da ação; `present` está no alvo. Sem `present`, vale para qualquer um."""

    incoming: str
    present: str | None = None
    priority: int = 0
    spreads: bool = False
    effects: tuple[Effect, ...]
    reason_key: str

    @model_validator(mode="after")
    def _present_level_needs_present(self) -> Self:
        uses_level = any(
            isinstance(e, AddPresentLevel | Jump)
            or (isinstance(e, ApplyCondition) and e.level == "present")
            for e in self.effects
        )
        if uses_level and self.present is None:
            raise ValueError("o Nível de present exige uma tag em present")
        return self


@dataclass(frozen=True)
class JumpTo:
    """Para onde a ação salta: quem tem `tag`, a até `squares`, com `scale` do Poder."""

    tag: str
    squares: int
    scale: float


@dataclass(frozen=True)
class Reaction:
    """Como um alvo reagiu a uma ação. O combate lê `ignore_armor`, `item_inverted`,
    `jump` e `burst`."""

    fired: tuple[str, ...]
    conditions: tuple[Condition, ...]
    power_bonus: int
    advantage_steps: int
    ignore_armor: bool = False
    item_inverted: bool = False
    jump: JumpTo | None = None
    burst: Burst | None = None


def react(
    incoming: Iterable[str],
    tags: Iterable[str],
    conditions: Sequence[Condition],
    combinations: Sequence[Combination],
    condition_defs: Mapping[str, ConditionDef],
) -> Reaction:
    """Aplica as combinações que valem, na ordem de `priority` e depois de `id`.

    `incoming` são as tags da ação; `tags`, as fixas do alvo (natureza, equipamento,
    zonas); as das Condições entram sozinhas. Cada combinação vale no máximo uma vez
    por alvo. Uma tag criada agora só dispara outra combinação se veio de uma com
    `spreads`.
    """
    action, fixed = frozenset(incoming), frozenset(tags)
    current = tuple(conditions)

    def present_tags() -> frozenset[str]:
        return fixed.union(*(c.tags(condition_defs) for c in current))

    allowed = set(present_tags())
    fired: list[str] = []
    power_bonus = advantage_steps = 0
    ignore_armor = item_inverted = False
    jump: JumpTo | None = None
    burst: Burst | None = None
    ordered = sorted(combinations, key=lambda c: (c.priority, c.id))

    while True:
        now = present_tags()
        combination = next(
            (
                c
                for c in ordered
                if c.id not in fired
                and c.incoming in action
                and (c.present is None or (c.present in now and c.present in allowed))
            ),
            None,
        )
        if combination is None:
            break
        fired.append(combination.id)
        level = max(
            (c.level for c in current if combination.present in c.tags(condition_defs)),
            default=0,
        )
        for effect in combination.effects:
            match effect:
                case ApplyCondition():
                    amount = level if effect.level == "present" else effect.level
                    current = afflict(current, effect.condition, amount, condition_defs)
                case RemoveCondition():
                    current = tuple(c for c in current if c.definition != effect.condition)
                case AddPresentLevel():
                    power_bonus += level
                case GainAdvantage():
                    advantage_steps += effect.steps
                case IgnoreArmor():
                    ignore_armor = True
                case InvertItem():
                    item_inverted = True
                case Jump():
                    jump = JumpTo(combination.present or "", effect.squares, effect.scale)
                case Burst():
                    burst = effect
        if combination.spreads:
            allowed |= present_tags() - now

    return Reaction(
        tuple(fired),
        current,
        power_bonus,
        advantage_steps,
        ignore_armor,
        item_inverted,
        jump,
        burst,
    )
