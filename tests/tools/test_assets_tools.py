import json
import shutil
from pathlib import Path

import pytest
from PIL import Image

import check_assets
import make_placeholder

REAL = make_placeholder.ROOT


@pytest.fixture
def root(tmp_path: Path) -> Path:
    """Um repositório mínimo: data/ real, provisórios gerados, fontes reais e um src/ limpo."""
    shutil.copytree(REAL / "data", tmp_path / "data")
    shutil.copytree(REAL / "assets" / "fonts", tmp_path / "assets" / "fonts")
    (tmp_path / "src").mkdir()
    make_placeholder.generate(tmp_path / "data", tmp_path / "assets")
    return tmp_path


def cite(root: Path, asset_id: str) -> None:
    path = root / "data" / "ui" / "extra.json"
    path.write_text(json.dumps({"image": asset_id}), encoding="utf-8")


def add_art(root: Path, asset_id: str, size: tuple[int, int], credited: bool = True) -> None:
    path = root / "assets" / "game" / f"{asset_id}.webp"
    path.parent.mkdir(parents=True, exist_ok=True)
    Image.new("RGB", size).save(path)
    if credited:
        with (root / "assets" / "CREDITS.csv").open("a", encoding="utf-8") as file:
            if file.tell() == 0:
                file.write("file,origin,author_or_tool,date,license,notes\n")
            file.write(f"game/{asset_id}.webp,hand,Pedro,2026-12-16,própria,\n")


def test_ids_are_the_strings_of_data_with_an_asset_folder(root: Path) -> None:
    cite(root, "portraits/forest_wolf")

    ids = make_placeholder.referenced_ids(root / "data")

    assert {"ui/panel", "ui/title_background", "portraits/forest_wolf"} <= ids
    assert "game" not in ids and "#FFFFFF" not in ids


def test_same_id_always_gives_the_same_image() -> None:
    first = make_placeholder.generic("portraits/forest_wolf")
    again = make_placeholder.generic("portraits/forest_wolf")
    other = make_placeholder.generic("portraits/hero_01")

    assert first.tobytes() == again.tobytes() != other.tobytes()
    assert first.size == (512, 512)


def test_generate_makes_what_is_cited_and_removes_what_is_not(root: Path) -> None:
    cite(root, "icons/tag_fire")
    make_placeholder.generate(root / "data", root / "assets")
    assert (root / "assets" / "placeholder" / "icons" / "tag_fire.png").is_file()

    cite(root, "icons/tag_water")
    make_placeholder.generate(root / "data", root / "assets")

    assert not (root / "assets" / "placeholder" / "icons" / "tag_fire.png").exists()


def test_generated_repository_passes(root: Path) -> None:
    assert check_assets.check(root) == []


def test_cited_id_without_any_file_fails(root: Path) -> None:
    cite(root, "portraits/forest_wolf")

    assert check_assets.check(root) == [
        "asset_missing: portraits/forest_wolf (rode tools/make_placeholder.py)"
    ]


def test_final_art_needs_the_placeholder_proportion_and_a_credit(root: Path) -> None:
    add_art(root, "ui/panel", (300, 300))  # provisório 48 x 48: mesma proporção
    add_art(root, "ui/title_background", (1000, 1000), credited=False)  # provisório 16:9

    errors = check_assets.check(root)

    assert len(errors) == 2
    assert "falta a linha no assets/CREDITS.csv" in errors[0]
    assert "proporção 1000 x 1000" in errors[1]


def test_portraits_must_be_square(root: Path) -> None:
    cite(root, "portraits/forest_wolf")
    make_placeholder.generate(root / "data", root / "assets")
    add_art(root, "portraits/forest_wolf", (512, 400))

    assert any("retrato precisa ser quadrado" in error for error in check_assets.check(root))


def test_asset_paths_in_code_or_data_fail(root: Path) -> None:
    (root / "src" / "scene.py").write_text('IMAGE = "portraits/wolf.webp"\n', encoding="utf-8")
    cite(root, "assets/ui/panel")

    errors = check_assets.check(root)

    assert "src/scene.py:1: peça o asset pelo id, sem caminho nem extensão" in errors
    assert any(error.startswith("data/ui/extra.json:1") for error in errors)


def test_missing_lists_what_is_still_placeholder(root: Path) -> None:
    add_art(root, "ui/panel", (96, 96))

    assert check_assets.missing(root) == ["ui/title_background  (1920 x 1080 px)"]
