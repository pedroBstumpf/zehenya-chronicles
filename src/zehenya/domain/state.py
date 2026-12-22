"""O estado do jogo, que vai para o save (docs/02, "Estado do jogo").

Guarda ids e o que muda, nunca cópias de definições. Cada parte entra com a
tarefa que a usa: mundo, tempo e missões ainda não existem.
"""

from collections.abc import Sequence

from pydantic import BaseModel, ConfigDict, Field

from zehenya.domain.characters import Character
from zehenya.domain.death import Mortality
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
    névoa de cada mapa visitado, um texto por andar (`Explored.dump`). `party`: as fichas,
    na ordem do grupo, e o primeiro é o protagonista; `silver`, as Pratas, que são do grupo
    (docs/06 §7). `mortality`: Normal, Branda ou Implacável (docs/06 §15).
    """

    model_config = ConfigDict(frozen=True, extra="forbid")

    flags: frozenset[str] = frozenset()
    location: Location | None = None
    explored: dict[str, tuple[str, ...]] = Field(default_factory=dict)
    party: tuple[Character, ...] = ()
    silver: int = Field(default=0, ge=0)
    mortality: Mortality = "normal"

    def with_party(self, party: Sequence[Character]) -> "GameState":
        """O grupo depois de alguém sair dele: quem saiu deixa o lugar, e, se liderava, o
        primeiro que fica passa a liderar."""
        ids = {member.id for member in party}
        location = self.location
        if location is not None:
            members = tuple(spot for spot in location.members if spot.id in ids)
            leader = location.leader if location.leader in ids else None
            if leader is None and members:
                leader = members[0].id
            location = (
                None
                if leader is None
                else location.model_copy(update={"leader": leader, "members": members})
            )
        return self.model_copy(update={"party": tuple(party), "location": location})
