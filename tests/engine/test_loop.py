import pygame
import pytest

from zehenya.engine import loop
from zehenya.engine.canvas import Canvas
from zehenya.engine.input import Action, InputMap
from zehenya.engine.scenes import SceneManager


class Recorder:
    def __init__(self, scenes: SceneManager) -> None:
        self.scenes = scenes
        self.actions: list[str] = []
        self.dts: list[float] = []

    def handle(self, action: Action) -> None:
        self.actions.append(action.name)
        if action.name == "cancel":
            self.scenes.quit()

    def update(self, dt: float) -> None:
        self.dts.append(dt)

    def draw(self, canvas: Canvas) -> None:
        pass


@pytest.fixture
def canvas() -> Canvas:
    canvas = Canvas("Teste", (40, 20))
    yield canvas  # type: ignore[misc]
    canvas.close()


def start(canvas: Canvas) -> tuple[SceneManager, Recorder]:
    scenes = SceneManager()
    recorder = Recorder(scenes)
    scenes.register("probe", lambda: recorder)
    scenes.push("probe")
    return scenes, recorder


def press(name: str) -> None:
    pygame.event.post(pygame.event.Event(pygame.KEYDOWN, key=pygame.key.key_code(name)))


def test_keys_reach_the_scene_as_actions_until_it_quits(canvas: Canvas) -> None:
    scenes, recorder = start(canvas)
    press("return")
    press("escape")

    loop.run(canvas, scenes, InputMap({"confirm": ["return"], "cancel": ["escape"]}), (0, 0, 0))

    assert recorder.actions == ["confirm", "cancel"]


def test_closing_the_window_ends_the_loop(canvas: Canvas) -> None:
    scenes, recorder = start(canvas)
    pygame.event.post(pygame.event.Event(pygame.QUIT))

    loop.run(canvas, scenes, InputMap({}), (0, 0, 0))

    assert recorder.dts == []


def test_a_long_freeze_advances_at_most_50_ms(
    canvas: Canvas, monkeypatch: pytest.MonkeyPatch
) -> None:
    scenes, recorder = start(canvas)

    class FrozenClock:
        def tick(self, fps: int) -> int:
            scenes.quit()  # um quadro só
            return 2000  # o jogo travou 2 s

    monkeypatch.setattr(pygame.time, "Clock", FrozenClock)

    loop.run(canvas, scenes, InputMap({}), (0, 0, 0))

    assert recorder.dts == [loop.MAX_DT]


def test_watch_looks_at_the_asset_files_every_half_second(
    canvas: Canvas, monkeypatch: pytest.MonkeyPatch
) -> None:
    scenes, _ = start(canvas)
    frames = iter([300, 300, 300, 300])

    class Clock:
        def tick(self, fps: int) -> int:
            ms = next(frames, None)
            if ms is None:
                scenes.quit()
                return 0
            return ms

    class Watched:
        calls = 0

        def reload_changed(self) -> bool:
            self.calls += 1
            return False

    monkeypatch.setattr(pygame.time, "Clock", Clock)
    monkeypatch.setattr(loop, "MAX_DT", 1.0)
    watched = Watched()

    loop.run(canvas, scenes, InputMap({}), (0, 0, 0), watched)  # type: ignore[arg-type]

    assert watched.calls == 2  # aos 0,6 s e aos 1,2 s
