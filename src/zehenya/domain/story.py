"""Os Rótulos que o Ponto de Estória cria para mudar o mundo (docs/06 §5, "Pontos de
Estória"), de `data/story/`.

1 vez por Cena, o personagem gasta 1 PE, escolhe um Rótulo que caiba ali e faz uma
Rolagem de Poder com o que é seu, os dois melhores Aspectos; o Poder final vira o Nível
do Rótulo. Cada um diz, em `effect`, o que vira na luta:

- `condition`: a Condição num lutador à vista (`Distraído`);
- `everyone`: a Condição em todos da luta (`Chuva` molha);
- `zone`: uma zona com as `tags` numa área de `area` quadrados, por tantas rodadas quanto
  o Nível (`Neblina`, `Chão Escorregadio`, `Objeto Inflamável`);
- `trap`: uma armadilha com o Poder do Nível e a Condição (`Armadilha Pronta`);
- `exit`: o lugar de quem o cria vira uma saída (`Rota de Fuga`).

Sem `effect`, o Rótulo espera um sistema que ainda não existe, e `waits_key` diz qual: ele
aparece apagado, com o motivo, como os Defeitos que esperam o relógio.
"""

from typing import Annotated, Literal, Self

from pydantic import Field, model_validator

from zehenya.domain.labels import Entry

StoryEffect = Literal["condition", "everyone", "zone", "trap", "exit"]
# Os efeitos que pedem uma Condição.
WITH_CONDITION: frozenset[StoryEffect] = frozenset({"condition", "everyone", "trap"})


class StoryLabelDef(Entry):
    """Um Rótulo da lista do PE."""

    name_key: str
    text_key: str
    effect: StoryEffect | None = None
    condition: str | None = None
    tags: tuple[str, ...] = ()
    area: Annotated[int, Field(ge=1)] = 1
    waits_key: str | None = None

    @model_validator(mode="after")
    def _complete(self) -> Self:
        if (self.effect is None) == (self.waits_key is None):
            raise ValueError("effect ou waits_key: um dos dois, nunca os dois")
        if (self.effect in WITH_CONDITION) != (self.condition is not None):
            raise ValueError("condition: só, e sempre, em condition, everyone e trap")
        if (self.effect == "zone") != bool(self.tags):
            raise ValueError("tags: só, e sempre, na zone")
        return self
