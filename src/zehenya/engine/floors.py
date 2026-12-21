"""Andares: a fusão das camadas fixas e o desenho com paralaxe (docs/14 §3 e §11).

`FloorBaker` junta fundo, pinceladas e assets fixos numa imagem só, pela CPU, uma vez
ao abrir o mapa. Não desenha na tela: monta a imagem que o `Canvas` vai desenhar
(ADR-0011, ADR-0012). Assim o jogo desenha uma imagem por andar, com 10 ou 1.500 peças.

`FloorRenderer` desenha cada andar com a escala, a cor e a transparência da sua
distância até o andar em foco, e por cima dele os seus objetos vivos, com a mesma aparência.
"""

import math
from collections.abc import Mapping, Sequence
from dataclasses import dataclass

import numpy as np
import pygame

from zehenya.engine.assets import AssetStore
from zehenya.engine.camera import PIXELS_PER_METER, Camera, Point
from zehenya.engine.canvas import WHITE, Area, Canvas, Color, Image

PixelArea = tuple[int, int, int, int]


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
        """Guarda as imagens lidas enquanto vive: o editor funde pedaços a cada pincelada."""
        self._assets = assets
        self._canvas = canvas
        self._cache: dict[str, pygame.Surface] = {}
        self._scaled: dict[tuple[str, tuple[int, int]], pygame.Surface] = {}

    def bake(self, recipe: FloorRecipe) -> Image:
        """A imagem do andar, já na placa de vídeo."""
        return self._canvas.load(self.fuse(recipe))

    def forget(self) -> None:
        """Esquece as imagens lidas, como quando a arte muda no disco."""
        self._cache.clear()
        self._scaled.clear()

    def fuse(self, recipe: FloorRecipe, area: PixelArea | None = None) -> pygame.Surface:
        """A imagem do andar na memória. Transparente onde nada foi posto: é a abertura.

        Com `area` (x, y, largura, altura, em pixels do andar), só esse pedaço: é o que
        o editor refaz a cada pincelada.
        """
        full = (_pixels(recipe.size[0]), _pixels(recipe.size[1]))
        x, y, width, height = area or (0, 0, *full)
        floor = pygame.Surface((width, height), pygame.SRCALPHA)
        if recipe.base_texture is not None:
            floor.blit(_tiled(self._get(recipe.base_texture), (width, height), (x, y)), (0, 0))
        if recipe.base_image is not None:
            floor.blit(self._fitted(recipe.base_image, full), (-x, -y))
        if recipe.paint_mask is not None:
            # A máscara não fica guardada: no editor, ela muda a cada pincelada.
            mask = self._assets.surface(recipe.paint_mask)
            _paint(floor, mask, [self._get(t) for t in recipe.paint_textures], full, (x, y))
        for stamp in recipe.stamps:
            _stamp(floor, self._get(stamp.image), stamp, (x, y))
        return floor

    def refresh(self, image: Image, recipe: FloorRecipe, area: Area) -> None:
        """Funde de novo só o pedaço `area` (canto e tamanho, em metros) e o troca em `image`."""
        width, height = image.size
        left = max(0, math.floor(area[0] * PIXELS_PER_METER))
        top = max(0, math.floor(area[1] * PIXELS_PER_METER))
        right = min(width, math.ceil((area[0] + area[2]) * PIXELS_PER_METER))
        bottom = min(height, math.ceil((area[1] + area[3]) * PIXELS_PER_METER))
        if right > left and bottom > top:
            piece = self.fuse(recipe, (left, top, right - left, bottom - top))
            self._canvas.update(image, piece, (left, top))

    def opaque_cells(self, recipe: FloorRecipe, cell: float) -> np.ndarray:
        """Onde o andar tem chão: `[linha, coluna]` verdadeiro se a célula de `cell` metros
        é opaca em mais da metade (docs/14 §1, "Abertura").

        Funde o andar de novo, na memória: feito uma vez, ao abrir o mapa.
        """
        alpha = pygame.surfarray.array_alpha(self.fuse(recipe)).T  # linhas, colunas
        block = round(cell * PIXELS_PER_METER)
        rows, columns = -(-alpha.shape[0] // block), -(-alpha.shape[1] // block)
        padded = np.zeros((rows * block, columns * block), dtype=np.float32)
        padded[: alpha.shape[0], : alpha.shape[1]] = alpha
        mean = padded.reshape(rows, block, columns, block).mean(axis=(1, 3))
        return mean >= 128

    def _get(self, asset_id: str) -> pygame.Surface:
        if asset_id not in self._cache:
            self._cache[asset_id] = self._assets.surface(asset_id)
        return self._cache[asset_id]

    def _fitted(self, asset_id: str, size: tuple[int, int]) -> pygame.Surface:
        key = (asset_id, size)
        if key not in self._scaled:
            self._scaled[key] = pygame.transform.smoothscale(self._get(asset_id), size)
        return self._scaled[key]


@dataclass(frozen=True)
class Sprite:
    """Um objeto vivo ou token neste quadro: a imagem da vez, centro e tamanho em metros.

    `alpha` soma-se à transparência do andar, como a cobertura que some ou o token que cai.
    `multiply` multiplica o que já foi desenhado, como a névoa: sem a cor nem a
    transparência do andar. `tint` multiplica as cores, junto com a cor do andar: um
    quadrado branco pintado de azul marca onde se anda no combate.
    """

    image: Image
    center: Point
    size: Point
    rotation: float = 0  # graus, no sentido do relógio
    flip: bool = False
    alpha: int = 255
    multiply: bool = False
    tint: Color = WHITE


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

        `sprites[i]`: o que se desenha sobre o andar `i`, na ordem: objetos vivos, tokens
        e coberturas (docs/14 §11).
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
                rect = camera.rect(corner, sprite.size, look.scale)
                if sprite.multiply:
                    canvas.draw(sprite.image, rect, multiply=True)
                    continue
                canvas.draw(
                    sprite.image,
                    rect,
                    alpha=look.alpha * sprite.alpha // 255,
                    tint=_mix(look.tint, sprite.tint),
                    angle=sprite.rotation,
                    flip=sprite.flip,
                )


def _mix(a: Color, b: Color) -> Color:
    return a[0] * b[0] // 255, a[1] * b[1] // 255, a[2] * b[2] // 255


def _pixels(meters: float) -> int:
    return max(1, round(meters * PIXELS_PER_METER))


def _tiled(
    texture: pygame.Surface, size: tuple[int, int], origin: tuple[int, int] = (0, 0)
) -> pygame.Surface:
    """A textura repetida a partir do canto do andar, no pedaço que começa em `origin`."""
    layer = pygame.Surface(size, pygame.SRCALPHA)
    tile_w, tile_h = texture.get_size()
    for y in range(-(origin[1] % tile_h), size[1], tile_h):
        for x in range(-(origin[0] % tile_w), size[0], tile_w):
            layer.blit(texture, (x, y))
    return layer


def _paint(
    floor: pygame.Surface,
    mask: pygame.Surface,
    textures: list[pygame.Surface],
    full: tuple[int, int],
    origin: tuple[int, int],
) -> None:
    """Cada textura entra com a transparência do seu canal da máscara, esticada e suave.

    Só o pedaço da máscara sob `floor` é esticado, com folga de 2 pontos de cada lado
    para a suavização da borda sair igual à da máscara inteira.
    """
    width, height = floor.get_size()
    kx, ky = mask.get_width() / full[0], mask.get_height() / full[1]
    left, top = max(0, int(origin[0] * kx) - 2), max(0, int(origin[1] * ky) - 2)
    right = min(mask.get_width(), math.ceil((origin[0] + width) * kx) + 2)
    bottom = min(mask.get_height(), math.ceil((origin[1] + height) * ky) + 2)
    part = mask.subsurface((left, top, right - left, bottom - top))
    stretched = pygame.transform.smoothscale(
        part, (round((right - left) / kx), round((bottom - top) / ky))
    )
    region = pygame.Surface((width, height), pygame.SRCALPHA)
    region.blit(stretched, (round(left / kx) - origin[0], round(top / ky) - origin[1]))
    colors = pygame.surfarray.array3d(region)
    weights = [colors[..., 0], colors[..., 1], colors[..., 2], pygame.surfarray.array_alpha(region)]
    for texture, weight in zip(textures, weights, strict=False):
        layer = _tiled(texture, floor.get_size(), origin)
        alpha = pygame.surfarray.pixels_alpha(layer)  # trava a imagem até o `del`
        alpha[...] = alpha.astype(np.uint16) * weight // 255
        del alpha
        floor.blit(layer, (0, 0))


def _stamp(
    floor: pygame.Surface, image: pygame.Surface, stamp: StampRecipe, origin: tuple[int, int]
) -> None:
    center = (
        stamp.center[0] * PIXELS_PER_METER - origin[0],
        stamp.center[1] * PIXELS_PER_METER - origin[1],
    )
    reach = math.hypot(*stamp.size) / 2 * PIXELS_PER_METER + 2  # girado, cabe neste raio
    if not floor.get_rect().colliderect(
        (center[0] - reach, center[1] - reach, 2 * reach, 2 * reach)
    ):
        return
    piece = pygame.transform.smoothscale(image, (_pixels(stamp.size[0]), _pixels(stamp.size[1])))
    if stamp.flip:
        piece = pygame.transform.flip(piece, True, False)
    if stamp.tint is not None:
        piece.fill((*stamp.tint, 255), special_flags=pygame.BLEND_RGBA_MULT)
    if stamp.rotation:
        # O Pygame gira no sentido anti-horário; no mapa, o ângulo cresce no do relógio.
        piece = pygame.transform.rotozoom(piece, -stamp.rotation, 1)
    floor.blit(piece, piece.get_rect(center=center))
