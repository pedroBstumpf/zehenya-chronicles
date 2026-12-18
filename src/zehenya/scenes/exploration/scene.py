"""Exploração: o mapa local, com o grupo andando e usando o que encontra (docs/14 §3 e §4).

WASD ou clique movem o líder; os outros seguem. Shift corre. Clicar num token do grupo
o torna líder. A câmera segue o líder, e o andar em foco é o dele; PageUp e PageDown
mostram outro andar sem mover ninguém. Empurrar a borda de uma abertura pergunta se
quer pular. A névoa abre pelo que o grupo inteiro vê e guarda o que já foi visto.

**Usar**: E usa o que está ao alcance do líder (porta, baú, alavanca, morador), e uma
dica embaixo diz o que vai acontecer. Clicar numa dessas coisas também usa; longe, o
líder vai até lá e usa ao chegar. O estado de portas e objetos é uma flag do
`GameState` (`domain/interaction.py`): abrir uma porta refaz os caminhos e a visão.
Falar com um morador abre a caixa de diálogo; enquanto ela está aberta, o grupo para.
Os moradores ficam parados no ponto de trabalho e só aparecem quando o grupo os vê.

**Saves**: a cena escreve no `GameState` onde o grupo está e a névoa de cada andar
(`_sync`). Esc abre o menu de pausa, por onde se salva e carrega; a cada
`autosave_minutes` (`data/rules/saves.json`) ela salva sozinha, se ninguém estiver no
meio de uma escada, de uma queda ou de uma conversa. Aberta com o lugar do save, o grupo
volta para onde estava.

Aberta pelo novo jogo, por um save, com `--map <id>`, ou pelo F5 do editor (`saving`
falso), com o mapa ainda não gravado e o ponto que ele mostrava: aí Esc volta ao editor
e nada é salvo. Até a criação de personagem (F2-03), o grupo é o de
`data/config/test_party.json`.
"""

from collections.abc import Sequence
from dataclasses import dataclass

import numpy as np

from zehenya.domain.dialogue import Conversation
from zehenya.domain.exploration import Member, Party
from zehenya.domain.interaction import Interactions, Npc, Target
from zehenya.domain.maps import MapDef, Place
from zehenya.domain.movement import MovementRules
from zehenya.domain.navigation import Navigator
from zehenya.domain.npcs import NpcDef, standing_place
from zehenya.domain.state import GameState
from zehenya.domain.vision import Explored, Sight, VisionRules
from zehenya.engine.camera import Camera
from zehenya.engine.canvas import Canvas
from zehenya.engine.floors import Sprite
from zehenya.engine.input import Action
from zehenya.presentation.character_view import CharacterView, Side
from zehenya.presentation.context import GameContext
from zehenya.presentation.map_view import MapView
from zehenya.ui.dialogue_box import DialogueBox
from zehenya.ui.label import Label
from zehenya.ui.menu_list import MenuItem
from zehenya.ui.panel import Panel

MARGIN = 32
PADDING = 24
LINE_GAP = 8
HELP_WIDTH = 720
PROMPT_WIDTH = 900
# A escolha que encerra uma fala sem escolhas disponíveis.
END = "end"


@dataclass
class Resident:
    """Um morador neste mapa: a definição, onde está e como aparece."""

    npc: NpcDef
    member: Member
    view: CharacterView


class ExplorationScene:
    def __init__(
        self,
        context: GameContext,
        game_map: MapDef,
        start: Place | None = None,
        *,
        saving: bool = True,
    ) -> None:
        """Começa em `start`; sem ele, onde o save deixou o grupo neste mapa ou na
        primeira entrada.
        """
        self._context = context
        self._map_id = game_map.id
        self._saving = saving
        content, theme = context.content, context.theme
        camera_rules = content.document("rules/camera")
        low, high = camera_rules["zoom_range"]
        self.camera = Camera(theme.canvas.size, game_map.size, zoom_range=(low, high))
        self._zoom_step: float = camera_rules["zoom_step"]
        self._rules = MovementRules.model_validate(content.document("rules/movement"))
        self._vision = VisionRules.model_validate(content.document("rules/vision"))
        saved = context.state.location
        places: dict[str, Place] = {}
        if start is None and saved is not None and saved.map == game_map.id:
            places = {spot.id: spot.place for spot in saved.members}
            start = places.get(saved.leader)
        start = start or next(iter(game_map.entries.values()), Place(floor=0, at=(1, 1)))
        layout = content.document("ui/exploration")
        token = layout["token"]
        colors = {name: theme.color(color) for name, color in token["colors"].items()}

        def character(portrait: str, side: Side) -> CharacterView:
            return CharacterView(
                theme.canvas,
                theme.assets,
                portrait,
                side,
                colors,
                diameter=2 * self._rules.token_radius,
                bob_degrees=token["bob_degrees"],
                bob_meters=token["bob_meters"],
            )

        self._residents: dict[str, Resident] = {}
        for npc in content.npcs.values():
            place = standing_place(npc, game_map) if npc.home_map == game_map.id else None
            if place is not None:
                member = Member(npc.id, place.floor, place.at)
                self._residents[npc.id] = Resident(npc, member, character(npc.portrait, "neutral"))
        self._things = Interactions(
            game_map,
            content.props,
            [Npc(i, r.member.place) for i, r in self._residents.items()],
            radius=self._rules.token_radius,
            reach=content.document("rules/interaction")["reach"],
        )
        self._live = self._things.live_map(context.state)
        self._view = MapView(self._live, content, theme.assets, theme.canvas)
        self._view.set_used(self._things.used_props(context.state))
        self._grounds = self._view.grounds()
        navigator, self.sight = self._paths(self._live)
        self.explored = Explored.restore(
            self.sight.shape, len(game_map.floors), context.state.explored.get(game_map.id, ())
        )
        self._seen: list[np.ndarray] = []
        self._visible: set[str] = set()
        members = content.document("config/test_party")["members"]
        self.party = Party(navigator, self._rules, [m["id"] for m in members], start, places)
        if saved is not None and saved.leader in places:
            self.party.select(saved.leader)
        self._names = {m["id"]: context.text(m["name_key"]) for m in members}
        self._views = {m["id"]: character(m["portrait"], "ally") for m in members}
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
        self._hint = Label(theme, "", color="gold_300", wrap_width=PROMPT_WIDTH)
        self._message = Label(theme, "", color="seal_light", wrap_width=PROMPT_WIDTH)
        self._message_seconds: float = layout["message_seconds"]
        self._message_left = 0.0
        self._pending: Target | None = None
        self.talk: Conversation | None = None
        self._speaker: Resident | None = None
        box = layout["dialogue"]
        width, height = theme.canvas.size
        area = (
            (width - box["width"]) / 2,
            height - MARGIN - box["height"],
            box["width"],
            box["height"],
        )
        self._dialogue = DialogueBox(
            theme, self._panel, area, portrait=box["portrait"], line_height=box["line_height"]
        )
        # Cobre a cena de baixo: com o foco no alto, o chão encolhido não chega às bordas.
        self._background = theme.color("leather_950")
        self._autosave_seconds = 60 * content.document("rules/saves")["autosave_minutes"]
        self._autosave_left = self._autosave_seconds
        self._show_floor()
        self._look()
        self._sync()

    @property
    def state(self) -> GameState:
        return self._context.state

    def handle(self, action: Action) -> None:
        if self.talk is not None:
            self._handle_talk(action)
            return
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
            case "confirm" if self.party.jump_offer is not None:
                fell = self.party.jump()
                if fell is not None:
                    self._tell_fall(fell.member, fell.floors, fell.threat)
            case "confirm":
                target = self._things.nearest(self.party.leader.place, self.state)
                if target is not None:
                    self._use(target)
            case "cancel" if self.party.jump_offer is not None:
                self.party.decline()
            case "cancel" if self._saving:
                self._sync()
                self._context.scenes.push("pause")
            case "cancel":
                self._context.scenes.pop()

    def update(self, dt: float) -> None:
        self._message_left = max(0.0, self._message_left - dt)
        self._context.play_seconds += dt
        if self.talk is not None:
            return  # a conversa para o grupo (e, na F3-01, o relógio)
        held = self._context.inputs.held
        direction = (
            held("move_right") - held("move_left"),
            held("move_down") - held("move_up"),
        )
        if direction != (0, 0):
            self._pending = None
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
        self._arrive()
        self._show_hint()
        self._autosave(dt)

    def draw(self, canvas: Canvas) -> None:
        canvas.clear(self._background)
        self._view.draw(canvas, self.camera, self.focus, self._tokens())
        (floor_w, floor_h), (help_w, help_h) = self._floor_label.size, self._help.size
        width = max(floor_w, help_w) + 2 * PADDING
        height = floor_h + LINE_GAP + help_h + 2 * PADDING
        self._panel.draw(canvas, (MARGIN, MARGIN, width, height))
        self._floor_label.draw(MARGIN + PADDING, MARGIN + PADDING)
        self._help.draw(MARGIN + PADDING, MARGIN + PADDING + floor_h + LINE_GAP)
        if self.talk is not None:
            self._dialogue.draw()
            return
        if self.party.jump_offer is not None:
            notices = [self._prompt]
        else:
            notices = [self._hint] if self._hint.size[0] else []
        if self._message_left > 0:
            notices.append(self._message)
        self._draw_notices(canvas, notices)

    # Andar e clicar.

    def _click(self, point: tuple[float, float]) -> None:
        """Clique num token do grupo: ele lidera. Numa coisa que se usa: usa, ou vai até
        ela. No chão: o líder vai até lá.

        Numa abertura do andar mostrado, o destino é o chão de baixo (docs/14 §3).
        """
        for member in self.party.members:
            if member.floor == self.focus and self._views[member.id].hit(member, point):
                self.party.select(member.id)
                return
        self._pending = None
        target = self._things.at_point(self.focus, point, self.state)
        if target is not None and (target.kind != "npc" or target.id in self._visible):
            leader = self.party.leader
            if self._things.in_reach(target, leader.place):
                self._use(target)
                return
            goal = Place(floor=target.floor, at=self._things.approach(target, leader.at))
            if self.party.go_to(goal):
                self._pending = target
            else:
                self._tell(self._context.text("exploration.no_path"))
            return
        navigator = self.party.navigator
        goal = Place(floor=self.focus, at=point)
        if not navigator.grounds[self.focus].at(point):
            goal = navigator.landing(self.focus, point)
        if not self.party.go_to(goal):
            self._tell(self._context.text("exploration.no_path"))

    def _arrive(self) -> None:
        """Quem ia usar algo para ao chegar ao alcance e usa. Se parou antes, desiste."""
        target, leader = self._pending, self.party.leader
        if target is None or leader.busy:
            return
        if self._things.in_reach(target, leader.place):
            self.party.stop()
            self._pending = None
            self._use(target)
        elif not self.party.walking:
            self._pending = None

    # Salvar.

    def _sync(self) -> None:
        """Escreve no `GameState` onde o grupo está e o que ele já viu neste mapa."""
        state = self._context.state
        explored = {**state.explored, self._map_id: self.explored.dump()}
        self._context.state = state.model_copy(
            update={"location": self.party.location(self._map_id), "explored": explored}
        )

    def _autosave(self, dt: float) -> None:
        if not self._saving:
            return
        self._autosave_left -= dt
        if self._autosave_left > 0 or any(m.busy for m in self.party.members):
            return
        self._autosave_left = self._autosave_seconds
        self._sync()
        if not self._context.autosave():
            self._tell(self._context.text("exploration.autosave_failed"))

    # Usar e conversar.

    def _use(self, target: Target) -> None:
        if target.kind == "npc":
            self._start_talk(self._residents[target.id])
            return
        used = self._things.use(target, self.state, [m.place for m in self.party.members])
        if used.notice is not None:
            self._tell(self._context.text(f"exploration.{used.notice}"))
        elif used.text_key is not None:
            self._tell(self._context.text(used.text_key))
        self._apply(used.state)

    def _apply(self, state: GameState) -> None:
        """Guarda o estado novo. Se uma porta mudou, refaz os caminhos e a visão."""
        self._context.state = state
        live = self._things.live_map(state)
        if live != self._live:
            self._live = live
            self._view.set_map(live)
            self.party.navigator, self.sight = self._paths(live)
            self._seen = []
            self._look()
        self._view.set_used(self._things.used_props(state))

    def _start_talk(self, resident: Resident) -> None:
        dialogue = resident.npc.dialogue
        if dialogue is None:
            return
        self.party.stop()
        self.talk = Conversation(self._context.content.dialogues[dialogue])
        self._speaker = resident
        self._show_line()

    def _handle_talk(self, action: Action) -> None:
        talk = self.talk
        if talk is None:
            return
        if action.name == "cancel":
            talk.end()
        else:
            key = self._dialogue.handle(action)
            if key is None:
                return
            if key == END:
                talk.end()
            else:
                self._apply(talk.choose(int(key), self.state))
        if talk.over:
            self.talk = self._speaker = None
        else:
            self._show_line()

    def _show_line(self) -> None:
        talk, speaker, text = self.talk, self._speaker, self._context.text
        if talk is None or speaker is None:
            return
        choices = [
            MenuItem(
                str(shown.index),
                text(shown.text_key),
                None if shown.unavailable_key is None else text(shown.unavailable_key),
            )
            for shown in talk.choices(self.state)
        ]
        if all(choice.unavailable is not None for choice in choices):
            choices.append(MenuItem(END, text("exploration.dialogue_end")))
        self._dialogue.show(
            speaker.view.portrait, text(speaker.npc.name_key), text(talk.line(self.state)), choices
        )

    def _show_hint(self) -> None:
        """A dica de E: o que usar faz agora, com o que estiver ao alcance do líder."""
        leader = self.party.leader
        target = None if leader.busy else self._things.nearest(leader.place, self.state)
        if target is None:
            self._hint.set("")
            return
        verb = self._things.verb(target, self.state)
        text = self._context.text(f"exploration.use.{verb}")
        if target.kind == "npc":
            text = text.format(name=self._context.text(self._residents[target.id].npc.name_key))
        self._hint.set(text)

    # Visão e desenho.

    def _paths(self, live: MapDef) -> tuple[Navigator, Sight]:
        """Caminhos e visão do mapa com as portas como estão agora."""
        props = self._context.content.props
        navigator = Navigator(live, props, self._grounds, self._rules.token_radius)
        sight = Sight(
            live,
            props,
            self._grounds,
            eye_height=self._vision.eye_height,
            floor_height=self._rules.floor_height,
        )
        return navigator, sight

    def _look(self) -> None:
        """A visão do grupo, somada, entra na memória e na névoa (docs/14 §5).

        `visible` devolve a mesma lista enquanto ninguém muda de célula: aí nada muda.
        Os moradores vistos também só se recalculam aí.
        """
        watchers = [(m.place, self._vision.sight_range) for m in self.party.members]
        seen = self.sight.visible(watchers)
        if seen is self._seen:
            return
        self._seen = seen
        self.explored.mark(seen)
        self._view.set_fog(seen, self.explored.cells)
        radius = self._rules.token_radius
        self._visible = {
            npc_id
            for npc_id, resident in self._residents.items()
            if self.sight.sees(watchers, resident.member.place, radius)
        }

    def _tokens(self) -> Sequence[Sequence[Sprite]]:
        tokens: list[list[Sprite]] = [[] for _ in range(self._view.floor_count)]
        for npc_id in sorted(self._visible):
            resident = self._residents[npc_id]
            floor, sprite = resident.view.sprite(resident.member, selected=False)
            tokens[floor].append(sprite)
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
