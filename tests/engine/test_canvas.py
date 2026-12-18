import gc
from collections.abc import Iterator

import pygame
import pytest
from pygame._sdl2 import video

from zehenya.engine.canvas import Canvas

BLUE = (0, 0, 255)
RED = (255, 0, 0)
GREEN = (0, 255, 0)


@pytest.fixture(params=[True, False], ids=["gpu", "cpu"])
def canvas(request: pytest.FixtureRequest) -> Iterator[Canvas]:
    # Sem janela, o SDL desenha pela CPU nos dois casos; o código testado é o mesmo do jogo.
    canvas = Canvas("Teste", (40, 20), use_gpu=request.param)
    canvas.clear(BLUE)
    yield canvas
    canvas.close()


def solid(color: tuple[int, int, int], size: tuple[int, int] = (4, 4)) -> pygame.Surface:
    surface = pygame.Surface(size, pygame.SRCALPHA)
    surface.fill(color)
    return surface


def pixel(canvas: Canvas, x: int, y: int) -> tuple[int, int, int]:
    color = canvas.snapshot().get_at((x, y))
    return color.r, color.g, color.b


def close_to(actual: tuple[int, int, int], expected: tuple[int, int, int]) -> bool:
    return all(abs(a - e) <= 2 for a, e in zip(actual, expected, strict=True))


def test_draws_the_image_only_inside_the_destination(canvas: Canvas) -> None:
    canvas.draw(canvas.load(solid(RED)), (10, 5, 4, 4))

    assert pixel(canvas, 11, 6) == RED
    assert pixel(canvas, 20, 6) == BLUE


def test_stretches_the_chosen_part_of_the_image(canvas: Canvas) -> None:
    halves = solid(RED, (2, 1))
    halves.set_at((1, 0), GREEN)

    canvas.draw(canvas.load(halves), (0, 0, 10, 10), src=(1, 0, 1, 1))

    assert pixel(canvas, 0, 0) == GREEN
    assert pixel(canvas, 9, 9) == GREEN


def test_part_of_the_crop_outside_the_image_stays_empty(canvas: Canvas) -> None:
    # A câmera perto da borda do mapa pede um recorte que passa da imagem.
    halves = solid(RED, (10, 10))
    halves.fill(GREEN, (0, 0, 5, 10))

    canvas.draw(canvas.load(halves), (0, 0, 20, 10), src=(-10, 0, 20, 10))

    assert pixel(canvas, 4, 2) == BLUE
    assert pixel(canvas, 12, 2) == GREEN
    assert pixel(canvas, 17, 2) == RED


def test_without_destination_covers_the_whole_window(canvas: Canvas) -> None:
    canvas.draw(canvas.load(solid(RED)))

    assert pixel(canvas, 0, 0) == RED
    assert pixel(canvas, 39, 19) == RED


def test_tint_multiplies_the_image_colors(canvas: Canvas) -> None:
    canvas.draw(canvas.load(solid((200, 100, 0))), (0, 0, 4, 4), tint=(128, 128, 128))

    assert close_to(pixel(canvas, 1, 1), (100, 50, 0))


def test_alpha_mixes_the_image_with_what_is_below(canvas: Canvas) -> None:
    canvas.draw(canvas.load(solid(RED)), (0, 0, 4, 4), alpha=128)

    assert close_to(pixel(canvas, 1, 1), (128, 0, 127))


def test_multiply_darkens_the_screen_like_fog(canvas: Canvas) -> None:
    canvas.clear((200, 200, 200))

    canvas.draw(canvas.load(solid((128, 255, 0))), multiply=True)

    assert close_to(pixel(canvas, 5, 5), (100, 200, 0))


def test_each_draw_keeps_its_own_tint_within_a_frame(canvas: Canvas) -> None:
    image = canvas.load(solid((200, 200, 200)))

    canvas.draw(image, (0, 0, 4, 4), tint=(128, 128, 128))
    canvas.draw(image, (10, 0, 4, 4))

    assert close_to(pixel(canvas, 1, 1), (100, 100, 100))
    assert pixel(canvas, 11, 1) == (200, 200, 200)


def test_update_replaces_the_image_content(canvas: Canvas) -> None:
    image = canvas.load(solid(RED))

    canvas.update(image, solid(GREEN))
    canvas.draw(image, (0, 0, 4, 4))

    assert pixel(canvas, 1, 1) == GREEN
    assert image.size == (4, 4)


def test_text_becomes_an_image_that_wraps_at_the_given_width(canvas: Canvas) -> None:
    font = pygame.font.Font(None, 20)

    line = canvas.text(font, "uma frase bem comprida", RED)
    wrapped = canvas.text(font, "uma frase bem comprida", RED, wrap_width=60)

    assert line.size[0] > 60
    assert wrapped.size[0] <= 60
    assert wrapped.size[1] > line.size[1]


def test_logical_size_is_the_drawing_area_whatever_the_window() -> None:
    canvas = Canvas("Teste", (40, 20), logical_size=(80, 40))
    try:
        assert canvas.size == (80, 40)
        canvas.clear(BLUE)
        canvas.draw(canvas.load(solid(RED)), (40, 0, 40, 40))  # metade direita da área
        assert pixel(canvas, 30, 10) == RED
        assert pixel(canvas, 10, 10) == BLUE
    finally:
        canvas.close()


def test_close_shuts_pygame_down() -> None:
    Canvas("Teste", (40, 20)).close()

    assert not pygame.get_init()


def live_textures() -> int:
    gc.collect()
    return sum(isinstance(item, video.Texture) for item in gc.get_objects())


def test_close_frees_the_images_before_the_window() -> None:
    # Fechar a janela apaga as texturas no SDL, mas o objeto do Python guarda o endereço.
    # Se ele fosse apagado depois, liberaria esse endereço, que pode já ser de outra textura.
    before = live_textures()
    canvas = Canvas("Teste", (40, 20))
    image = canvas.load(solid(RED))
    canvas.replace(image, solid(GREEN))
    assert live_textures() == before + 1

    canvas.close()

    assert live_textures() == before
    del image


def test_update_at_a_point_replaces_only_that_part(canvas: Canvas) -> None:
    image = canvas.load(solid(RED, (8, 4)))

    canvas.update(image, solid(GREEN, (4, 4)), at=(4, 0))
    canvas.draw(image, (0, 0, 8, 4))

    assert pixel(canvas, 1, 1) == RED
    assert pixel(canvas, 6, 1) == GREEN


def test_replace_keeps_the_object_and_takes_any_size(canvas: Canvas) -> None:
    image = canvas.load(solid(RED))

    canvas.replace(image, solid(GREEN, (6, 2)))
    canvas.draw(image, (0, 0, 6, 2))

    assert image.size == (6, 2)
    assert pixel(canvas, 1, 1) == GREEN


def test_angle_turns_clockwise_and_flip_mirrors(canvas: Canvas) -> None:
    halves = solid(RED, (2, 2))
    halves.fill(GREEN, (1, 0, 1, 2))  # metade direita verde
    image = canvas.load(halves)

    canvas.draw(image, (0, 0, 10, 10), angle=90)  # a direita vai para baixo
    canvas.draw(image, (20, 0, 10, 10), flip=True)  # a direita vai para a esquerda

    assert pixel(canvas, 5, 1) == RED
    assert pixel(canvas, 5, 8) == GREEN
    assert pixel(canvas, 21, 5) == GREEN
    assert pixel(canvas, 28, 5) == RED


def test_lines_have_thickness_and_can_close(canvas: Canvas) -> None:
    canvas.lines([(2, 2), (30, 2), (30, 15)], RED, width=3, closed=True)

    assert pixel(canvas, 15, 2) == RED
    assert pixel(canvas, 15, 1) == RED
    assert pixel(canvas, 30, 10) == RED
    assert pixel(canvas, 16, 8) == RED  # a volta, na diagonal
    assert pixel(canvas, 25, 5) == BLUE


def test_fill_rect_can_be_translucent(canvas: Canvas) -> None:
    canvas.fill_rect((0, 0, 4, 4), RED)
    canvas.fill_rect((10, 0, 4, 4), RED, alpha=128)

    assert pixel(canvas, 1, 1) == RED
    assert close_to(pixel(canvas, 11, 1), (128, 0, 127))


def test_smooth_image_blends_its_points_when_stretched(canvas: Canvas) -> None:
    halves = solid(RED, (2, 1))
    halves.set_at((1, 0), GREEN)

    canvas.draw(canvas.load(halves), (0, 0, 40, 20))
    assert pixel(canvas, 20, 10) == GREEN  # sem filtro: blocos

    canvas.draw(canvas.load(halves, smooth=True), (0, 0, 40, 20))
    red, green, _ = pixel(canvas, 20, 10)
    assert 100 < red < 160 and 100 < green < 160  # com filtro: a meio caminho
