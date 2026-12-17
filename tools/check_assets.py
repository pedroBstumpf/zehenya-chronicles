"""Confere os assets (docs/05, "O que o check_assets.py confere").

Uso: `uv run python tools/check_assets.py` (sai com erro se algo falhar) ou
`uv run python tools/check_assets.py --missing` (lista o que ainda é provisório).

Os animados e o `--fix` entram na F1-02; veja o docs/05.
"""

import csv
import json
import re
import sys
from pathlib import Path

import numpy as np
from PIL import Image

from make_placeholder import ASSET_ID, PLACEHOLDER, ROOT, TEXTURE_SIZE, referenced_ids

IMAGE_EXTENSIONS = (".png", ".webp")
FONT_EXTENSIONS = (".ttf", ".otf")
MAX_BYTES = 5 * 1024 * 1024
ASPECT_TOLERANCE = 0.01
# Emenda visível: a diferença entre bordas opostas passa de 3x a diferença média entre
# pixels vizinhos, mais 4 tons de cinza de folga.
SEAM_FACTOR = 3
SEAM_MARGIN = 4.0
# Ordem de troca da F5-03: interface e título, retratos, kits, eventos e mapa-múndi.
SWAP_ORDER = (
    "ui",
    "portraits",
    "frames",
    "textures",
    "props",
    "effects",
    "icons",
    "maps",
    "events",
    "world",
)
# Caminho ou extensão de asset dentro de um texto entre aspas. Só o AssetStore pode.
PATH_IN_TEXT = re.compile(r"""["'](?:[^"'\n]*\.(?:png|webp|ttf|otf|ogg)|assets/[^"'\n]*)["']""")
ASSET_STORE = Path("src/zehenya/engine/assets.py")


def layers(root: Path) -> list[str]:
    config = json.loads((root / "data" / "config" / "assets.json").read_text(encoding="utf-8"))
    result: list[str] = config["layers"]
    return result


def find(root: Path, layer: str, asset_id: str) -> Path | None:
    for extension in IMAGE_EXTENSIONS:
        path = root / "assets" / layer / f"{asset_id}{extension}"
        if path.is_file():
            return path
    return None


def check(root: Path = ROOT) -> list[str]:
    """Todos os problemas encontrados, um por linha. Lista vazia: tudo certo."""
    errors: list[str] = []
    ids = referenced_ids(root / "data")
    names = layers(root)
    for asset_id in sorted(ids):
        if not any(find(root, layer, asset_id) for layer in names):
            errors.append(f"asset_missing: {asset_id} (rode tools/make_placeholder.py)")
    for layer in names:
        errors += _check_layer(root, layer)
    errors += _check_textures(root, ids, names)
    errors += _check_map_illustrations(root, names)
    errors += _check_fonts(root)
    errors += _check_paths_in_code(root)
    return errors


def missing(root: Path = ROOT) -> list[str]:
    """Ids que só existem como provisório, na ordem de troca, com o tamanho sugerido."""
    names = [layer for layer in layers(root) if layer != PLACEHOLDER]
    lines = []
    for asset_id in sorted(referenced_ids(root / "data"), key=_swap_key):
        if any(find(root, layer, asset_id) for layer in names):
            continue
        placeholder = find(root, PLACEHOLDER, asset_id)
        size = "sem provisório" if placeholder is None else "{} x {} px".format(*_size(placeholder))
        lines.append(f"{asset_id}  ({size})")
    return lines


def _check_layer(root: Path, layer: str) -> list[str]:
    errors = []
    folder = root / "assets" / layer
    credits = _credits(root) if layer != PLACEHOLDER else set()
    for path in sorted(p for p in folder.rglob("*") if p.is_file()) if folder.is_dir() else []:
        relative = path.relative_to(root / "assets").as_posix()
        asset_id = path.relative_to(folder).with_suffix("").as_posix()
        if path.suffix not in IMAGE_EXTENSIONS:
            errors.append(f"{relative}: formato aceito é PNG ou WebP")
            continue
        if path.stat().st_size > MAX_BYTES:
            errors.append(f"{relative}: mais de 5 MB")
        if not ASSET_ID.fullmatch(asset_id):
            errors.append(f"{relative}: nome fora do padrão (pasta conhecida e snake_case)")
        width, height = _size(path)
        if asset_id.startswith("portraits/") and width != height:
            errors.append(f"{relative}: retrato precisa ser quadrado ({width} x {height})")
        if layer == PLACEHOLDER:
            continue
        if relative not in credits:
            errors.append(f"{relative}: falta a linha no assets/CREDITS.csv")
        placeholder = find(root, PLACEHOLDER, asset_id)
        if placeholder is not None:
            p_width, p_height = _size(placeholder)
            if abs(width / height - p_width / p_height) > ASPECT_TOLERANCE * p_width / p_height:
                errors.append(
                    f"{relative}: proporção {width} x {height} diferente do provisório "
                    f"({p_width} x {p_height})"
                )
    return errors


def _check_textures(root: Path, ids: set[str], names: list[str]) -> list[str]:
    """Texturas de pincel: 512 x 512 px e sem emenda ao se repetirem (docs/14 §11)."""
    errors = []
    for asset_id in sorted(i for i in ids if i.startswith("textures/")):
        path = _resolve(root, names, asset_id)
        if path is None:
            continue
        relative = path.relative_to(root / "assets").as_posix()
        with Image.open(path) as image:
            gray = np.asarray(image.convert("L"), dtype=np.float32)
        if gray.shape != (TEXTURE_SIZE, TEXTURE_SIZE):
            height, width = gray.shape
            errors.append(f"{relative}: textura precisa ter 512 x 512 px ({width} x {height})")
            continue
        for axis, edges in ((1, "esquerda e direita"), (0, "de cima e de baixo")):
            inner = float(np.abs(np.diff(gray, axis=axis)).mean())
            edge = float(np.abs(np.take(gray, 0, axis=axis) - np.take(gray, -1, axis=axis)).mean())
            if edge > SEAM_FACTOR * inner + SEAM_MARGIN:
                errors.append(f"{relative}: emenda visível entre as bordas {edges}")
    return errors


def _check_map_illustrations(root: Path, names: list[str]) -> list[str]:
    """As ilustrações de andar de um mapa: o mesmo tamanho e a proporção do mapa."""
    errors = []
    for path in sorted((root / "data" / "maps").glob("*.json")):
        game_map = json.loads(path.read_text(encoding="utf-8"))
        images = [
            f["base"]["image"] for f in game_map["floors"] if "image" in (f.get("base") or {})
        ]
        sizes = {}
        for asset_id in images:
            found = _resolve(root, names, asset_id)
            if found is not None:
                sizes[asset_id] = _size(found)
        if len(set(sizes.values())) > 1:
            listed = ", ".join(f"{i} ({w} x {h})" for i, (w, h) in sizes.items())
            errors.append(f"mapa '{game_map['id']}': ilustrações com tamanhos diferentes: {listed}")
        map_ratio = game_map["size"][0] / game_map["size"][1]
        for asset_id, (width, height) in sizes.items():
            if abs(width / height - map_ratio) > ASPECT_TOLERANCE * map_ratio:
                errors.append(
                    f"mapa '{game_map['id']}': {asset_id} ({width} x {height}) não tem a "
                    f"proporção do mapa ({game_map['size'][0]} x {game_map['size'][1]} m)"
                )
    return errors


def _resolve(root: Path, names: list[str], asset_id: str) -> Path | None:
    """O arquivo que o jogo vai usar: o da primeira camada que tiver o id."""
    return next((p for layer in names if (p := find(root, layer, asset_id))), None)


def _check_fonts(root: Path) -> list[str]:
    fonts = json.loads((root / "data" / "config" / "fonts.json").read_text(encoding="utf-8"))
    errors = []
    for role, spec in fonts.items():
        files = [root / "assets" / "fonts" / f"{spec['font']}{ext}" for ext in FONT_EXTENSIONS]
        if not any(path.is_file() for path in files):
            errors.append(
                f"fonts.json: a fonte '{spec['font']}' do papel '{role}' não está em assets/fonts/"
            )
    return errors


def _check_paths_in_code(root: Path) -> list[str]:
    errors = []
    sources = [*(root / "src").rglob("*.py"), *(root / "data").rglob("*.json")]
    for path in sorted(sources):
        relative = path.relative_to(root)
        if relative == ASSET_STORE:
            continue
        for number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), start=1):
            if PATH_IN_TEXT.search(line):
                where = f"{relative.as_posix()}:{number}"
                errors.append(f"{where}: peça o asset pelo id, sem caminho nem extensão")
    return errors


def _credits(root: Path) -> set[str]:
    path = root / "assets" / "CREDITS.csv"
    if not path.is_file():
        return set()
    with path.open(encoding="utf-8", newline="") as file:
        return {row["file"] for row in csv.DictReader(file)}


def _size(path: Path) -> tuple[int, int]:
    with Image.open(path) as image:
        return image.size


def _swap_key(asset_id: str) -> tuple[int, str]:
    category = asset_id.split("/")[0]
    return SWAP_ORDER.index(category), asset_id


def main() -> int:
    if "--missing" in sys.argv[1:]:
        lines = missing()
        print("\n".join(lines) if lines else "Nenhum provisório: toda a arte é definitiva.")
        return 0
    errors = check()
    for error in errors:
        print(error, file=sys.stderr)
    print(f"{len(errors)} problema(s) nos assets." if errors else "Assets em ordem.")
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main())
