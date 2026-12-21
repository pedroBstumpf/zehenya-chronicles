"""Cartas de Item (docs/06 §7): Rótulos, espaço e o que o item faz numa ação.

Todo item é um conjunto de Rótulos, e cada Rótulo entra de um jeito: **ajuda** a
conseguir (soma na rolagem, nas situações dele), **reforça** o efeito (soma no Poder
final) ou **só permite**. Arma, armadura e escudo leem os Rótulos que reforçam: a soma
vira o Nível da arma, a armadura e o escudo do lutador.
"""

from typing import Annotated, Literal, Self

from pydantic import Field, model_validator

from zehenya.domain.labels import Definition, Entry, Situation

Slot = Literal["weapon", "armor", "amulet", "shield"]
LabelMode = Literal["help", "boost", "allow"]
Level = Annotated[int, Field(ge=1, le=6)]


class ItemLabel(Definition):
    """Um Rótulo da Carta. `situations`: onde ajuda, no modo `help`. `tags`: o que leva
    à ação, como o fogo de `Flamejante`."""

    name_key: str
    level: Level
    mode: LabelMode
    situations: tuple[Situation, ...] = ()
    tags: tuple[str, ...] = ()

    @model_validator(mode="after")
    def _situations_only_to_help(self) -> Self:
        if bool(self.situations) != (self.mode == "help"):
            raise ValueError("situations: só, e sempre, no modo help")
        return self


class Treats(Definition):
    """Tratar com o item: tira Níveis da pior Condição negativa com uma destas tags.
    `power`: sem rolar, como a poção `Cura 4`; sem ele, rola-se *tratar* (o Kit)."""

    tags: tuple[str, ...] = Field(min_length=1)
    power: Annotated[int, Field(ge=1)] | None = None


class Throw(Definition):
    """O que o item faz arremessado: a Condição, o lado da área e as tags. `returns`:
    volta à mão, não se gasta."""

    condition: str
    area: Annotated[int, Field(ge=1)] = 1
    tags: tuple[str, ...] = ()
    returns: bool = False


class Trap(Definition):
    """A armadilha armada: a Condição em quem pisa e o lado da área (docs/06 §9)."""

    condition: str
    area: Annotated[int, Field(ge=1)] = 1


class ItemDef(Entry):
    """Uma Carta de Item de `data/items/items.json`.

    `icon`: a imagem da Carta e da mochila. `slot`: o espaço que ocupa equipado.
    `weapon`: o tipo de arma de `weapons.json`. `uses`: os usos do Kit, que se gastam.
    `trade`: o ofício do Kit; `tool_for`, as situações em que ele serve de ferramenta, que
    a criação usa para sugerir o Kit pelos Aspectos.
    """

    name_key: str
    text_key: str
    icon: str
    slot: Slot | None = None
    weapon: str | None = None
    tags: tuple[str, ...] = ()
    labels: tuple[ItemLabel, ...] = ()
    uses: Annotated[int, Field(ge=1)] | None = None
    trade: str | None = None
    tool_for: tuple[Situation, ...] = ()
    treats: Treats | None = None
    throw: Throw | None = None
    trap: Trap | None = None

    @model_validator(mode="after")
    def _check(self) -> Self:
        if (self.weapon is not None) != (self.slot == "weapon"):
            raise ValueError("weapon: só, e sempre, no espaço weapon")
        if (self.trade is not None) != (self.uses is not None):
            raise ValueError("trade e uses: os dois, no Kit, ou nenhum")
        if self.tool_for and self.trade is None:
            raise ValueError("tool_for: só no Kit")
        return self

    @property
    def kit(self) -> bool:
        return self.trade is not None

    def boost(self) -> int:
        """O que reforça o efeito: o Nível da arma, da armadura ou do escudo."""
        return sum(label.level for label in self.labels if label.mode == "boost")

    def helps(self) -> tuple[ItemLabel, ...]:
        return tuple(label for label in self.labels if label.mode == "help")
