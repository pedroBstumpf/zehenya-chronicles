"""Exploração: o mapa local, com o grupo andando (docs/14 §3 e §4).

WASD ou clique movem o líder; os outros seguem. Shift corre. Clicar num token do grupo
o torna líder. A câmera segue o líder, e o andar em foco é o dele; PageUp e PageDown
mostram outro andar sem mover ninguém. Empurrar a borda de uma abertura pergunta se
quer pular. A névoa abre pelo que o grupo inteiro vê e guarda o que já foi visto.

Aberta com `--map <id>`, ou pelo F5 do editor, com o mapa ainda não gravado e o ponto
que ele mostrava. Até a criação de personagem (F2-03), o grupo é o de
`data/config/test_party.json`.
"""

from collections.abc import Sequence

import numpy as np

from zehenya.domain.exploration import Member, Party
from zehenya.domain.maps import MapDef, Place
from zehenya.domain.movement import MovementRules
from zehenya.domain.navigation import Navigator
from zehenya.domain.vision import Explored, Sight, VisionRules
from zehenya.engine.camera import Camera
from zehenya.engine.canvas import Canvas
from zehenya.engine.floors import Sprite
from zehenya.engine.input import Action
from zehenya.presentation.character_view import CharacterView
from zehenya.presentation.context import GameContext
from zehenya.presentation.map_view import MapView
from zehenya.ui.label import Label
from zehenya.ui.panel import Panel

MARGIN = 32
PADDING = 24
LINE_GAP = 8
HELP_WIDTH = 720
PROMPT_WIDTH = 900


class ExplorationScene:
    def __init__(self, context: GameContext, game_map: MapDef, start: Place | None = None) -> None:
        """Começa em `start` ou, sem ele, na primeira entrada do mapa."""
        self._context = context
        content, theme = context.content, context.theme
        self._view = MapView(game_map, content, theme.assets, theme.canvas)
        camera_rules = content.document("rules/camera")
        low, high = camera_rules["zoom_range"]
        self.camera = Camera(theme.canvas.size, game_map.size, zoom_range=(low, high))
        self._zoom_step: float = camera_rules["zoom_step"]
        rules = MovementRules.model_validate(content.document("rules/movement"))
        start = start or next(iter(game_map.entries.values()), Place(floor=0, at=(1, 1)))
        grounds = self._view.grounds()
        navigator = Navigator(game_map, content.props, grounds, rules.token_radius)
        vision = VisionRules.model_validate(content.document("rules/vision"))
        self._sight_range = vision.sight_range
        self.sight = Sight(
            game_map,
            content.props,
            grounds,
            eye_height=vision.eye_height,
            floor_height=rules.floor_height,
        )
        self.explored = Explored(self.sight.shape, len(game_map.floors))
        self._seen: list[np.ndarray] = []
        layout = content.document("ui/exploration")
        members = content.document("config/test_party")["members"]
        self.party = Party(navigator, rules, [m["id"] for m in members], start)
        self._names = {m["id"]: context.text(m["name_key"]) for m in members}
        token = layout["token"]
        colors = {name: theme.color(color) for name, color in token["colors"].items()}
        self._views = {
            m["id"]: CharacterView(
                theme.canvas,
                theme.assets,
                m["portrait"],
                "ally",
                colors,
                diameter=2 * rules.token_radius,
                bob_degrees=token["bob_degrees"],
                bob_meters=token["bob_meters"],
            )
            for m in members
        }
        self.focus = start.floor
        self._leader_floor = start.floor
        self.camera.look_at(self.party.leader.at)
        self._floor_names = [context.text(floor.name_key) for floor in game_map.floors]
        frame = layout["panel"]
        self._panel = Panel(theme.assets.image(frame["image"]), frame["slice"], frame["border"])
        self._floor_label = Label(theme, "", color="gold_300")
        self._help = Label(
            theme, context.text("exploration.help"), color="parchment_200", wrap_width=HELP_WIDTH
        )
        self._prompt = Label(
            theme, context.text("exploration.jump"), color="gold_300", wrap_width=PROMPT_WIDTH
        )
        self._message = Label(theme, "", color="seal_light", wrap_width=PROMPT_WIDTH)
        self._message_seconds: float = layout["message_seconds"]
        self._message_left = 0.0
        # Cobre a cena de baixo: com o foco no alto, o chão encolhido não chega às bordas.
        self._background = theme.color("leather_950")
        self._show_floor()
        self._look()

    def handle(self, action: Action) -> None:
        match action.name:
            case "zoom_in":
                self.camera.zoom_by(self._zoom_step)
            case "zoom_out":
                self.camera.zoom_by(1 / self._zoom_step)
            case "look_up":
                self.focus = min(self.focus + 1, self._view.floor_count - 1)
                self._show_floor()
            case "look_down":
                self.focus = max(self.focus - 1, 0)
                self._show_floor()
            case "confirm" if action.pos is not None:
                self._click(self.camera.to_map(action.pos))
            case "confirm":
                fell = self.party.jump()
                if fell is not None:
                    self._tell_fall(fell.member, fell.floors, fell.threat)
            case "cancel" if self.party.jump_offer is not None:
                self.party.decline()
            case "cancel":
                self._context.scenes.pop()

    def update(self, dt: float) -> None:
        held = self._context.inputs.held
        direction = (
            held("move_right") - held("move_left"),
            held("move_down") - held("move_up"),
        )
        for fell in self.party.update(dt, direction, held("run")):
            if fell.member == self.party.leader.id:
                self._tell_fall(fell.member, fell.floors, fell.threat)
        members = self.party.members
        for member in members:
            self._views[member.id].update(member, dt)
        self._view.update(dt, [m.place for m in members])
        self._look()
        leader = self.party.leader
        if leader.floor != self._leader_floor:
            # O foco acompanha o líder: na escada, muda no meio da passagem.
            self._leader_floor = self.focus = leader.floor
            self._show_floor()
        self.camera.look_at(leader.at)
        self._message_left = max(0.0, self._message_left - dt)

    def draw(self, canvas: Canvas) -> None:
        canvas.clear(self._background)
        self._view.draw(canvas, self.camera, self.focus, self._tokens())
        (floor_w, floor_h), (help_w, help_h) = self._floor_label.size, self._help.size
        width = max(floor_w, help_w) + 2 * PADDING
        height = floor_h + LINE_GAP + help_h + 2 * PADDING
        self._panel.draw(canvas, (MARGIN, MARGIN, width, height))
        self._floor_label.draw(MARGIN + PADDING, MARGIN + PADDING)
        self._help.draw(MARGIN + PADDING, MARGIN + PADDING + floor_h + LINE_GAP)
        notices = [self._prompt] if self.party.jump_offer is not None else []
        if self._message_left > 0:
            notices.append(self._message)
        self._draw_notices(canvas, notices)

    def _click(self, point: tuple[float, float]) -> None:
        """Clique num token do grupo: ele lidera. No chão: o líder vai até lá.

        Numa abertura do andar mostrado, o destino é o chão de baixo (docs/14 §3).
        """
        for member in self.party.members:
            if member.floor == self.focus and self._views[member.id].hit(member, point):
                self.party.select(member.id)
                return
        navigator = self.party.navigator
        goal = Place(floor=self.focus, at=point)
        if not navigator.grounds[self.focus].at(point):
            goal = navigator.landing(self.focus, point)
        if not self.party.go_to(goal):
            self._tell(self._context.text("exploration.no_path"))

    def _look(self) -> None:
        """A visão do grupo, somada, entra na memória e na névoa (docs/14 §5).

        `visible` devolve a mesma lista enquanto ninguém muda de célula: aí nada muda.
        """
        seen = self.sight.visible([(m.place, self._sight_range) for m in self.party.members])
        if seen is self._seen:
            return
        self._seen = seen
        self.explored.mark(seen)
        self._view.set_fog(seen, self.explored.cells)

    def _tokens(self) -> Sequence[Sequence[Sprite]]:
        tokens: list[list[Sprite]] = [[] for _ in range(self._view.floor_count)]
        leader = self.party.leader
        ordered: list[Member] = [*self.party.followers[::-1], leader]  # o líder por cima
        for member in ordered:
            floor, sprite = self._views[member.id].sprite(member, selected=member is leader)
            tokens[floor].append(sprite)
        return tokens

    def _tell_fall(self, member_id: str, floors: int, threat: int) -> None:
        text = self._context.text("exploration.fell")
        self._tell(text.format(name=self._names[member_id], floors=floors, threat=threat))

    def _tell(self, text: str) -> None:
        self._message.set(text)
        self._message_left = self._message_seconds

    def _draw_notices(self, canvas: Canvas, notices: list[Label]) -> None:
        if not notices:
            return
        width = max(label.size[0] for label in notices) + 2 * PADDING
        height = sum(label.size[1] for label in notices) + LINE_GAP * (len(notices) - 1)
        height += 2 * PADDING
        x = (canvas.size[0] - width) / 2
        y = canvas.size[1] - MARGIN - height
        self._panel.draw(canvas, (x, y, width, height))
        top = y + PADDING
        for label in notices:
            label.draw(x + PADDING, top)
            top += label.size[1] + LINE_GAP

    def _show_floor(self) -> None:
        text = self._context.text("exploration.floor").format(
            name=self._floor_names[self.focus],
            number=self.focus + 1,
            count=len(self._floor_names),
        )
        self._floor_label.set(text)
