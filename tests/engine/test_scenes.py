from zehenya.engine.canvas import Canvas
from zehenya.engine.input import Action
from zehenya.engine.scenes import SceneManager


class Probe:
    def __init__(self, name: str, log: list[str]) -> None:
        self.name = name
        self.log = log

    def handle(self, action: Action) -> None:
        self.log.append(f"{self.name} handle {action.name}")

    def update(self, dt: float) -> None:
        self.log.append(f"{self.name} update")

    def draw(self, canvas: Canvas) -> None:
        self.log.append(f"{self.name} draw")


def manager(log: list[str]) -> SceneManager:
    scenes = SceneManager()
    for name in ("game", "menu", "other"):
        scenes.register(name, lambda name=name: Probe(name, log))  # type: ignore[misc]
    return scenes


def test_only_the_top_scene_handles_and_updates_but_all_draw() -> None:
    log: list[str] = []
    scenes = manager(log)
    scenes.push("game")
    scenes.push("menu")

    scenes.handle(Action("confirm"))
    scenes.update(0.016)
    scenes.draw(None)  # type: ignore[arg-type]

    assert log == ["menu handle confirm", "menu update", "game draw", "menu draw"]


def test_pop_returns_to_the_scene_below() -> None:
    log: list[str] = []
    scenes = manager(log)
    scenes.push("game")
    scenes.push("menu")

    scenes.pop()
    scenes.handle(Action("cancel"))

    assert log == ["game handle cancel"]


def test_replace_swaps_the_top_scene() -> None:
    log: list[str] = []
    scenes = manager(log)
    scenes.push("game")
    scenes.push("menu")

    scenes.replace("other")
    scenes.draw(None)  # type: ignore[arg-type]

    assert log == ["game draw", "other draw"]


def test_stops_running_on_quit_or_when_empty() -> None:
    scenes = manager([])
    assert not scenes.running
    scenes.push("game")
    assert scenes.running

    scenes.quit()

    assert not scenes.running


def test_push_and_replace_pass_arguments_to_the_factory() -> None:
    scenes = SceneManager()
    made: list[tuple[object, ...]] = []

    class Probe:
        def __init__(self, *args: object) -> None:
            made.append(args)

        def handle(self, action: object) -> None: ...
        def update(self, dt: float) -> None: ...
        def draw(self, canvas: object) -> None: ...

    scenes.register("probe", Probe)
    scenes.push("probe", "sandbox", 2)
    scenes.replace("probe")

    assert made == [("sandbox", 2), ()]


def test_reset_leaves_only_the_new_scene() -> None:
    log: list[str] = []
    scenes = manager(log)
    scenes.push("game")
    scenes.push("menu")

    scenes.reset("other")
    scenes.draw(None)  # type: ignore[arg-type]

    assert log == ["other draw"]
