"""AssetStore: acha um asset pelo id, camada por camada (docs/05, "Trocar os assets").

É o único lugar do jogo que conhece pastas e extensões. O resto pede
`portraits/forest_wolf` e recebe uma imagem; o tamanho na tela vem dos dados.

O editor também grava por aqui a máscara que pintou (`save`): ela vai para a primeira
camada, `game`, com a linha no `CREDITS.csv`, porque é arte feita à mão.
"""

import csv
import datetime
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

# Linha do CREDITS.csv para o que o editor grava (docs/05, "Pastas e nomes").
CREDITS = "CREDITS.csv"
CREDITS_FIELDS = ("file", "origin", "author_or_tool", "date", "license", "notes")
EDITOR_CREDIT = {"origin": "hand", "author_or_tool": "map_editor", "license": "própria"}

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
        # Arquivo e data de cada id entregue, para o `--watch-assets` ver o que mudou.
        self._served: dict[str, tuple[Path | None, float]] = {}
        self.generation = 0
        """Sobe a cada recarga: quem montou imagens com os assets (andares) refaz."""
        # Imagens em edição, ainda não gravadas, como a máscara que o editor pinta.
        self._edited: dict[str, pygame.Surface] = {}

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
        Em edição (`put`), devolve a própria imagem editada, sem cópia.
        """
        if asset_id in self._edited:
            return self._edited[asset_id]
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

    def put(self, asset_id: str, surface: pygame.Surface) -> None:
        """Usa `surface` no lugar do arquivo até `save`, como a máscara que o editor pinta."""
        self._find(asset_id, (), IMAGE_EXTENSIONS)  # confere o id
        self._edited[asset_id] = surface

    def edited(self, asset_id: str) -> pygame.Surface | None:
        return self._edited.get(asset_id)

    def discard(self, asset_id: str) -> None:
        """Esquece a edição: volta a valer o arquivo."""
        self._edited.pop(asset_id, None)

    def freeze(self, asset_id: str) -> bytes:
        """Uma cópia da imagem em edição, para desfazer depois com `thaw`."""
        return pygame.image.tobytes(self._edited[asset_id], "RGBA")

    def thaw(self, asset_id: str, frozen: bytes) -> None:
        """Volta a imagem em edição à cópia feita por `freeze`."""
        size = self._edited[asset_id].get_size()
        self._edited[asset_id] = pygame.image.frombytes(frozen, size, "RGBA")

    def save(self, asset_id: str) -> None:
        """Grava a imagem em edição na primeira camada, em PNG, com a linha no CREDITS.csv.

        Apaga a outra extensão do mesmo id nessa camada, para não haver dois arquivos.
        """
        layer = self._root / self._layers[0]
        path = layer / f"{asset_id}.png"
        path.parent.mkdir(parents=True, exist_ok=True)
        pygame.image.save(self._edited[asset_id], path)
        for extension in IMAGE_EXTENSIONS:
            other = path.with_suffix(extension)
            if other != path and other.is_file():
                other.unlink()
        self._served.pop(asset_id, None)
        self._credit(path.relative_to(self._root).as_posix())

    def available(self, folder: str) -> list[str]:
        """Os ids de imagem que existem em alguma camada dentro de `folder`, como `textures`."""
        found = set()
        for layer in self._layers:
            base = self._root / layer
            for path in (base / folder).rglob("*") if (base / folder).is_dir() else ():
                if path.suffix in IMAGE_EXTENSIONS:
                    asset_id = path.relative_to(base).with_suffix("").as_posix()
                    if ASSET_ID.fullmatch(asset_id):
                        found.add(asset_id)
        return sorted(found)

    def reload_changed(self) -> bool:
        """Recarrega os ids cujo arquivo mudou, apareceu ou sumiu desde que foram entregues.

        As imagens trocam de conteúdo sem trocar de objeto: quem as guarda vê a nova.
        Devolve se algo mudou; nesse caso, `generation` sobe.
        """
        changed = [
            asset_id
            for asset_id, served in self._served.items()
            if self._stamp(self._find(asset_id, self._layers, IMAGE_EXTENSIONS)) != served
        ]
        for asset_id in changed:
            log.info("asset_reloaded: %s", asset_id)
            if asset_id in self._images:
                self._canvas.replace(self._images[asset_id], self._read(asset_id))
            if asset_id in self._animations:
                self._animations[asset_id].set_frames(self._frames(asset_id))
            if asset_id not in self._images and asset_id not in self._animations:
                self._locate(asset_id)  # só fundido num andar: basta anotar a nova data
        if changed:
            self.generation += 1
        return bool(changed)

    def forget(self) -> None:
        """Libera as imagens guardadas, como as do mapa anterior. Voltam ao serem pedidas."""
        self._images.clear()
        self._animations.clear()

    def _frames(self, asset_id: str) -> list[tuple[Image, float]]:
        path = self._locate(asset_id)
        if path is None:
            log.warning("asset_missing: %s", asset_id)
            return [(self._canvas.load(_missing_image()), 0.0)]
        # O Pygame dá a duração de cada quadro em milissegundos.
        return [
            (self._canvas.load(frame), ms / 1000) for frame, ms in pygame.image.load_animation(path)
        ]

    def _read(self, asset_id: str) -> pygame.Surface:
        path = self._locate(asset_id)
        if path is None:
            log.warning("asset_missing: %s", asset_id)
            return _missing_image()
        return pygame.image.load(path)

    def _locate(self, asset_id: str) -> Path | None:
        path = self._find(asset_id, self._layers, IMAGE_EXTENSIONS)
        self._served[asset_id] = self._stamp(path)
        return path

    def _credit(self, relative: str) -> None:
        path = self._root / CREDITS
        rows = []
        if path.is_file():
            with path.open(encoding="utf-8", newline="") as file:
                rows = list(csv.DictReader(file))
        stem = relative.rsplit(".", 1)[0]
        rows = [row for row in rows if row["file"].rsplit(".", 1)[0] != stem]
        today = datetime.date.today().isoformat()
        rows.append({"file": relative, **EDITOR_CREDIT, "date": today, "notes": ""})
        with path.open("w", encoding="utf-8", newline="") as file:
            writer = csv.DictWriter(file, CREDITS_FIELDS, lineterminator="\n")
            writer.writeheader()
            writer.writerows(rows)

    @staticmethod
    def _stamp(path: Path | None) -> tuple[Path | None, float]:
        return path, path.stat().st_mtime if path is not None else 0.0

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
