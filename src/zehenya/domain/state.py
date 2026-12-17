"""O estado do jogo, que vai para o save (docs/02, "Estado do jogo").

Guarda ids e o que muda, nunca cópias de definições. Cada parte entra com a
tarefa que a usa: grupo, mundo, tempo e missões ainda não existem.
"""

from pydantic import BaseModel, ConfigDict


class GameState(BaseModel):
    """Imutável: uma regra recebe o estado e devolve um novo."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    flags: frozenset[str] = frozenset()
