import pytest

from zehenya.engine.camera import PIXELS_PER_METER, Camera

SCREEN = (1920, 1080)
MAP = (60.0, 40.0)


def camera(zoom: float = 1.0) -> Camera:
    return Camera(SCREEN, MAP, zoom=zoom, zoom_range=(0.7, 1.5))


def test_at_normal_zoom_the_screen_shows_40_by_22_5_meters() -> None:
    cam = camera()

    assert cam.view_size == (40.0, 22.5)
    assert cam.pixels_per_meter() == PIXELS_PER_METER == 48


def test_screen_center_is_the_camera_center() -> None:
    cam = camera()
    cam.look_at((30, 20))

    assert cam.to_screen((30, 20)) == (960, 540)
    assert cam.to_screen((31, 20)) == (1008, 540)


def test_screen_and_map_convert_back_and_forth_on_any_floor_scale() -> None:
    cam = camera(zoom=1.3)
    cam.look_at((25, 18))

    for scale in (0.86, 1.0, 1.07):
        x, y = cam.to_screen((12.5, 7.25), scale)
        assert cam.to_map((x, y), scale) == pytest.approx((12.5, 7.25))


def test_a_smaller_floor_moves_slower_than_the_focus() -> None:
    """Paralaxe: a câmera anda 1 m; o andar de baixo, a 86%, desliza menos na tela."""
    cam = camera()
    cam.look_at((30, 20))
    before = cam.to_screen((10, 10), 0.86)[0], cam.to_screen((10, 10))[0]
    cam.move(1, 0)
    after = cam.to_screen((10, 10), 0.86)[0], cam.to_screen((10, 10))[0]

    assert before[0] - after[0] == pytest.approx(48 * 0.86)
    assert before[1] - after[1] == pytest.approx(48)


def test_camera_stays_inside_the_map() -> None:
    cam = camera()
    cam.look_at((0, 0))
    assert cam.center == (20, 11.25)

    cam.move(1000, 1000)
    assert cam.center == (40, 28.75)


def test_map_smaller_than_the_screen_stays_centered() -> None:
    cam = Camera(SCREEN, (20, 10), zoom_range=(0.7, 1.5))
    cam.look_at((0, 0))

    assert cam.center == (10, 5)


def test_zoom_has_limits_and_keeps_the_camera_inside() -> None:
    cam = camera()
    cam.look_at((60, 40))
    cam.zoom_by(0.1)

    assert cam.zoom == 0.7
    assert cam.center == pytest.approx((60 - 40 / 0.7 / 2, 40 - 22.5 / 0.7 / 2))

    cam.zoom_by(100)
    assert cam.zoom == 1.5


def test_rect_places_a_map_area_on_screen() -> None:
    cam = camera()
    cam.look_at((30, 20))

    assert cam.rect((0, 0), MAP) == pytest.approx((960 - 30 * 48, 540 - 20 * 48, 60 * 48, 40 * 48))
    x, y, w, h = cam.rect((0, 0), MAP, 0.5)
    assert (w, h) == (60 * 24, 40 * 24)
    assert (x + w / 2, y + h / 2) == (960, 540)
