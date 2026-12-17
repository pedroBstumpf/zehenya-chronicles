"""Câmera: o único lugar que converte entre o mapa, em metros, e a tela, em pixels.

Cada andar tem uma escala (docs/14 §3): o de baixo aparece menor, em torno do centro
da câmera. Quando a câmera anda, ele desliza menos na tela, e isso dá a sensação de
altura (paralaxe). Desenho e clique usam as mesmas funções, por isso nunca discordam.
"""

from zehenya.engine.canvas import Area

# Escala dos assets com zoom normal (docs/14 §1).
PIXELS_PER_METER = 48

Point = tuple[float, float]


class Camera:
    def __init__(
        self,
        screen: tuple[int, int],
        world: tuple[float, float],
        *,
        zoom: float = 1.0,
        zoom_range: tuple[float, float] = (1.0, 1.0),
    ) -> None:
        """`screen`: tamanho da tela lógica, em pixels. `world`: tamanho do mapa, em metros."""
        self._screen = screen
        self._world = world
        self._zoom_range = zoom_range
        self.zoom = min(max(zoom, zoom_range[0]), zoom_range[1])
        self.center: Point = (world[0] / 2, world[1] / 2)

    @property
    def view_size(self) -> Point:
        """Quantos metros cabem na tela, no andar em foco."""
        scale = self.pixels_per_meter()
        return self._screen[0] / scale, self._screen[1] / scale

    def pixels_per_meter(self, floor_scale: float = 1.0) -> float:
        return PIXELS_PER_METER * self.zoom * floor_scale

    def look_at(self, point: Point) -> None:
        self.center = self._clamp(point)

    def move(self, dx: float, dy: float) -> None:
        """Anda `dx`, `dy` metros."""
        self.look_at((self.center[0] + dx, self.center[1] + dy))

    def zoom_by(self, factor: float) -> None:
        low, high = self._zoom_range
        self.zoom = min(max(self.zoom * factor, low), high)
        self.center = self._clamp(self.center)

    def to_screen(self, point: Point, floor_scale: float = 1.0) -> Point:
        scale = self.pixels_per_meter(floor_scale)
        return (
            self._screen[0] / 2 + (point[0] - self.center[0]) * scale,
            self._screen[1] / 2 + (point[1] - self.center[1]) * scale,
        )

    def to_map(self, pos: Point, floor_scale: float = 1.0) -> Point:
        scale = self.pixels_per_meter(floor_scale)
        return (
            self.center[0] + (pos[0] - self._screen[0] / 2) / scale,
            self.center[1] + (pos[1] - self._screen[1] / 2) / scale,
        )

    def rect(self, origin: Point, size: Point, floor_scale: float = 1.0) -> Area:
        """Onde uma área do mapa (canto e tamanho, em metros) aparece na tela."""
        x, y = self.to_screen(origin, floor_scale)
        scale = self.pixels_per_meter(floor_scale)
        return x, y, size[0] * scale, size[1] * scale

    def _clamp(self, point: Point) -> Point:
        """Não deixa a tela mostrar fora do mapa. Mapa menor que a tela: fica no meio."""
        view = self.view_size
        return (
            _clamp_axis(point[0], view[0], self._world[0]),
            _clamp_axis(point[1], view[1], self._world[1]),
        )


def _clamp_axis(value: float, view: float, world: float) -> float:
    if view >= world:
        return world / 2
    return min(max(value, view / 2), world - view / 2)
