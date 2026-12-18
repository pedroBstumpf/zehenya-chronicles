"""O estado do jogo, que vai para o save (docs/02, "Estado do jogo").

Guarda ids e o que muda, nunca cópias de definições. Cada parte entra com a
tarefa que a usa: fichas, mundo, tempo e missões ainda não existem.
"""

from pydantic import BaseModel, ConfigDict, Field

from zehenya.domain.maps import Place


class Spot(BaseModel):
    """Onde um membro do grupo está."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    id: str
    place: Place


class Location(BaseModel):
    """O mapa em que o grupo está, quem lidera e onde cada um ficou, na ordem do grupo."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    map: str
    leader: str
    members: tuple[Spot, ...]


class GameState(BaseModel):
    """Imutável: uma regra recebe o estado e devolve um novo.

    `location` fica vazio até o grupo entrar num mapa. `explored` guarda a memória da
    névoa de cada mapa visitado, um texto por andar (`Explored.dump`).
    """

    model_config = ConfigDict(frozen=True, extra="forbid")

    flags: frozenset[str] = frozenset()
    location: Location | None = None
    explored: dict[str, tuple[str, ...]] = Field(default_factory=dict)
