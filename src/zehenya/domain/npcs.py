"""Moradores (docs/07, "Morador"; docs/15).

O morador cita os pontos da sua rotina no mapa de casa, pelo id. Até a rotina chegar
(F3-01), ele fica parado no ponto de trabalho, que por isso é obrigatório.
"""

from collections.abc import Mapping
from typing import Self

from pydantic import model_validator

from zehenya.domain.labels import Entry
from zehenya.domain.maps import MapDef, Place, PointKind


class NpcDef(Entry):
    name_key: str
    portrait: str
    home_map: str
    points: Mapping[PointKind, str]
    dialogue: str | None = None

    @model_validator(mode="after")
    def _works(self) -> Self:
        if "work" not in self.points:
            raise ValueError("o morador precisa de um ponto 'work', onde fica parado")
        return self


def standing_place(npc: NpcDef, game_map: MapDef) -> Place | None:
    """Onde o morador fica no mapa: o ponto de trabalho. None se o ponto não existe."""
    point_id = npc.points["work"]
    for number, floor in enumerate(game_map.floors):
        for point in floor.points:
            if point.id == point_id:
                return Place(floor=number, at=point.at)
    return None
