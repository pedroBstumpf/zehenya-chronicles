"""Formato dos mapas e dos props (docs/07, "Mapas"; docs/14 §1 e §11).

Tudo em metros, a partir do canto superior esquerdo. Pixels só existem no motor.
O que muda durante o jogo (porta aberta, névoa) fica no estado, nunca aqui.
"""

from collections.abc import Iterator, Mapping
from typing import Annotated, Literal, Self

from pydantic import Field, model_validator

from zehenya.domain.labels import Definition, Entry

MAX_FLOORS = 3
MAX_PAINT_TEXTURES = 4
# Teto de 4096 px de lado, com 48 px por metro (docs/14 §1).
MAX_SIDE_METERS = 4096 / 48

Point = tuple[float, float]
Meters = Annotated[float, Field(gt=0)]
HexColor = Annotated[str, Field(pattern=r"^#[0-9A-Fa-f]{6}$")]
# Tipos de parede (docs/14 §2).
WallKind = Literal["wall", "window", "foliage", "low", "door"]
# Meios de trocar de andar (docs/14 §3).
LinkKind = Literal["stairs", "ramp", "ladder", "rope", "climb", "trapdoor"]
# Pontos da rotina dos NPCs: cama, trabalho, taverna, templo, praça e ronda (docs/15).
PointKind = Literal["bed", "work", "tavern", "temple", "square", "patrol"]
# Como se usa um objeto vivo: abre uma vez (baú) ou vai e volta (alavanca).
Use = Literal["open", "toggle"]


class PropDef(Entry):
    """Peça reutilizável (`data/props/`): imagem, tamanho no mapa, parede e tags.

    O tamanho em metros é o que vale: a imagem pode ter qualquer resolução.
    `cover`: copa ou telhado, desenhada acima dos tokens; some com alguém embaixo.
    Cobertura é sempre objeto vivo: fundida no andar, ficaria embaixo dos tokens.
    `use`: o líder pode usar a peça viva; depois de usada, ela mostra `used_image`.
    """

    image: str
    size: tuple[Meters, Meters]
    wall: WallKind | None = None
    tags: tuple[str, ...] = ()
    cover: bool = False
    use: Use | None = None
    used_image: str | None = None

    @model_validator(mode="after")
    def _used(self) -> Self:
        if self.used_image is not None and self.use is None:
            raise ValueError("used_image só serve a uma peça com use")
        return self


class Base(Definition):
    """Fundo do andar: uma ilustração ou uma textura repetida, nunca as duas."""

    image: str | None = None
    texture: str | None = None

    @model_validator(mode="after")
    def _one_of(self) -> Self:
        if (self.image is None) == (self.texture is None):
            raise ValueError("o fundo tem image ou texture, um dos dois")
        return self


class Paint(Definition):
    """Pinceladas: cada canal da máscara (R, G, B, A) é o peso de uma textura."""

    mask: str
    textures: tuple[str, ...] = Field(min_length=1, max_length=MAX_PAINT_TEXTURES)


class Wall(Definition):
    """Linha (dois pontos ou mais) ou círculo. Invisível para o jogador, salvo a porta.

    Porta: `open` é como ela começa. `locked`: não abre com a mão, só pela `flag`, que
    ela pode dividir com uma alavanca ou um diálogo (`domain/interaction.py`).
    """

    id: str
    kind: WallKind
    shape: Literal["line", "circle"]
    points: tuple[Point, ...] = ()
    center: Point | None = None
    radius: Meters | None = None
    open: bool = False
    locked: bool = False
    flag: str | None = None

    @model_validator(mode="after")
    def _shape(self) -> Self:
        _check_shape(self.shape == "circle", self.points, self.center, self.radius, 2, "dois")
        if self.kind != "door" and (self.open or self.locked or self.flag is not None):
            raise ValueError("só porta abre, tranca ou tem flag")
        return self


class Zone(Definition):
    """Área com tags ou gatilho: água, grama seca, saída."""

    id: str
    shape: Literal["polygon", "circle"]
    points: tuple[Point, ...] = ()
    center: Point | None = None
    radius: Meters | None = None
    tags: tuple[str, ...] = ()

    @model_validator(mode="after")
    def _shape(self) -> Self:
        _check_shape(self.shape == "circle", self.points, self.center, self.radius, 3, "três")
        return self


class Stamp(Definition):
    """Asset fixo, fundido na imagem do andar. `rotation` em graus, no sentido do relógio."""

    prop: str
    at: Point
    rotation: float = 0
    scale: Meters = 1
    flip: bool = False
    tint: HexColor | None = None


class PlacedProp(Definition):
    """Objeto vivo: desenhado a cada quadro, porque se move, anima ou reage.

    `text_key`: o que aparece quando o líder o usa, como "O baú está vazio."
    `items`: o que o baú guarda; vai para o grupo na primeira vez que ele se abre.
    """

    id: str
    prop: str
    at: Point
    rotation: float = 0
    text_key: str | None = None
    items: tuple[str, ...] = ()


class MapPoint(Definition):
    """Lugar que um NPC usa na rotina: o morador diz quais são os seus, pelo id (docs/15)."""

    id: str
    kind: PointKind
    at: Point


class Floor(Definition):
    """Um andar. Sem `base`, é aberto onde nada foi pintado nem carimbado."""

    name_key: str
    base: Base | None = None
    paint: Paint | None = None
    walls: tuple[Wall, ...] = ()
    zones: tuple[Zone, ...] = ()
    stamps: tuple[Stamp, ...] = ()
    props: tuple[PlacedProp, ...] = ()
    points: tuple[MapPoint, ...] = ()


class Place(Definition):
    floor: int = Field(ge=0)
    at: Point


class Link(Definition):
    """Passagem entre andares: escada, corda, alçapão."""

    id: str
    kind: LinkKind
    from_: Place = Field(alias="from")
    to: Place


class MapDef(Entry):
    """Um mapa de `data/maps/`, feito no editor. Andares do mais baixo (0) ao mais alto."""

    size: tuple[Meters, Meters]
    floors: tuple[Floor, ...] = Field(min_length=1, max_length=MAX_FLOORS)
    links: tuple[Link, ...] = ()
    entries: Mapping[str, Place] = Field(default_factory=dict)

    @model_validator(mode="after")
    def _consistent(self) -> Self:
        if max(self.size) > MAX_SIDE_METERS:
            raise ValueError(f"lado maior que {MAX_SIDE_METERS:.1f} m (4096 px)")
        places = [
            *((f"entrada '{name}'", place) for name, place in self.entries.items()),
            *(
                (f"ligação '{link.id}'", end)
                for link in self.links
                for end in (link.from_, link.to)
            ),
        ]
        places += [
            (f"ponto '{point.id}'", Place(floor=number, at=point.at))
            for number, floor in enumerate(self.floors)
            for point in floor.points
        ]
        for owner, place in places:
            if place.floor >= len(self.floors):
                raise ValueError(f"{owner}: o andar {place.floor} não existe")
            if not (0 <= place.at[0] <= self.size[0] and 0 <= place.at[1] <= self.size[1]):
                raise ValueError(f"{owner}: o ponto {place.at} está fora do mapa")
        seen: set[str] = set()
        for item_id in self.ids():
            if item_id in seen:
                raise ValueError(f"id '{item_id}' repetido no mapa")
            seen.add(item_id)
        return self

    def ids(self) -> Iterator[str]:
        """Os ids de paredes, zonas, objetos vivos, pontos e ligações: únicos no mapa."""
        for floor in self.floors:
            yield from (wall.id for wall in floor.walls)
            yield from (zone.id for zone in floor.zones)
            yield from (prop.id for prop in floor.props)
            yield from (point.id for point in floor.points)
        yield from (link.id for link in self.links)


def _check_shape(
    circle: bool,
    points: tuple[Point, ...],
    center: Point | None,
    radius: float | None,
    minimum: int,
    minimum_word: str,
) -> None:
    if circle:
        if center is None or radius is None or points:
            raise ValueError("círculo tem center e radius, sem points")
    elif len(points) < minimum or center is not None or radius is not None:
        raise ValueError(f"precisa de {minimum_word} pontos ou mais, sem center nem radius")
