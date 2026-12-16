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

import numpy as np
from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "data"
ASSETS = ROOT / "assets"
PLACEHOLDER = "placeholder"
EXTENSION = ".png"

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

RGB = tuple[int, int, int]
Recipe = Callable[[dict[str, RGB]], Image.Image]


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


def make(asset_id: str, colors: dict[str, RGB]) -> Image.Image:
    recipe = RECIPES.get(asset_id)
    return recipe(colors) if recipe else generic(asset_id)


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
    name = asset_id.rsplit("/", 1)[-1]
    initials = "".join(part[0] for part in name.split("_") if part)[:3].upper()
    font = ImageFont.load_default(size=min(width, height) // 3)
    draw.text((width / 2, height / 2), initials, fill=(245, 240, 230, 255), font=font, anchor="mm")
    return image


RECIPES: dict[str, Recipe] = {
    "ui/panel": panel,
    "ui/title_background": title_background,
}


def generate(data: Path = DATA, assets: Path = ASSETS) -> list[str]:
    """Refaz assets/placeholder/ a partir de data/ e devolve os ids gerados."""
    out = assets / PLACEHOLDER
    ids = sorted(referenced_ids(data))
    colors = palette(data)
    wanted = {out / f"{asset_id}{EXTENSION}" for asset_id in ids}
    for old in out.rglob("*") if out.is_dir() else ():
        if old.is_file() and old not in wanted:
            old.unlink()
    for asset_id in ids:
        path = out / f"{asset_id}{EXTENSION}"
        path.parent.mkdir(parents=True, exist_ok=True)
        make(asset_id, colors).save(path)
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


def _rgb(value: str) -> RGB:
    value = value.lstrip("#")
    return int(value[0:2], 16), int(value[2:4], 16), int(value[4:6], 16)


def main() -> int:
    ids = generate()
    print(f"{len(ids)} provisórios em assets/{PLACEHOLDER}/")
    return 0


if __name__ == "__main__":
    sys.exit(main())
