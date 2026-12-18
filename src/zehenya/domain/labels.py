"""Rótulos, tags e Condições (docs/06 §1, docs/09 "Limites e Condições").

As definições (`TagDef`, `ConditionDef`) vêm de `data/` e não mudam. O estado guarda
só o id da definição e o que muda, como o Nível (docs/07, "Três tipos de dado").
"""

from collections.abc import Mapping
from dataclasses import dataclass, field
from typing import Literal, Self

from pydantic import BaseModel, ConfigDict, model_validator

# As 14 situações em que um Rótulo pode pesar (docs/06 §2, "Os dois Aspectos").
Situation = Literal[
    "strike",
    "shoot",
    "magic",
    "block",
    "dodge",
    "resist",
    "walk",
    "hide",
    "perceive",
    "talk",
    "negotiate",
    "treat",
    "create",
    "study",
]
LimitName = Literal["body", "mind", "spirit"]
# Passageira, a tratar ou Crescente (docs/09, "Limites e Condições").
Duration = Literal["fades", "treat", "growing"]


class Definition(BaseModel):
    """Base das definições lidas de `data/`: imutáveis, e campo desconhecido é erro."""

    model_config = ConfigDict(frozen=True, extra="forbid")


class Entry(Definition):
    """Uma entrada de um arquivo de `data/`: o `id` é único no seu tipo (docs/07)."""

    id: str


class TagDef(Entry):
    """Uma tag. `situations` diz em que rolagens pesa o Rótulo que a carrega."""

    name_key: str
    situations: tuple[Situation, ...] = ()


class Growth(Definition):
    """Quanto uma Condição Crescente piora, e a cada quê."""

    every: Literal["round", "period"]
    amount: int


class ConditionDef(Entry):
    """Uma Condição: de que Limite é, que tags tem e quanto dura.

    `affects_bar` falso: é do Limite, mas não ocupa a barra, como `Molhado`, que não fere.
    `opposite`: a Condição oposta; as duas se consomem ao chegar (docs/09).
    """

    name_key: str
    positive: bool = False
    limit: LimitName | None = None
    affects_bar: bool = True
    tags: tuple[str, ...] = ()
    duration: Duration
    growth: Growth | None = None
    treated_by: tuple[str, ...] = ()
    opposite: str | None = None

    @model_validator(mode="after")
    def _growth_only_when_growing(self) -> Self:
        if (self.duration == "growing") != (self.growth is not None):
            raise ValueError("growth existe só, e sempre, na duração growing")
        return self


@dataclass(frozen=True)
class Condition:
    """Uma Condição sobre alguém.

    `extra_tags` traz o que se decide ao aplicar, como a parte do corpo do ferimento.
    """

    definition: str
    level: int
    extra_tags: frozenset[str] = field(default_factory=frozenset)

    def tags(self, defs: Mapping[str, ConditionDef]) -> frozenset[str]:
        """As tags da definição somadas às desta Condição."""
        return frozenset(defs[self.definition].tags) | self.extra_tags
