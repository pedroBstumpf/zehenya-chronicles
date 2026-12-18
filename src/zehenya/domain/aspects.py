"""Aspectos na rolagem: o par que mais soma na situação (docs/06 §2, "Os dois Aspectos").

Aqui só o que a rolagem precisa saber de um Aspecto: Nível, situações e filtro. A lista
de Aspectos, com nomes e Habilidades, chega com os personagens (F2-03).
"""

from collections.abc import Iterable, Sequence
from dataclasses import dataclass, field

from zehenya.domain.labels import Situation
from zehenya.domain.rolls import Term

# Dois Aspectos somam no máximo isto (docs/06 §2).
PAIR_CAP = 12


@dataclass(frozen=True)
class Aspect:
    """Um Aspecto de quem rola.

    `needs`: tags que a ação precisa ter para ele somar, como a espada do Espadachim ou o
    fogo do Piromante. `magic`: é um Aspecto mágico, que soma no Poder máximo da magia.
    """

    key: str
    level: int
    supports: frozenset[Situation]
    needs: frozenset[str] = field(default_factory=frozenset)
    magic: bool = False

    def fits(self, situation: Situation, tags: Iterable[str]) -> bool:
        return situation in self.supports and self.needs <= frozenset(tags)


def best_aspects(
    aspects: Sequence[Aspect],
    situation: Situation,
    tags: Iterable[str] = (),
    *,
    count: int = 2,
    cap: int = PAIR_CAP,
    chosen: Sequence[str] | None = None,
) -> tuple[Term, ...]:
    """Os Aspectos que entram: os `count` que mais somam, até `cap` no total.

    `chosen` é a troca do jogador: as chaves que ele marcou, se cabem na ação.
    O chefe rola com um só, até +6 (docs/09, "Chefes").
    """
    action = frozenset(tags)
    fitting = [a for a in aspects if a.fits(situation, action)]
    if chosen is not None:
        fitting = [a for a in fitting if a.key in chosen]
    fitting.sort(key=lambda a: (-a.level, a.key))
    terms: list[Term] = []
    left = cap
    for aspect in fitting[:count]:
        value = min(aspect.level, left)
        if value > 0:
            terms.append(Term("aspect", aspect.key, value))
            left -= value
    return tuple(terms)
