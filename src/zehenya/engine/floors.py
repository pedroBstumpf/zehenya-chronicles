"""Andares: a fusão das camadas fixas e o desenho com paralaxe (docs/14 §3 e §11).

`FloorBaker` junta fundo, pinceladas e assets fixos numa imagem só, pela CPU, uma vez
ao abrir o mapa. Não desenha na tela: monta a imagem que o `Canvas` vai desenhar
(ADR-0011, ADR-0012). Assim o jogo desenha uma imagem por andar, com 10 ou 1.500 peças.

`FloorRenderer` desenha cada andar com a escala, a cor e a transparência da sua
distância até o andar em foco, e por cima dele os seus objetos vivos, com a mesma aparência.
"""

from collections.abc import Mapping, Sequence
from dataclasses import dataclass

import numpy as np
import pygame

from zehenya.engine.assets import AssetStore
from zehenya.engine.camera import PIXELS_PER_METER, Camera, Point
from zehenya.engine.canvas import WHITE, Canvas, Color, Image


@dataclass(frozen=True)
class StampRecipe:
    """Um asset fixo: id da imagem, centro e tamanho em metros (já com a escala)."""

    image: str
    center: Point
    size: Point
    rotation: float = 0  # graus, no sentido do relógio
    flip: bool = False
    tint: Color | None = None


@dataclass(frozen=True)
class FloorRecipe:
    """O que vai para a imagem de um andar, por ids de asset e em metros.

    `paint_mask`: cada canal (R, G, B, A) é o peso de uma de `paint_textures`.
    """

    size: Point
    base_image: str | None = None
    base_texture: str | None = None
    paint_mask: str | None = None
    paint_textures: tuple[str, ...] = ()
    stamps: tuple[StampRecipe, ...] = ()


class FloorBaker:
    def __init__(self, assets: AssetStore, canvas: Canvas) -> None:
        self._assets = assets
        self._canvas = canvas

    def bake(self, recipe: FloorRecipe) -> Image:
        """A imagem do andar, já na placa de vídeo."""
        return self._canvas.load(self.fuse(recipe))

    def fuse(self, recipe: FloorRecipe) -> pygame.Surface:
        """A imagem do andar na memória. Transparente onde nada foi posto: é a abertura."""
        cache: dict[str, pygame.Surface] = {}

        def get(asset_id: str) -> pygame.Surface:
            if asset_id not in cache:
                cache[asset_id] = self._assets.surface(asset_id)
            return cache[asset_id]

        size = (_pixels(recipe.size[0]), _pixels(recipe.size[1]))
        floor = pygame.Surface(size, pygame.SRCALPHA)
        if recipe.base_texture is not None:
            floor.blit(_tiled(get(recipe.base_texture), size), (0, 0))
        if recipe.base_image is not None:
            floor.blit(pygame.transform.smoothscale(get(recipe.base_image), size), (0, 0))
        if recipe.paint_mask is not None:
            _paint(floor, get(recipe.paint_mask), [get(t) for t in recipe.paint_textures])
        for stamp in recipe.stamps:
            _stamp(floor, get(stamp.image), stamp)
        return floor


@dataclass(frozen=True)
class Sprite:
    """Um objeto vivo neste quadro: a imagem da vez, centro e tamanho em metros."""

    image: Image
    center: Point
    size: Point
    rotation: float = 0  # graus, no sentido do relógio
    flip: bool = False


@dataclass(frozen=True)
class FloorLook:
    """Aparência de um andar a uma distância do foco: 0 é ele; -1, o de baixo."""

    scale: float = 1.0
    tint: Color = WHITE
    alpha: int = 255


class FloorRenderer:
    def __init__(self, looks: Mapping[int, FloorLook]) -> None:
        """`looks`: distância até o foco → aparência. Distância sem aparência não aparece."""
        self._looks = dict(looks)

    def draw(
        self,
        canvas: Canvas,
        camera: Camera,
        floors: Sequence[Image],
        focus: int,
        size: Point,
        sprites: Sequence[Sequence[Sprite]] = (),
    ) -> None:
        """Do andar mais baixo ao mais alto, cada um em torno do centro da câmera.

        `sprites[i]`: os objetos vivos do andar `i`, desenhados logo depois dele.
        """
        for index, image in enumerate(floors):
            look = self._looks.get(index - focus)
            if look is None:
                continue
            canvas.draw(
                image, camera.rect((0, 0), size, look.scale), alpha=look.alpha, tint=look.tint
            )
            for sprite in sprites[index] if index < len(sprites) else ():
                corner = (
                    sprite.center[0] - sprite.size[0] / 2,
                    sprite.center[1] - sprite.size[1] / 2,
                )
                canvas.draw(
                    sprite.image,
                    camera.rect(corner, sprite.size, look.scale),
                    alpha=look.alpha,
                    tint=look.tint,
                    angle=sprite.rotation,
                    flip=sprite.flip,
                )


def _pixels(meters: float) -> int:
    return max(1, round(meters * PIXELS_PER_METER))


def _tiled(texture: pygame.Surface, size: tuple[int, int]) -> pygame.Surface:
    """A textura repetida até cobrir `size`, a partir do canto superior esquerdo."""
    layer = pygame.Surface(size, pygame.SRCALPHA)
    tile_w, tile_h = texture.get_size()
    for y in range(0, size[1], tile_h):
        for x in range(0, size[0], tile_w):
            layer.blit(texture, (x, y))
    return layer


def _paint(floor: pygame.Surface, mask: pygame.Surface, textures: list[pygame.Surface]) -> None:
    """Cada textura entra com a transparência do seu canal da máscara, esticada e suave."""
    mask = pygame.transform.smoothscale(mask, floor.get_size())
    colors = pygame.surfarray.array3d(mask)
    weights = [colors[..., 0], colors[..., 1], colors[..., 2], pygame.surfarray.array_alpha(mask)]
    for texture, weight in zip(textures, weights, strict=False):
        layer = _tiled(texture, floor.get_size())
        alpha = pygame.surfarray.pixels_alpha(layer)  # trava a imagem até o `del`
        alpha[...] = alpha.astype(np.uint16) * weight // 255
        del alpha
        floor.blit(layer, (0, 0))


def _stamp(floor: pygame.Surface, image: pygame.Surface, stamp: StampRecipe) -> None:
    piece = pygame.transform.smoothscale(image, (_pixels(stamp.size[0]), _pixels(stamp.size[1])))
    if stamp.flip:
        piece = pygame.transform.flip(piece, True, False)
    if stamp.tint is not None:
        piece.fill((*stamp.tint, 255), special_flags=pygame.BLEND_RGBA_MULT)
    if stamp.rotation:
        # O Pygame gira no sentido anti-horário; no mapa, o ângulo cresce no do relógio.
        piece = pygame.transform.rotozoom(piece, -stamp.rotation, 1)
    center = (stamp.center[0] * PIXELS_PER_METER, stamp.center[1] * PIXELS_PER_METER)
    floor.blit(piece, piece.get_rect(center=center))
