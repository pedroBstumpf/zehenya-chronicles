from collections.abc import Iterator
from pathlib import Path

import pygame
import pytest
from PIL import Image

from zehenya.engine.assets import AssetStore
from zehenya.engine.camera import Camera
from zehenya.engine.canvas import Canvas
from zehenya.engine.floors import (
    FloorBaker,
    FloorLook,
    FloorRecipe,
    FloorRenderer,
    Sprite,
    StampRecipe,
)

GREEN = (0, 200, 0)
RED = (200, 0, 0)
BLUE = (0, 0, 200)


@pytest.fixture
def canvas() -> Iterator[Canvas]:
    canvas = Canvas("Teste", (96, 48))
    yield canvas
    canvas.close()


@pytest.fixture
def baker(tmp_path: Path, canvas: Canvas) -> FloorBaker:
    return FloorBaker(AssetStore(tmp_path, ["placeholder"], canvas), canvas)


def art(root: Path, asset_id: str, image: Image.Image) -> None:
    path = root / "placeholder" / f"{asset_id}.png"
    path.parent.mkdir(parents=True, exist_ok=True)
    image.save(path)


def rgba(surface: pygame.Surface, x: int, y: int) -> tuple[int, int, int, int]:
    color = surface.get_at((x, y))
    return color.r, color.g, color.b, color.a


def test_texture_repeats_from_the_top_left_corner(tmp_path: Path, baker: FloorBaker) -> None:
    texture = Image.new("RGB", (32, 32), GREEN)
    texture.paste(RED, (0, 0, 16, 32))  # metade esquerda vermelha
    art(tmp_path, "textures/grass", texture)

    floor = baker.fuse(FloorRecipe((2, 1), base_texture="textures/grass"))

    assert floor.get_size() == (96, 48)
    assert rgba(floor, 32 + 4, 10) == (*RED, 255)
    assert rgba(floor, 32 + 20, 10) == (*GREEN, 255)


def test_illustration_is_stretched_to_the_map_size(tmp_path: Path, baker: FloorBaker) -> None:
    art(tmp_path, "maps/test/floor_0", Image.new("RGB", (20, 10), BLUE))

    floor = baker.fuse(FloorRecipe((2, 1), base_image="maps/test/floor_0"))

    assert rgba(floor, 95, 47) == (*BLUE, 255)


def test_paint_mask_channel_is_the_weight_of_its_texture(tmp_path: Path, baker: FloorBaker) -> None:
    art(tmp_path, "textures/grass", Image.new("RGB", (32, 32), GREEN))
    art(tmp_path, "textures/dirt", Image.new("RGB", (32, 32), RED))
    art(tmp_path, "textures/water", Image.new("RGB", (32, 32), BLUE))
    mask = Image.new("RGBA", (24, 12), (0, 0, 0, 0))
    mask.paste((255, 0, 0, 0), (0, 0, 8, 12))  # R: terra à esquerda
    mask.paste((0, 255, 0, 0), (8, 0, 16, 12))  # G: água no meio
    art(tmp_path, "maps/test/paint_0", mask)

    def fuse(base: str | None) -> pygame.Surface:
        return baker.fuse(
            FloorRecipe(
                (2, 1),
                base_texture=base,
                paint_mask="maps/test/paint_0",
                paint_textures=("textures/dirt", "textures/water"),
            )
        )

    ground = fuse("textures/grass")
    assert rgba(ground, 5, 20) == (*RED, 255)
    assert rgba(ground, 48, 20) == (*BLUE, 255)
    assert rgba(ground, 90, 20) == (*GREEN, 255)

    upper = fuse(None)  # sem fundo: aberto onde nada foi pintado
    assert rgba(upper, 5, 20) == (*RED, 255)
    assert rgba(upper, 90, 20)[3] == 0


def test_stamp_has_size_in_meters_rotation_flip_and_tint(tmp_path: Path, baker: FloorBaker) -> None:
    piece = Image.new("RGBA", (40, 20), (255, 255, 255, 255))
    piece.paste((0, 0, 0, 255), (0, 0, 20, 20))  # metade esquerda preta
    art(tmp_path, "props/plank", piece)

    def fuse(**fields: object) -> pygame.Surface:
        stamp = StampRecipe("props/plank", center=(1, 1), size=(1, 0.5), **fields)  # type: ignore[arg-type]
        return baker.fuse(FloorRecipe((2, 2), stamps=(stamp,)))

    plain = fuse()
    assert rgba(plain, 48 - 12, 48)[:3] == (0, 0, 0)
    assert rgba(plain, 48 + 12, 48)[:3] == (255, 255, 255)
    assert rgba(plain, 48, 48 - 18)[3] == 0  # 0,5 m de altura: 12 px para cada lado

    assert rgba(fuse(flip=True), 48 - 12, 48)[:3] == (255, 255, 255)
    assert rgba(fuse(tint=(255, 0, 0)), 48 + 12, 48)[:3] == (255, 0, 0)

    turned = fuse(rotation=90)  # sentido do relógio: a ponta esquerda vai para cima
    assert rgba(turned, 48, 48 - 12)[:3] == (0, 0, 0)
    assert rgba(turned, 48, 48 + 12)[:3] == (255, 255, 255)


def test_missing_asset_still_bakes_with_the_magenta_square(baker: FloorBaker) -> None:
    floor = baker.fuse(FloorRecipe((1, 1), base_texture="textures/nothing"))

    assert rgba(floor, 0, 0) == (255, 0, 255, 255)


def test_floors_are_drawn_with_the_look_of_their_distance_to_the_focus(canvas: Canvas) -> None:
    white = pygame.Surface((96, 48))
    white.fill((255, 255, 255))
    floors = [canvas.load(white), canvas.load(white)]
    camera = Camera((96, 48), (2, 1))
    looks = {-1: FloorLook(scale=0.5, tint=(128, 128, 128)), 0: FloorLook(alpha=0)}

    canvas.clear((0, 0, 0))
    FloorRenderer(looks).draw(canvas, camera, floors, focus=1, size=(2, 1))
    shot = canvas.snapshot()

    # O andar de baixo ocupa a metade do meio, mais escuro; o foco, invisível aqui.
    assert shot.get_at((48, 24))[:3] == (128, 128, 128)
    assert shot.get_at((5, 24))[:3] == (0, 0, 0)

    canvas.clear((0, 0, 0))
    FloorRenderer(looks).draw(canvas, camera, floors, focus=0, size=(2, 1))
    assert canvas.snapshot().get_at((48, 24))[:3] == (0, 0, 0)  # distância +1: sem aparência


def test_live_objects_follow_their_floor_look(canvas: Canvas) -> None:
    black = pygame.Surface((96, 48))
    red = pygame.Surface((4, 4))
    red.fill((255, 0, 0))
    floors = [canvas.load(black), canvas.load(black)]
    sprite = Sprite(canvas.load(red), center=(0.5, 0.5), size=(0.5, 0.5))
    camera = Camera((96, 48), (2, 1))
    looks = {-1: FloorLook(scale=0.5, tint=(128, 128, 128)), 0: FloorLook(alpha=0)}

    canvas.clear((0, 0, 0))
    FloorRenderer(looks).draw(canvas, camera, floors, focus=1, size=(2, 1), sprites=[[sprite], []])
    shot = canvas.snapshot()

    # No andar de baixo, metade do tamanho em torno do centro e mais escuro.
    assert shot.get_at((36, 24))[:3] == (128, 0, 0)
    assert shot.get_at((24, 24))[:3] == (0, 0, 0)


def test_a_piece_of_the_floor_matches_the_same_piece_of_the_whole(
    tmp_path: Path, baker: FloorBaker
) -> None:
    noise = Image.effect_noise((40, 40), 60).convert("RGB")
    art(tmp_path, "textures/grass", noise)
    art(tmp_path, "textures/dirt", Image.new("RGB", (32, 32), RED))
    mask = Image.radial_gradient("L").resize((30, 15)).convert("RGBA")
    art(tmp_path, "maps/test/paint_0", mask)
    art(tmp_path, "props/rock", Image.new("RGBA", (10, 10), BLUE))
    recipe = FloorRecipe(
        (2.5, 1.25),
        base_texture="textures/grass",
        paint_mask="maps/test/paint_0",
        paint_textures=("textures/dirt",),
        stamps=(StampRecipe("props/rock", (1.2, 0.6), (0.5, 0.5), rotation=30),),
    )

    whole = pygame.surfarray.array3d(baker.fuse(recipe)).astype(int)
    piece = pygame.surfarray.array3d(baker.fuse(recipe, (37, 11, 30, 25))).astype(int)

    assert abs(piece - whole[37:67, 11:36]).max() <= 3


def test_sprite_alpha_adds_to_the_floor_look(canvas: Canvas) -> None:
    black = pygame.Surface((96, 48))
    white = pygame.Surface((4, 4))
    white.fill((255, 255, 255))
    sprite = Sprite(canvas.load(white), center=(1, 0.5), size=(1, 1), alpha=128)
    camera = Camera((96, 48), (2, 1))

    canvas.clear((0, 0, 0))
    FloorRenderer({0: FloorLook()}).draw(
        canvas, camera, [canvas.load(black)], focus=0, size=(2, 1), sprites=[[sprite]]
    )

    assert canvas.snapshot().get_at((48, 24))[0] == pytest.approx(128, abs=2)


def test_opaque_cells_say_where_the_floor_has_ground(tmp_path: Path, baker: FloorBaker) -> None:
    plank = Image.new("RGBA", (48, 48), (*RED, 255))
    art(tmp_path, "props/plank", plank)
    recipe = FloorRecipe((2, 1), stamps=(StampRecipe("props/plank", (0.5, 0.5), (1, 1)),))

    cells = baker.opaque_cells(recipe, 0.25)

    assert cells.shape == (4, 8)  # linhas, colunas
    assert cells[:, :4].all()  # a tábua cobre o metro da esquerda
    assert not cells[:, 4:].any()  # o resto é abertura
