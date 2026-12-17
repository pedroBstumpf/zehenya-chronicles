"""MapView: o mapa do domínio vira andares fundidos, desenhados pela câmera (docs/14 §11).

Aqui só se fala em metros e ids. Quem conhece pixels e arquivos é o motor.
"""

from collections.abc import Mapping
from typing import Any

from zehenya.content.loader import ContentRepository
from zehenya.domain.maps import Floor, MapDef, PropDef
from zehenya.engine.assets import AssetStore
from zehenya.engine.camera import Camera, Point
from zehenya.engine.canvas import Canvas, Color
from zehenya.engine.floors import FloorBaker, FloorLook, FloorRecipe, FloorRenderer, StampRecipe


class MapView:
    def __init__(
        self, game_map: MapDef, content: ContentRepository, assets: AssetStore, canvas: Canvas
    ) -> None:
        """Funde os andares agora, ao abrir o mapa: custa uma vez, não a cada quadro."""
        baker = FloorBaker(assets, canvas)
        self.size: Point = game_map.size
        self._floors = [
            baker.bake(floor_recipe(floor, game_map.size, content.props))
            for floor in game_map.floors
        ]
        self._renderer = FloorRenderer(floor_looks(content.document("rules/floors")))

    @property
    def floor_count(self) -> int:
        return len(self._floors)

    def draw(self, canvas: Canvas, camera: Camera, focus: int) -> None:
        self._renderer.draw(canvas, camera, self._floors, focus, self.size)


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
