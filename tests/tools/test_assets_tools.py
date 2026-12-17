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

    lines = check_assets.missing(root)

    assert lines[0] == "ui/title_background  (1920 x 1080 px)"
    assert not any(line.startswith("ui/panel") for line in lines)


def test_placeholder_textures_repeat_without_a_seam(root: Path) -> None:
    texture = make_placeholder.texture("textures/forest/grass")

    assert texture.size == (512, 512)
    assert check_assets.check(root) == []


def test_texture_with_a_seam_or_the_wrong_size_fails(root: Path) -> None:
    add_art(root, "textures/forest/grass", (512, 512))
    gradient = Image.linear_gradient("L").resize((512, 512)).rotate(90)  # clareia para a direita
    gradient.convert("RGB").save(root / "assets" / "game" / "textures" / "forest" / "grass.webp")
    add_art(root, "textures/forest/dirt", (256, 256))

    errors = check_assets.check(root)

    assert (
        "game/textures/forest/grass.webp: emenda visível entre as bordas esquerda e direita"
        in errors
    )
    assert "game/textures/forest/dirt.webp: textura precisa ter 512 x 512 px (256 x 256)" in errors


def test_illustrations_of_a_map_have_its_size(root: Path) -> None:
    game_map = json.loads((root / "data" / "maps" / "sandbox.json").read_text(encoding="utf-8"))
    for number in (0, 1):
        game_map["floors"][number]["base"] = {"image": f"maps/sandbox/floor_{number}"}
    (root / "data" / "maps" / "sandbox.json").write_text(json.dumps(game_map), encoding="utf-8")
    make_placeholder.generate(root / "data", root / "assets")

    with Image.open(root / "assets" / "placeholder" / "maps" / "sandbox" / "floor_1.png") as upper:
        assert upper.size == (60 * 48, 40 * 48)
        assert upper.getpixel((0, 0))[3] == 0  # acima do andar 0, aberto fora da faixa
    assert check_assets.check(root) == []

    add_art(root, "maps/sandbox/floor_1", (300, 300))

    assert any("ilustrações com tamanhos diferentes" in error for error in check_assets.check(root))


def test_props_placeholders_have_the_size_of_the_data(root: Path) -> None:
    with Image.open(root / "assets" / "placeholder" / "props" / "forest" / "log.png") as log:
        assert log.size == (3 * 48, round(0.8 * 48))
        assert log.mode == "RGBA"


def test_props_that_move_get_an_animated_webp_placeholder(root: Path) -> None:
    folder = root / "assets" / "placeholder" / "props" / "forest"

    with Image.open(folder / "campfire.webp") as fire:
        assert fire.n_frames == make_placeholder.ANIMATED_FRAMES
        assert fire.size == (round(1.2 * 48), round(1.2 * 48))
    assert not (folder / "campfire.png").exists()
    assert (folder / "barrel.png").is_file()
