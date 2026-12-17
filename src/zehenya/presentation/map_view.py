"""MapView: o mapa do domínio vira andares fundidos, desenhados pela câmera (docs/14 §11).

Os objetos vivos (`props` do andar) não entram na fusão: são desenhados a cada quadro,
parados ou animados, porque mudam de estado.

Aqui só se fala em metros e ids. Quem conhece pixels e arquivos é o motor.
"""

from collections.abc import Mapping
from typing import Any

from zehenya.content.loader import ContentRepository
from zehenya.domain.maps import Floor, MapDef, PlacedProp, PropDef
from zehenya.engine.assets import AssetStore
from zehenya.engine.camera import Camera, Point
from zehenya.engine.canvas import Canvas, Color, Image
from zehenya.engine.floors import (
    FloorBaker,
    FloorLook,
    FloorRecipe,
    FloorRenderer,
    Sprite,
    StampRecipe,
)


class MapView:
    def __init__(
        self, game_map: MapDef, content: ContentRepository, assets: AssetStore, canvas: Canvas
    ) -> None:
        """Funde os andares agora, ao abrir o mapa: custa uma vez, não a cada quadro."""
        self._baker = FloorBaker(assets, canvas)
        self.size: Point = game_map.size
        self._assets = assets
        self._props = content.props
        self._map = game_map
        self._floors = [self._bake(floor) for floor in game_map.floors]
        self._generation = assets.generation
        self._live = [list(floor.props) for floor in game_map.floors]
        self._renderer = FloorRenderer(floor_looks(content.document("rules/floors")))
        self._time = 0.0

    @property
    def floor_count(self) -> int:
        return len(self._floors)

    def update(self, dt: float) -> None:
        """O tempo das animações anda com o jogo, nunca por quadro.

        Se a arte mudou no disco (`--watch-assets`), funde os andares de novo.
        """
        self._time += dt
        if self._assets.generation != self._generation:
            self._generation = self._assets.generation
            self._floors = [self._bake(floor) for floor in self._map.floors]

    def _bake(self, floor: Floor) -> Image:
        return self._baker.bake(floor_recipe(floor, self._map.size, self._props))

    def draw(self, canvas: Canvas, camera: Camera, focus: int) -> None:
        sprites = [[self._sprite(placed) for placed in floor] for floor in self._live]
        self._renderer.draw(canvas, camera, self._floors, focus, self.size, sprites)

    def _sprite(self, placed: PlacedProp) -> Sprite:
        prop = self._props[placed.prop]
        image = self._assets.animation(prop.image).at(self._time)
        return Sprite(image, placed.at, prop.size, placed.rotation)


def floor_recipe(floor: Floor, size: Point, props: Mapping[str, PropDef]) -> FloorRecipe:
    """O que o motor funde num andar: fundo, pinceladas e assets fixos, por id."""
    stamps = tuple(
        StampRecipe(
            image=props[stamp.prop].image,
            center=stamp.at,
            size=(props[stamp.prop].size[0] * stamp.scale, props[stamp.prop].size[1] * stamp.scale),
            rotation=stamp.rotation,
            flip=stamp.flip,
            tint=None if stamp.tint is None else _rgb(stamp.tint),
        )
        for stamp in floor.stamps
    )
    return FloorRecipe(
        size=size,
        base_image=floor.base.image if floor.base else None,
        base_texture=floor.base.texture if floor.base else None,
        paint_mask=floor.paint.mask if floor.paint else None,
        paint_textures=floor.paint.textures if floor.paint else (),
        stamps=stamps,
    )


def floor_looks(rules: Mapping[str, Any]) -> dict[int, FloorLook]:
    """`data/rules/floors.json`: distância até o foco → escala, cor e transparência."""
    looks = {}
    for depth, spec in rules["depths"].items():
        fields = {**spec, "tint": tuple(spec["tint"])} if "tint" in spec else spec
        looks[int(depth)] = FloorLook(**fields)
    return looks


def _rgb(value: str) -> Color:
    return int(value[1:3], 16), int(value[3:5], 16), int(value[5:7], 16)
