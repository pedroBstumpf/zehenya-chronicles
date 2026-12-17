"""AssetStore: acha um asset pelo id, camada por camada (docs/05, "Trocar os assets").

É o único lugar do jogo que conhece pastas e extensões. O resto pede
`portraits/forest_wolf` e recebe uma imagem; o tamanho na tela vem dos dados.
"""

import logging
import re
from collections.abc import Sequence
from pathlib import Path

import pygame

from zehenya.engine.animation import AnimatedImage
from zehenya.engine.canvas import Canvas, Image

log = logging.getLogger(__name__)

IMAGE_EXTENSIONS = (".webp", ".png")
FONT_EXTENSIONS = (".ttf", ".otf")
FONTS_FOLDER = "fonts"
# Id: pastas e nome em snake_case, sem extensão. Nada de "..": um id nunca sai de assets/.
ASSET_ID = re.compile(r"[a-z0-9_]+(/[a-z0-9_]+)*")

_MISSING_SIZE = 64
_MISSING_SQUARE = 16


class AssetStore:
    def __init__(self, root: Path, layers: Sequence[str], canvas: Canvas) -> None:
        """`root`: a pasta assets/. `layers`: subpastas, da que vence para a reserva."""
        self._root = root
        self._layers = tuple(layers)
        self._canvas = canvas
        self._images: dict[str, Image] = {}
        self._animations: dict[str, AnimatedImage] = {}
        self._fonts: dict[tuple[str, int], pygame.font.Font] = {}

    def image(self, asset_id: str) -> Image:
        """A imagem do id, da primeira camada que a tiver. Sem nenhuma: o quadriculado magenta."""
        if asset_id not in self._images:
            self._images[asset_id] = self._canvas.load(self._read(asset_id))
        return self._images[asset_id]

    def animation(self, asset_id: str) -> AnimatedImage:
        """Os quadros do id, parado ou WebP animado. Parado: uma animação de um quadro."""
        if asset_id not in self._animations:
            self._animations[asset_id] = AnimatedImage(self._frames(asset_id))
        return self._animations[asset_id]

    def surface(self, asset_id: str) -> pygame.Surface:
        """A imagem do id ainda fora da placa de vídeo, em RGBA, para montar outra.

        Não fica guardada: serve à fusão dos andares, feita uma vez ao abrir o mapa.
        """
        loaded = self._read(asset_id)
        # Qualquer formato vira RGBA de 32 bits, o único que todas as operações aceitam.
        surface = pygame.Surface(loaded.get_size(), pygame.SRCALPHA)
        surface.blit(loaded, (0, 0))
        return surface

    def font(self, font_id: str, size: int) -> pygame.font.Font:
        """A fonte do id no tamanho pedido. Sem arquivo: a fonte padrão do Pygame."""
        key = (font_id, size)
        if key not in self._fonts:
            path = self._find(font_id, (FONTS_FOLDER,), FONT_EXTENSIONS)
            if path is None:
                log.warning("asset_missing: %s/%s", FONTS_FOLDER, font_id)
            self._fonts[key] = pygame.font.Font(path, size)
        return self._fonts[key]

    def forget(self) -> None:
        """Libera as imagens guardadas, como as do mapa anterior. Voltam ao serem pedidas."""
        self._images.clear()
        self._animations.clear()

    def _frames(self, asset_id: str) -> list[tuple[Image, float]]:
        path = self._find(asset_id, self._layers, IMAGE_EXTENSIONS)
        if path is None:
            log.warning("asset_missing: %s", asset_id)
            return [(self._canvas.load(_missing_image()), 0.0)]
        # O Pygame dá a duração de cada quadro em milissegundos.
        return [
            (self._canvas.load(frame), ms / 1000) for frame, ms in pygame.image.load_animation(path)
        ]

    def _read(self, asset_id: str) -> pygame.Surface:
        path = self._find(asset_id, self._layers, IMAGE_EXTENSIONS)
        if path is None:
            log.warning("asset_missing: %s", asset_id)
            return _missing_image()
        return pygame.image.load(path)

    def _find(
        self, asset_id: str, folders: Sequence[str], extensions: Sequence[str]
    ) -> Path | None:
        if not ASSET_ID.fullmatch(asset_id):
            raise ValueError(f"id de asset inválido: {asset_id!r}")
        for folder in folders:
            for extension in extensions:
                path = self._root / folder / f"{asset_id}{extension}"
                if path.is_file():
                    return path
        return None


def _missing_image() -> pygame.Surface:
    surface = pygame.Surface((_MISSING_SIZE, _MISSING_SIZE))
    surface.fill((255, 0, 255))
    for y in range(0, _MISSING_SIZE, _MISSING_SQUARE):
        for x in range(0, _MISSING_SIZE, _MISSING_SQUARE):
            if (x + y) // _MISSING_SQUARE % 2:
                surface.fill((0, 0, 0), (x, y, _MISSING_SQUARE, _MISSING_SQUARE))
    return surface
