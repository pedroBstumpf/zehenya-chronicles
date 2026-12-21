"""Bandos postos num mapa (`data/encounters/`) e o começo da luta (docs/09; docs/02,
"Combate dentro da exploração").

Um bando hostil começa a luta quando o grupo vê alguém dele. Os outros bandos do mesmo
mapa entram nela "de fora" (`joined` falso): só lutam se forem atingidos. Vencido, o
bando não volta: o `GameState` guarda a flag `"<mapa>.<bando>"`.

Ao começar, cada token se encaixa no espaço livre mais perto da grade (`snap`).
"""

from typing import Annotated

from pydantic import Field

from zehenya.domain.grid import CombatGrid, Square, footprint
from zehenya.domain.labels import Definition, Entry
from zehenya.domain.maps import Point
from zehenya.domain.movement import SQUARE


class BandMember(Definition):
    """Um integrante: a criatura de `data/creatures/` e onde está, em metros."""

    creature: str
    floor: Annotated[int, Field(ge=0)]
    at: Point


class EncounterDef(Entry):
    """Um bando num mapa. `hostile`: começa a luta ao ser visto; se não, só assiste."""

    map: str
    hostile: bool = True
    members: tuple[BandMember, ...] = Field(min_length=1)


def defeated_flag(map_id: str, encounter_id: str) -> str:
    return f"{map_id}.{encounter_id}"


def corner_at(floor: int, at: Point, side: int) -> Square:
    """O canto de cima à esquerda de um espaço de `side` centrado em `at` (metros)."""
    return floor, round(at[0] / SQUARE - side / 2), round(at[1] / SQUARE - side / 2)


def snap(grid: CombatGrid, wanted: Square, side: int, taken: set[Square]) -> Square | None:
    """O canto livre mais perto de `wanted`, no mesmo andar, onde o espaço cabe sem
    tocar em `taken`. Procura em anéis cada vez maiores; None se não houver lugar."""
    floor, column, row = wanted
    for ring in range(max(grid.columns, grid.rows)):
        found = [
            (floor, column + dx, row + dy)
            for dy in range(-ring, ring + 1)
            for dx in range(-ring, ring + 1)
            if max(abs(dx), abs(dy)) == ring
        ]
        for square in sorted(found, key=lambda s: (abs(s[1] - column) + abs(s[2] - row), s)):
            if grid.fits(square, side) and not set(footprint(square, side)) & taken:
                return square
    return None
