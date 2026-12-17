"""MapView: o mapa do domínio vira andares fundidos, desenhados pela câmera (docs/14 §11).

Os objetos vivos (`props` do andar) não entram na fusão: são desenhados a cada quadro,
parados ou animados, porque mudam de estado.

Aqui só se fala em metros e ids. Quem conhece pixels e arquivos é o motor.
"""

import dataclasses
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
        self._canvas = canvas
        self._assets = assets
        self._props = content.props
        self._renderer = FloorRenderer(floor_looks(content.document("rules/floors")))
        self._generation = assets.generation
        self._time = 0.0
        self._recipes: list[FloorRecipe] = []
        self._floors: list[Image] = []
        self.set_map(game_map)

    @property
    def floor_count(self) -> int:
        return len(self._floors)

    def set_map(self, game_map: MapDef, lifted: tuple[int, int] | None = None) -> None:
        """Troca o mapa, como a cada edição. Só funde de novo os andares que mudaram.

        `lifted`: (andar, índice) de um asset fixo que o editor está arrastando. Ele sai
        da fusão e é desenhado solto, para o andar não ser refundido a cada passo do mouse.
        """
        self._map = game_map
        self.size: Point = game_map.size
        self._lifted = lifted
        recipes = [self._recipe(index, floor) for index, floor in enumerate(game_map.floors)]
        self._floors = [
            self._floors[index]
            if index < len(self._recipes) and recipe == self._recipes[index]
            else self._baker.bake(recipe)
            for index, recipe in enumerate(recipes)
        ]
        self._recipes = recipes

    def refresh(self, floor: int, area: tuple[float, float, float, float] | None = None) -> None:
        """Funde de novo um andar cuja pincelada mudou; com `area` (metros), só esse pedaço."""
        recipe = self._recipes[floor]
        if area is None:
            self._floors[floor] = self._baker.bake(recipe)
            return
        self._baker.refresh(self._floors[floor], recipe, area)

    def update(self, dt: float) -> None:
        """O tempo das animações anda com o jogo, nunca por quadro.

        Se a arte mudou no disco (`--watch-assets`), funde os andares de novo.
        """
        self._time += dt
        if self._assets.generation != self._generation:
            self._generation = self._assets.generation
            self._baker.forget()
            self._floors = [self._baker.bake(recipe) for recipe in self._recipes]

    def draw(self, canvas: Canvas, camera: Camera, focus: int) -> None:
        sprites = [[self._sprite(placed) for placed in floor.props] for floor in self._map.floors]
        if self._lifted is not None:
            floor, index = self._lifted
            stamp = floor_recipe(self._map.floors[floor], self.size, self._props).stamps[index]
            image = self._assets.animation(stamp.image).at(0)
            sprites[floor].insert(
                0, Sprite(image, stamp.center, stamp.size, stamp.rotation, stamp.flip)
            )
        self._renderer.draw(canvas, camera, self._floors, focus, self.size, sprites)

    def _recipe(self, index: int, floor: Floor) -> FloorRecipe:
        recipe = floor_recipe(floor, self.size, self._props)
        if self._lifted is not None and self._lifted[0] == index:
            stamps = recipe.stamps[: self._lifted[1]] + recipe.stamps[self._lifted[1] + 1 :]
            recipe = dataclasses.replace(recipe, stamps=stamps)
        return recipe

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
