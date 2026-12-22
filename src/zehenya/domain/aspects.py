"""Aspectos na rolagem: o par que mais soma na situação (docs/06 §2, "Os dois Aspectos").

Cada Aspecto diz, em dados, em que situações soma (`Support`), e cada situação pode filtrar
pela arma, pelas tags da ação, por quem está do outro lado, pelo chão e pelo que se veste.
O `Context` traz esses fatos da rolagem. As definições de `data/aspects/` estão em
`domain/characters.py`.
"""

from collections.abc import Iterable, Sequence
from dataclasses import dataclass, field
from typing import Literal

from zehenya.domain.labels import Definition, Situation
from zehenya.domain.magic import Method, School
from zehenya.domain.rolls import Term

# Dois Aspectos somam no máximo isto (docs/06 §2).
PAIR_CAP = 12

Worn = Literal["shield", "armor"]
Recipient = Literal["target", "self", "allies"]


@dataclass(frozen=True)
class Context:
    """Os fatos de uma rolagem que os filtros leem.

    `tags`: as da ação (arma, ataque, Forma). `weapon`: o tipo de arma na mão. `worn`: o
    que se veste. `target`: as tags de quem está do outro lado (o alvo, ou quem ataca na
    Reação). `place`: as tags do chão. `hidden`: quem rola está escondido (F3-02).
    """

    tags: frozenset[str] = frozenset()
    weapon: str | None = None
    worn: frozenset[str] = frozenset()
    target: frozenset[str] = frozenset()
    place: frozenset[str] = frozenset()
    hidden: bool = False
    method: Method | None = None
    school: School | None = None


class Support(Definition):
    """Uma situação em que o Aspecto soma. Cada filtro vazio não filtra; os cheios valem
    juntos. Em `weapons`, `tags`, `targets` e `places`, basta um da lista."""

    situation: Situation
    weapons: tuple[str, ...] = ()
    tags: tuple[str, ...] = ()
    targets: tuple[str, ...] = ()
    places: tuple[str, ...] = ()
    worn: tuple[Worn, ...] = ()
    hidden: bool = False
    method: Method | None = None
    school: School | None = None

    def fits(self, situation: Situation, context: Context) -> bool:
        return (
            situation == self.situation
            and (not self.weapons or context.weapon in self.weapons)
            and (not self.tags or bool(context.tags & set(self.tags)))
            and (not self.targets or bool(context.target & set(self.targets)))
            and (not self.places or bool(context.place & set(self.places)))
            and set(self.worn) <= context.worn
            and (context.hidden or not self.hidden)
            and (self.method is None or context.method == self.method)
            and (self.school is None or context.school == self.school)
        )


class Applies(Definition):
    """Uma Condição que o Aspecto acrescenta à divisão do Poder (docs/06 §2, "Dividir o
    Poder"): no alvo, em si ou nos aliados em volta. `only_if`: só em alvo com uma
    destas tags, como o Congelado do Criomante em quem está Molhado."""

    condition: str
    to: Recipient = "target"
    only_if: tuple[str, ...] = ()


@dataclass(frozen=True)
class Aspect:
    """Um Aspecto de quem rola.

    `supports`: situações sem filtro, como nas criaturas; `needs`, tags que a ação precisa
    ter nelas. `filtered`: as situações com filtro, dos Aspectos de `data/aspects/`.
    `magic`: soma no Poder máximo da magia. `applies` e `adds`: as Condições que acrescenta
    à divisão e as tags que leva à ação, quando entra no par. `id`: o de `data/aspects/`,
    nos personagens, para o Treino; as criaturas não têm.
    """

    key: str
    level: int
    supports: frozenset[Situation] = frozenset()
    needs: frozenset[str] = field(default_factory=frozenset)
    magic: bool = False
    filtered: tuple[Support, ...] = ()
    applies: tuple[Applies, ...] = ()
    adds: frozenset[str] = frozenset()
    id: str = ""

    def fits(self, situation: Situation, context: Context) -> bool:
        if situation in self.supports and self.needs <= context.tags:
            return True
        return any(support.fits(situation, context) for support in self.filtered)


def pick_aspects(
    aspects: Sequence[Aspect],
    situation: Situation,
    context: Context,
    *,
    count: int = 2,
    chosen: Sequence[str] | None = None,
) -> list[Aspect]:
    """Os `count` que mais somam e cabem na situação; com `chosen`, só os que o jogador
    marcou, se cabem."""
    fitting = [a for a in aspects if a.fits(situation, context)]
    if chosen is not None:
        fitting = [a for a in fitting if a.key in chosen]
    fitting.sort(key=lambda a: (-a.level, a.key))
    return fitting[:count]


def aspect_terms(picked: Sequence[Aspect], cap: int = PAIR_CAP) -> tuple[Term, ...]:
    """As parcelas dos Aspectos escolhidos, até `cap` no total."""
    terms: list[Term] = []
    left = cap
    for aspect in picked:
        value = min(aspect.level, left)
        if value > 0:
            terms.append(Term("aspect", aspect.key, value))
            left -= value
    return tuple(terms)


def best_aspects(
    aspects: Sequence[Aspect],
    situation: Situation,
    tags: Iterable[str] = (),
    *,
    context: Context | None = None,
    count: int = 2,
    cap: int = PAIR_CAP,
    chosen: Sequence[str] | None = None,
) -> tuple[Term, ...]:
    """Os Aspectos que entram: os `count` que mais somam, até `cap` no total.

    `chosen` é a troca do jogador: as chaves que ele marcou, se cabem na ação.
    O chefe rola com um só, até +6 (docs/09, "Chefes").
    """
    if context is None:
        context = Context(tags=frozenset(tags))
    return aspect_terms(pick_aspects(aspects, situation, context, count=count, chosen=chosen), cap)
