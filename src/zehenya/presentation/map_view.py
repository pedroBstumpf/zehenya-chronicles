"""MapView: o mapa do domínio vira andares fundidos, desenhados pela câmera (docs/14 §11).

Os objetos vivos (`props` do andar) não entram na fusão: são desenhados a cada quadro,
parados ou animados, porque mudam de estado. Sobre cada andar vão, nesta ordem, os
portas e objetos vivos, os tokens e as coberturas (copas, telhados). Uma cobertura cai
para 17% quando alguém do grupo está embaixo dela. A porta é uma tábua ao longo da
linha dela; aberta, gira 90° na dobradiça, a primeira ponta. O objeto usado (baú aberto,
alavanca puxada) mostra a `used_image` do prop. Por cima de tudo, a névoa (docs/14 §5),
só no andar em foco e nos de baixo: o de cima aparece translúcido inteiro. Sob a névoa
do explorado, as portas continuam desenhadas.

Aqui só se fala em metros e ids. Quem conhece pixels e arquivos é o motor.
"""

import dataclasses
import math
from collections.abc import Iterable, Mapping, Sequence
from typing import Any

import numpy as np

from zehenya.content.loader import ContentRepository
from zehenya.domain.maps import Floor, MapDef, Place, PlacedProp, PropDef, Wall
from zehenya.domain.movement import CELL, Ground, inside_box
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
from zehenya.engine.fog import FogRenderer
from zehenya.engine.tween import Tween

# Níveis da névoa, na ordem das cores do `FogRenderer`.
UNKNOWN, EXPLORED, VISIBLE = 0, 1, 2


class MapView:
    def __init__(
        self, game_map: MapDef, content: ContentRepository, assets: AssetStore, canvas: Canvas
    ) -> None:
        """Funde os andares agora, ao abrir o mapa: custa uma vez, não a cada quadro."""
        self._baker = FloorBaker(assets, canvas)
        self._canvas = canvas
        self._assets = assets
        self._props = content.props
        rules = content.document("rules/floors")
        self._renderer = FloorRenderer(floor_looks(rules))
        self._cover_alpha: int = rules["cover_alpha"]
        self._cover_fade: float = rules["cover_fade_seconds"]
        self._fades: dict[str, Tween] = {}
        palette = content.document("config/palette")
        fog = rules["fog"]
        self._fog = FogRenderer(
            canvas,
            [_rgb(palette[fog["unknown"]]), _rgb(palette[fog["explored"]]), (255, 255, 255)],
            CELL,
            fog["soften"],
        )
        door = content.document("rules/interaction")["door"]
        self._door_image: str = door["image"]
        self._door_thickness: float = door["thickness"]
        self._used: frozenset[str] = frozenset()
        self._opaque: dict[FloorRecipe, np.ndarray] = {}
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

    def grounds(self) -> list[Ground]:
        """Onde cada andar tem chão, para o movimento e a visão (`map_grounds`).

        Guardado por andar: depois de uma edição, só o andar que mudou é lido de novo.
        """
        return map_grounds(self._recipes, self.size, self._baker, self._opaque)

    def set_used(self, used: Iterable[str]) -> None:
        """Os ids dos objetos vivos que já foram usados: mostram a `used_image`."""
        self._used = frozenset(used)

    def set_fog(
        self,
        visible: Sequence[np.ndarray] | None,
        explored: Sequence[np.ndarray] | None = None,
    ) -> None:
        """O que o grupo vê e o que já viu, uma grade por andar. None tira a névoa.

        Abertura não escurece: ali se vê o andar de baixo, que tem a própria névoa.
        """
        if visible is None:
            self._fog.set(None)
            return
        levels = []
        for floor, seen in enumerate(visible):
            known = seen if explored is None else explored[floor]
            level = np.where(seen, VISIBLE, np.where(known, EXPLORED, UNKNOWN)).astype(np.uint8)
            solid = self.grounds()[floor].solid
            if solid is not None:
                rows, columns = level.shape
                level[~solid[:rows, :columns]] = VISIBLE
            levels.append(level)
        self._fog.set(levels)

    def update(self, dt: float, watchers: Sequence[Place] = ()) -> None:
        """O tempo das animações anda com o jogo, nunca por quadro.

        `watchers`: onde está o grupo; a cobertura sobre algum deles some aos poucos.
        Se a arte mudou no disco (`--watch-assets`), funde os andares de novo.
        """
        self._time += dt
        for number, floor in enumerate(self._map.floors):
            for placed in floor.props:
                prop = self._props[placed.prop]
                if not prop.cover:
                    continue
                under = any(
                    w.floor == number and inside_box(w.at, placed.at, prop.size, placed.rotation)
                    for w in watchers
                )
                target = self._cover_alpha if under else 255
                fade = self._fades.setdefault(placed.id, Tween(255, 255, 0))
                if fade.end != target:
                    fade.retarget(target, self._cover_fade)
                fade.update(dt)
        if self._assets.generation != self._generation:
            self._generation = self._assets.generation
            self._baker.forget()
            self._opaque.clear()
            self._floors = [self._baker.bake(recipe) for recipe in self._recipes]

    def draw(
        self,
        canvas: Canvas,
        camera: Camera,
        focus: int,
        tokens: Sequence[Sequence[Sprite]] = (),
    ) -> None:
        """`tokens[i]`: os tokens do andar `i`, entre os objetos vivos e as coberturas."""
        sprites: list[list[Sprite]] = []
        for number, layer in enumerate(self._map.floors):
            live = [p for p in layer.props if not self._props[p.prop].cover]
            covers = [p for p in layer.props if self._props[p.prop].cover]
            sprites.append(
                [
                    *(
                        self._door(wall)
                        for wall in layer.walls
                        if wall.kind == "door" and len(wall.points) >= 2
                    ),
                    *(self._sprite(placed) for placed in live),
                    *(tokens[number] if number < len(tokens) else ()),
                    *(self._sprite(placed, self._cover(placed)) for placed in covers),
                ]
            )
            fog = self._fog.sprite(number) if number <= focus else None
            if fog is not None:
                sprites[number].append(fog)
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

    def _sprite(self, placed: PlacedProp, alpha: int = 255) -> Sprite:
        prop = self._props[placed.prop]
        image_id = prop.image
        if placed.id in self._used and prop.used_image is not None:
            image_id = prop.used_image
        image = self._assets.animation(image_id).at(self._time)
        return Sprite(image, placed.at, prop.size, placed.rotation, alpha=alpha)

    def _door(self, wall: Wall) -> Sprite:
        """A tábua da porta, da primeira à última ponta; aberta, girada na primeira."""
        (ax, ay), (bx, by) = wall.points[0], wall.points[-1]
        length = math.hypot(bx - ax, by - ay)
        angle = math.degrees(math.atan2(by - ay, bx - ax)) + (90 if wall.open else 0)
        turn = math.radians(angle)
        center = (ax + math.cos(turn) * length / 2, ay + math.sin(turn) * length / 2)
        image = self._assets.animation(self._door_image).at(0)
        return Sprite(image, center, (length, self._door_thickness), angle)

    def _cover(self, placed: PlacedProp) -> int:
        fade = self._fades.get(placed.id)
        return 255 if fade is None else round(fade.value)


def map_grounds(
    recipes: Sequence[FloorRecipe],
    size: Point,
    baker: FloorBaker,
    known: dict[FloorRecipe, np.ndarray] | None = None,
) -> list[Ground]:
    """Onde cada andar tem chão (docs/14 §1, "Abertura").

    Vem da transparência do andar fundido, então segue a arte: trocar a imagem da tábua
    muda a ponte. O andar 0 e os de textura são chão em toda parte. `known` guarda o
    chão já lido de cada receita, para não fundir de novo o que não mudou.
    """
    known = {} if known is None else known
    grounds = []
    for index, recipe in enumerate(recipes):
        if index == 0 or recipe.base_texture is not None:
            grounds.append(Ground(size))
            continue
        if recipe not in known:
            known[recipe] = baker.opaque_cells(recipe, CELL)
        grounds.append(Ground(size, known[recipe]))
    return grounds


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
