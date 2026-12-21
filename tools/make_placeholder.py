"""Gera os assets provisórios de tudo o que `data/` cita (docs/05, "Os provisórios").

Uso: `uv run python tools/make_placeholder.py`. Refaz toda a pasta assets/placeholder/:
o mesmo id dá sempre a mesma imagem, e o que `data/` não cita mais é apagado.
Nunca retoque um provisório à mão: mude o gerador ou faça o definitivo.
"""

import hashlib
import json
import re
import sys
from collections.abc import Callable, Iterator
from pathlib import Path
from typing import Any

import numpy as np
from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "data"
ASSETS = ROOT / "assets"
PLACEHOLDER = "placeholder"
EXTENSION = ".png"
# Os animados são WebP: o PNG animado não é aceito (docs/14 §11).
ANIMATED_EXTENSION = ".webp"

# Pastas de assets/game/ (docs/05, "Pastas e nomes"). Um texto de data/ com esse
# começo, como "portraits/forest_wolf", é um id de asset.
CATEGORIES = (
    "textures",
    "props",
    "maps",
    "portraits",
    "frames",
    "effects",
    "icons",
    "events",
    "world",
    "ui",
)
ASSET_ID = re.compile(rf"(?:{'|'.join(CATEGORIES)})(?:/[a-z0-9_]+)+")

# Tamanho de cada tipo (docs/05, "Dimensões"). O mapa-múndi sai menor, na mesma proporção.
SIZES = {
    "textures": (512, 512),
    "props": (96, 96),
    "maps": (512, 512),
    "portraits": (512, 512),
    "frames": (512, 512),
    "effects": (256, 256),
    "icons": (64, 64),
    "events": (1280, 720),
    "world": (1920, 1080),
    "ui": (256, 256),
}

# Escala dos mapas (docs/14 §1) e da máscara de pincelada (um ponto a cada 4 px).
PIXELS_PER_METER = 48
MASK_STEP = 4
TEXTURE_SIZE = 512

RGB = tuple[int, int, int]
Recipe = Callable[[dict[str, RGB]], Image.Image]

# Cor do provisório pelo nome: grama verde, terra marrom. O resto sai do id.
HINTS: dict[str, RGB] = {
    "grass": (86, 125, 62),
    "dirt": (120, 92, 60),
    "leaves": (150, 105, 45),
    "rock": (125, 122, 115),
    "stone": (140, 138, 130),
    "log": (110, 78, 50),
    "wood": (140, 100, 60),
    "bush": (60, 105, 55),
    "canopy": (45, 90, 45),
    "water": (60, 100, 140),
    "barrel": (130, 90, 55),
    "fire": (215, 110, 40),
    "chest": (150, 105, 50),
    "lever": (120, 120, 130),
    "door": (125, 85, 50),
}
# O prop depois de usado (baú aberto, alavanca puxada) ganha um miolo claro.
USED_SUFFIXES = ("_open", "_on")

# Props que se mexem pelo nome: o provisório sai animado, com tremulação.
ANIMATED_HINTS = ("campfire", "torch", "flag")
ANIMATED_FRAMES = 8
FRAME_MS = 120


def referenced_ids(data: Path = DATA) -> set[str]:
    """Todo texto de data/ que tem a forma de um id de asset."""
    return {
        text
        for path in data.rglob("*.json")
        for text in _strings(json.loads(path.read_text(encoding="utf-8")))
        if ASSET_ID.fullmatch(text)
    }


def palette(data: Path = DATA) -> dict[str, RGB]:
    raw: dict[str, str] = json.loads((data / "config" / "palette.json").read_text(encoding="utf-8"))
    return {name: _rgb(value) for name, value in raw.items()}


class Shapes:
    """O que data/ diz sobre o tamanho de cada asset de mapa, em pixels."""

    def __init__(self, data: Path = DATA) -> None:
        self.props: dict[str, tuple[int, int]] = {}
        self.floors: dict[str, tuple[tuple[int, int], int]] = {}  # tamanho e número do andar
        self.masks: dict[str, tuple[tuple[int, int], int]] = {}  # tamanho e número de texturas
        for path in sorted((data / "props").glob("*.json")):
            for prop in _read(path)["entries"]:
                for image in (prop["image"], prop.get("used_image")):
                    if image:
                        self.props[image] = _meters_to_pixels(prop["size"])
        interaction = data / "rules" / "interaction.json"
        if interaction.exists():
            door = _read(interaction)["door"]
            self.props[door["image"]] = _meters_to_pixels([1, door["thickness"]])
        for path in sorted((data / "maps").glob("*.json")):
            game_map = _read(path)
            size = _meters_to_pixels(game_map["size"])
            for number, floor in enumerate(game_map["floors"]):
                if (base := floor.get("base")) and "image" in base:
                    self.floors[base["image"]] = (size, number)
                if paint := floor.get("paint"):
                    mask_size = (-(-size[0] // MASK_STEP), -(-size[1] // MASK_STEP))
                    self.masks[paint["mask"]] = (mask_size, len(paint["textures"]))


def is_animated(asset_id: str) -> bool:
    name = asset_id.rsplit("/", 1)[-1]
    return asset_id.startswith("props/") and any(word in name for word in ANIMATED_HINTS)


def extension(asset_id: str) -> str:
    return ANIMATED_EXTENSION if is_animated(asset_id) else EXTENSION


def make(asset_id: str, colors: dict[str, RGB], shapes: Shapes | None = None) -> Image.Image:
    """O primeiro quadro, para os animados. Os quadros todos: `frames`."""
    return frames(asset_id, colors, shapes)[0]


def frames(
    asset_id: str, colors: dict[str, RGB], shapes: Shapes | None = None
) -> list[Image.Image]:
    """Os quadros do provisório: um só, salvo os props animados (`ANIMATED_HINTS`)."""
    shapes = shapes or Shapes()
    if is_animated(asset_id):
        size = shapes.props.get(asset_id, SIZES["props"])
        return [animated_prop(asset_id, size, frame) for frame in range(ANIMATED_FRAMES)]
    return [_still(asset_id, colors, shapes)]


def _still(asset_id: str, colors: dict[str, RGB], shapes: Shapes) -> Image.Image:
    recipe = RECIPES.get(asset_id)
    if recipe:
        return recipe(colors)
    if asset_id.startswith("textures/"):
        return texture(asset_id)
    if asset_id.startswith("effects/"):
        return effect(asset_id)
    if asset_id in shapes.props:
        return prop(asset_id, shapes.props[asset_id])
    if asset_id in shapes.floors:
        return floor_illustration(asset_id, *shapes.floors[asset_id])
    if asset_id in shapes.masks:
        return paint_mask(asset_id, *shapes.masks[asset_id])
    return generic(asset_id)


def panel(colors: dict[str, RGB]) -> Image.Image:
    """Moldura de 9 partes: couro, borda forte e filete de ouro. Canto = 1/4 do lado."""
    image = Image.new("RGBA", (48, 48), (0, 0, 0, 0))
    draw = ImageDraw.Draw(image)
    draw.rounded_rectangle(
        (0, 0, 47, 47),
        radius=10,
        fill=colors["leather_900"],
        outline=colors["leather_600"],
        width=2,
    )
    draw.rounded_rectangle((5, 5, 42, 42), radius=6, outline=colors["gold_500"], width=1)
    return image


def title_background(colors: dict[str, RGB]) -> Image.Image:
    """Couro com o centro mais claro e um filete de ouro perto da borda."""
    width, height = 1920, 1080
    y, x = np.mgrid[0:height, 0:width]
    distance = np.hypot((x - width / 2) / (width / 2), (y - height / 2) / (height / 2))
    t = np.clip(distance / 1.3, 0, 1)[..., None]
    center, edge = np.array(colors["leather_800"]), np.array(colors["leather_950"])
    pixels = (center * (1 - t) + edge * t).astype(np.uint8)
    image = Image.fromarray(pixels, "RGB")
    ImageDraw.Draw(image).rectangle(
        (32, 32, width - 33, height - 33), outline=colors["gold_700"], width=2
    )
    return image


def generic(asset_id: str) -> Image.Image:
    """Retângulo numa cor tirada do id, com as iniciais do nome. Legível, não bonito."""
    width, height = SIZES[asset_id.split("/")[0]]
    digest = hashlib.sha256(asset_id.encode()).digest()
    color = tuple(60 + byte % 120 for byte in digest[:3])
    image = Image.new("RGBA", (width, height), (*color, 255))
    draw = ImageDraw.Draw(image)
    draw.rectangle(
        (0, 0, width - 1, height - 1), outline=(20, 20, 20, 255), width=max(1, width // 64)
    )
    _initials(draw, asset_id, (width, height))
    return image


def effect(asset_id: str) -> Image.Image:
    """Branco com transparência, que o jogo pinta na cor do efeito: brilho redondo, anel
    (`ring`) ou feixe deitado, quatro vezes mais largo que alto (`beam`)."""
    side = SIZES["effects"][0]
    if "beam" in asset_id:
        height = side // 4
        y = np.abs(np.arange(height) - (height - 1) / 2) / (height / 2)
        alpha = np.clip(1 - y, 0, 1) ** 1.5
        channel = np.repeat((alpha * 255).astype(np.uint8)[:, None], side, axis=1)
    else:
        y, x = np.mgrid[0:side, 0:side]
        r = np.hypot(x + 0.5 - side / 2, y + 0.5 - side / 2) / (side / 2)
        if "ring" in asset_id:
            alpha = np.clip(1 - np.abs(r - 0.8) / 0.15, 0, 1)
        else:
            alpha = np.clip(1 - r, 0, 1) ** 1.6
        channel = (alpha * 255).astype(np.uint8)
    pixels = np.full((*channel.shape, 4), 255, dtype=np.uint8)
    pixels[..., 3] = channel
    return Image.fromarray(pixels, "RGBA")


def texture(asset_id: str) -> Image.Image:
    """Manchas largas e grão fino, que se repetem sem emenda: o ruído é periódico."""
    rng = _rng(asset_id)
    size = TEXTURE_SIZE
    shade = 0.8 + 0.35 * (_periodic_noise(rng, size, 8) - 0.5)
    shade += 0.2 * (_periodic_noise(rng, size, 64) - 0.5) + 0.06 * (rng.random((size, size)) - 0.5)
    pixels = np.array(_color(asset_id), dtype=np.float32) * shade[..., None]
    return Image.fromarray(np.clip(pixels, 0, 255).astype(np.uint8), "RGB")


def prop(asset_id: str, size: tuple[int, int]) -> Image.Image:
    """Peça com fundo transparente, no tamanho que os dados pedem (metros x 48 px)."""
    width, height = size
    color = _color(asset_id)
    image = Image.new("RGBA", size, (0, 0, 0, 0))
    draw = ImageDraw.Draw(image)
    if "canopy" in asset_id:
        # Copa: redonda, com a borda em tufos, para se ver que fica por cima de tudo.
        draw.ellipse((0, 0, width - 1, height - 1), fill=(*color, 255))
        draw.ellipse(
            (width // 6, height // 6, width * 5 // 6, height * 5 // 6),
            fill=tuple(min(255, c + 25) for c in color),
        )
        _initials(draw, asset_id, size)
        return image
    draw.rounded_rectangle(
        (0, 0, width - 1, height - 1),
        radius=min(width, height) // 4,
        fill=(*color, 255),
        outline=tuple(c // 2 for c in color),
        width=max(2, min(width, height) // 24),
    )
    if asset_id.endswith(USED_SUFFIXES):
        inset = min(width, height) // 5
        draw.rectangle(
            (inset, inset, width - 1 - inset, height - 1 - inset),
            fill=tuple(min(255, c + 70) for c in color),
        )
    _initials(draw, asset_id, size)
    return image


def animated_prop(asset_id: str, size: tuple[int, int], frame: int) -> Image.Image:
    """Um quadro do prop animado: o mesmo prop, com um miolo claro que pulsa."""
    image = prop(asset_id, size)
    draw = ImageDraw.Draw(image)
    pulse = 0.5 + 0.5 * np.sin(2 * np.pi * frame / ANIMATED_FRAMES)
    radius = min(size) * (0.15 + 0.12 * pulse)
    center = (size[0] / 2, size[1] / 2)
    draw.ellipse(
        (center[0] - radius, center[1] - radius, center[0] + radius, center[1] + radius),
        fill=(255, 220, 120, 255),
    )
    return image


def floor_illustration(asset_id: str, size: tuple[int, int], number: int) -> Image.Image:
    """Andar com grade de 1 m, que mostra a escala e a paralaxe. Acima do 0, só uma faixa."""
    width, height = size
    color = _color(asset_id)
    image = Image.new("RGBA", size, (0, 0, 0, 0))
    draw = ImageDraw.Draw(image)
    top, bottom = (0, height) if number == 0 else (int(height * 0.4), int(height * 0.6))
    draw.rectangle((0, top, width - 1, bottom - 1), fill=(*color, 255))
    for meters, x in enumerate(range(0, width, PIXELS_PER_METER)):
        line = (0, 0, 0, 90 if meters % 5 == 0 else 35)
        draw.line((x, top, x, bottom - 1), fill=line)
    for meters, y in enumerate(range(0, height, PIXELS_PER_METER)):
        if top <= y < bottom:
            draw.line((0, y, width - 1, y), fill=(0, 0, 0, 90 if meters % 5 == 0 else 35))
    return image


def paint_mask(asset_id: str, size: tuple[int, int], textures: int) -> Image.Image:
    """Manchas suaves, um canal por textura (R, G, B, A); canal sem textura fica vazio."""
    rng = _rng(asset_id)
    width, height = size
    channels = np.zeros((height, width, 4), dtype=np.uint8)
    for channel in range(textures):
        cells = rng.random((max(2, height // 40), max(2, width // 40))).astype(np.float32)
        noise = np.asarray(Image.fromarray(cells, "F").resize(size, Image.Resampling.BICUBIC))
        channels[..., channel] = (np.clip((noise - 0.6) * 5, 0, 1) * 255).astype(np.uint8)
    return Image.fromarray(channels, "RGBA")


def diamond(colors: dict[str, RGB]) -> Image.Image:
    """Losango branco com borda escura, que o jogo pinta na cor do Nível (`LevelDiamond`)."""
    side = 96
    image = Image.new("RGBA", (side, side), (0, 0, 0, 0))
    points = [(side / 2, 2), (side - 3, side / 2), (side / 2, side - 3), (2, side / 2)]
    ImageDraw.Draw(image).polygon(points, fill=(255, 255, 255, 255), outline=(40, 40, 40, 255))
    return image


RECIPES: dict[str, Recipe] = {
    "ui/panel": panel,
    "ui/title_background": title_background,
    "ui/diamond": diamond,
}


def generate(data: Path = DATA, assets: Path = ASSETS) -> list[str]:
    """Refaz assets/placeholder/ a partir de data/ e devolve os ids gerados."""
    out = assets / PLACEHOLDER
    ids = sorted(referenced_ids(data))
    colors = palette(data)
    shapes = Shapes(data)
    wanted = {out / f"{asset_id}{extension(asset_id)}" for asset_id in ids}
    for old in out.rglob("*") if out.is_dir() else ():
        if old.is_file() and old not in wanted:
            old.unlink()
    for asset_id in ids:
        path = out / f"{asset_id}{extension(asset_id)}"
        path.parent.mkdir(parents=True, exist_ok=True)
        first, *rest = frames(asset_id, colors, shapes)
        if rest:
            first.save(
                path, save_all=True, append_images=rest, duration=FRAME_MS, loop=0, lossless=True
            )
        else:
            first.save(path)
    return ids


def _strings(value: object) -> Iterator[str]:
    if isinstance(value, str):
        yield value
    elif isinstance(value, dict):
        for item in value.values():
            yield from _strings(item)
    elif isinstance(value, list):
        for item in value:
            yield from _strings(item)


def _read(path: Path) -> Any:  # noqa: ANN401  (JSON de data/, já conferido pelo check_content)
    return json.loads(path.read_text(encoding="utf-8"))


def _meters_to_pixels(size: list[float]) -> tuple[int, int]:
    return max(1, round(size[0] * PIXELS_PER_METER)), max(1, round(size[1] * PIXELS_PER_METER))


def _rng(asset_id: str) -> np.random.Generator:
    """Sorte com semente no id: o mesmo id dá sempre a mesma imagem."""
    return np.random.default_rng(int.from_bytes(hashlib.sha256(asset_id.encode()).digest()[:8]))


def _color(asset_id: str) -> RGB:
    name = asset_id.rsplit("/", 1)[-1]
    for word, color in HINTS.items():
        if word in name:
            return color
    digest = hashlib.sha256(asset_id.encode()).digest()
    return 60 + digest[0] % 120, 60 + digest[1] % 120, 60 + digest[2] % 120


def _periodic_noise(rng: np.random.Generator, size: int, cells: int) -> np.ndarray:
    """Ruído suave de `size` px que se repete: a grade sorteada é ampliada já repetida."""
    grid = np.tile(rng.random((cells, cells)).astype(np.float32), (3, 3))
    big = Image.fromarray(grid, "F").resize((3 * size, 3 * size), Image.Resampling.BICUBIC)
    return np.asarray(big)[size : 2 * size, size : 2 * size]


def _initials(draw: ImageDraw.ImageDraw, asset_id: str, size: tuple[int, int]) -> None:
    name = asset_id.rsplit("/", 1)[-1]
    initials = "".join(part[0] for part in name.split("_") if part)[:3].upper()
    font = ImageFont.load_default(size=max(8, min(size) // 3))
    draw.text(
        (size[0] / 2, size[1] / 2), initials, fill=(245, 240, 230, 255), font=font, anchor="mm"
    )


def _rgb(value: str) -> RGB:
    value = value.lstrip("#")
    return int(value[0:2], 16), int(value[2:4], 16), int(value[4:6], 16)


def main() -> int:
    ids = generate()
    print(f"{len(ids)} provisórios em assets/{PLACEHOLDER}/")
    return 0


if __name__ == "__main__":
    sys.exit(main())
