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

**Bandos** (`data/encounters/`): aparecem quando o grupo os vê. Ver alguém de um bando
hostil começa a luta, que é um modo desta cena (`CombatMode`, em `combat.py`): o mapa, a
câmera e a névoa continuam os mesmos. Os outros bandos do mapa ficam de fora até serem
atingidos. Na luta não há pausa nem salvamento automático. Vencido, o bando não volta
(flag do `GameState`); o objeto destruído também não. Depois de uma luta, quem ainda
está à vista fica calmo até sair da vista. Na derrota, o jogo volta ao título.

Aberta pelo novo jogo, por um save, com `--map <id>`, ou pelo F5 do editor (`saving`
falso), com o mapa ainda não gravado e o ponto que ele mostrava: aí Esc volta ao editor
e nada é salvo. O grupo são as fichas do `GameState`; sem elas, o do novo jogo
(`GameContext.ensure_party`). Depois da luta, cada ficha guarda o que ficou dela: os
ferimentos, os itens gastos e a arma na mão; e as Pratas furtadas vão para o grupo.
"""

from collections import Counter
from collections.abc import Sequence
from dataclasses import dataclass

import numpy as np

from zehenya.content.loader import combat_book, evolution_book
from zehenya.domain.characters import Character, receive
from zehenya.domain.combat import (
    Battle,
    Fighter,
    Winner,
    fighter_from,
    fighter_from_character,
    sheet_after,
)
from zehenya.domain.combat_rules import flaw_flag
from zehenya.domain.death import Fall
from zehenya.domain.dialogue import Conversation
from zehenya.domain.encounters import EncounterDef, defeated_flag, enlist
from zehenya.domain.evolution import after_scene
from zehenya.domain.exploration import Member, Party
from zehenya.domain.grid import CombatGrid
from zehenya.domain.interaction import Interactions, Npc, Target, gone_flag
from zehenya.domain.maps import MapDef, Place
from zehenya.domain.movement import SQUARE, MovementRules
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
from zehenya.presentation.growth_view import growth_lines
from zehenya.presentation.map_view import MapView
from zehenya.scenes.exploration.combat import CombatMode, center_point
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


@dataclass
class Recruit:
    """Um integrante de bando no mapa: o id na luta, a criatura, onde está e como aparece."""

    id: str
    creature: str
    member: Member
    view: CharacterView


@dataclass
class Band:
    encounter: EncounterDef
    members: list[Recruit]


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
        context.ensure_party()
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
        self._bands: dict[str, Band] = {}
        for encounter in content.encounters.values():
            flag = defeated_flag(game_map.id, encounter.id)
            if encounter.map != game_map.id or flag in context.state.flags:
                continue
            look: Side = "enemy" if encounter.hostile else "neutral"
            recruits = []
            for index, spot in enumerate(encounter.members):
                recruit_id = f"{encounter.id}.{index}"
                portrait = content.creatures[spot.creature].portrait
                member = Member(recruit_id, spot.floor, spot.at)
                recruits.append(
                    Recruit(recruit_id, spot.creature, member, character(portrait, look))
                )
            self._bands[encounter.id] = Band(encounter, recruits)
        self._calm: set[str] = set()
        self.combat: CombatMode | None = None
        # As fichas depois da luta que acabou, até o jogador fechar o resultado.
        self._after: tuple[Character, ...] | None = None
        self._hidden: frozenset[str] = frozenset()
        self._fighters_seen: set[str] = set()
        self._things = Interactions(
            game_map,
            content.props,
            [Npc(i, r.member.place) for i, r in self._residents.items()],
            radius=self._rules.token_radius,
            reach=content.document("rules/interaction")["reach"],
            items=content.items,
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
        members = context.state.party
        self.party = Party(navigator, self._rules, [m.id for m in members], start, places)
        if saved is not None and saved.leader in places:
            self.party.select(saved.leader)
        self._names = {m.id: m.name for m in members}
        self._views = {m.id: character(m.portrait, "ally") for m in members}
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
        self._combat_help = Label(
            theme, context.text("combat.help"), color="parchment_200", wrap_width=HELP_WIDTH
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
        if self.combat is not None:
            if not self._handle_view(action):
                self.combat.handle(action, self.focus)
            return
        if self.talk is not None:
            self._handle_talk(action)
            return
        if self._handle_view(action):
            return
        match action.name:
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
            case "party":
                self._context.scenes.push("party", "sheet")
            case "inventory":
                self._context.scenes.push("party", "backpack")
            case "cancel" if self._saving:
                self._sync()
                self._context.scenes.push("pause")
            case "cancel":
                self._context.scenes.pop()

    def update(self, dt: float) -> None:
        self._message_left = max(0.0, self._message_left - dt)
        self._context.play_seconds += dt
        if self.combat is not None:
            self._update_combat(self.combat, dt)
            return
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
        self._watch_bands()
        if self.combat is None:
            self._autosave(dt)

    def draw(self, canvas: Canvas) -> None:
        canvas.clear(self._background)
        self._view.draw(canvas, self.camera, self.focus, self._tokens())
        help_label = self._help if self.combat is None else self._combat_help
        (floor_w, floor_h), (help_w, help_h) = self._floor_label.size, help_label.size
        width = max(floor_w, help_w) + 2 * PADDING
        height = floor_h + LINE_GAP + help_h + 2 * PADDING
        self._panel.draw(canvas, (MARGIN, MARGIN, width, height))
        self._floor_label.draw(MARGIN + PADDING, MARGIN + PADDING)
        help_label.draw(MARGIN + PADDING, MARGIN + PADDING + floor_h + LINE_GAP)
        if self.combat is not None:
            self.combat.draw(canvas)
            return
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

    def _handle_view(self, action: Action) -> bool:
        """Zoom e andar em foco, iguais fora e dentro da luta. True se era um deles."""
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
            case _:
                return False
        return True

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
        elif used.found:
            self._tell(self._found_text(used.found))
        elif used.text_key is not None:
            self._tell(self._context.text(used.text_key))
        self._apply(used.state)

    def _found_text(self, found: Sequence[str]) -> str:
        """ "Encontrou: Poção de cura, Bomba de fogo." para o baú e o saque."""
        text, items = self._context.text, self._context.content.items
        names = ", ".join(text(items[i].name_key) for i in found)
        return text("exploration.found").format(items=names)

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
        content = self._context.content
        self.talk = Conversation(
            content.dialogues[dialogue], evolution_book(content).goal_book, content.items
        )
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

    def _look(self, places: Sequence[Place] | None = None) -> None:
        """A visão do grupo, somada, entra na memória e na névoa (docs/14 §5).

        `visible` devolve a mesma lista enquanto ninguém muda de célula: aí nada muda.
        Os moradores e os bandos vistos também só se recalculam aí. `places`: onde o
        grupo está, se não for onde os tokens da exploração estão (na luta).
        """
        if places is None:
            places = [m.place for m in self.party.members]
        watchers = [(place, self._vision.sight_range) for place in places]
        seen = self.sight.visible(watchers)
        if seen is self._seen:
            return
        self._seen = seen
        self.explored.mark(seen)
        self._view.set_fog(seen, self.explored.cells)
        radius = self._rules.token_radius
        others = [(i, r.member) for i, r in self._residents.items()]
        others += [(r.id, r.member) for band in self._bands.values() for r in band.members]
        self._visible = {
            other_id
            for other_id, member in others
            if self.sight.sees(watchers, member.place, radius)
        }

    def _tokens(self) -> Sequence[Sequence[Sprite]]:
        count = self._view.floor_count
        if self.combat is not None:
            tokens = self.combat.tokens(count, self.focus, self._fighters_seen)
        else:
            tokens = [[] for _ in range(count)]
        for npc_id in sorted(self._visible & set(self._residents)):
            resident = self._residents[npc_id]
            floor, sprite = resident.view.sprite(resident.member, selected=False)
            tokens[floor].append(sprite)
        if self.combat is not None:
            return tokens
        for band in self._bands.values():
            for recruit in band.members:
                if recruit.id in self._visible:
                    floor, sprite = recruit.view.sprite(recruit.member, selected=False)
                    tokens[floor].append(sprite)
        leader = self.party.leader
        ordered: list[Member] = [*self.party.followers[::-1], leader]  # o líder por cima
        for member in ordered:
            floor, sprite = self._views[member.id].sprite(member, selected=member is leader)
            tokens[floor].append(sprite)
        return tokens

    # Luta.

    def _watch_bands(self) -> None:
        """Ver alguém de um bando hostil começa a luta. Quem está calmo espera sair da vista."""
        seen = {
            band_id
            for band_id, band in self._bands.items()
            if any(r.id in self._visible for r in band.members)
        }
        self._calm &= seen
        if any(m.busy for m in self.party.members):
            return
        for band_id in sorted(seen - self._calm):
            if self._bands[band_id].encounter.hostile:
                self._start_combat(band_id)
                return

    def _start_combat(self, band_id: str) -> None:
        """Cada um se encaixa na grade; o bando visto entra na luta, os outros ficam de fora.
        Antes, o jogo salva sozinho, menos na mortalidade Implacável (docs/06 §15)."""
        context, content = self._context, self._context.content
        self.party.stop()
        self._pending = None
        if self._saving and self.state.mortality != "merciless":
            self._sync()
            if not context.autosave():
                self._tell(context.text("exploration.autosave_failed"))
        grid = CombatGrid.from_map(self._live, content.props, self._grounds)
        book = combat_book(content)
        wanted: list[tuple[Fighter, Place]] = []
        for sheet in self.state.party:
            member = next(m for m in self.party.members if m.id == sheet.id)
            wanted.append((fighter_from_character(sheet, book, (0, 0, 0)), member.place))
        names, views = dict(self._names), dict(self._views)
        recruits = [r for band in self._bands.values() for r in band.members]
        repeated = Counter(r.creature for r in recruits)
        numbers: Counter[str] = Counter()
        for band in self._bands.values():
            for recruit in band.members:
                creature = content.creatures[recruit.creature]
                flaws = creature.boss.flaws if creature.boss else ()
                known = frozenset(
                    f.id for f in flaws if flaw_flag(creature.id, f.id) in self.state.flags
                )
                fighter = fighter_from(creature, recruit.id, (0, 0, 0), known=known)
                fighter.joined, fighter.band = band.encounter.id == band_id, band.encounter.id
                wanted.append((fighter, recruit.member.place))
                views[recruit.id] = recruit.view
                name = context.text(creature.name_key)
                if repeated[recruit.creature] > 1:
                    numbers[recruit.creature] += 1
                    name = f"{name} {numbers[recruit.creature]}"
                names[recruit.id] = name
        rng = context.rng("combat")
        battle = Battle(enlist(grid, wanted), grid, book, rng, mortality=self.state.mortality)
        self.combat = CombatMode(context, battle, rng, self.camera, views, names, self._panel)
        self.combat.animator.say(context.text("combat.log.start"))
        self._update_combat(self.combat, 0.0)  # já no primeiro quadro, quem o grupo vê

    def _update_combat(self, combat: CombatMode, dt: float) -> None:
        combat.update(dt)
        if combat.gone != self._hidden:
            self._hidden = frozenset(combat.gone)
            self._view.set_map(self._without(self._hidden))
        battle = combat.battle
        shown = combat.animator.shown
        places = [
            Place(floor=shown[f.id].floor, at=shown[f.id].at)
            for f in battle.fighters.values()
            if f.side == "party" and f.player and f.standing
        ]
        self._look(places or None)
        watchers = [(place, self._vision.sight_range) for place in places]
        self._fighters_seen = {
            f.id
            for f in battle.fighters.values()
            if f.side == "party"
            or self.sight.sees(
                watchers,
                Place(floor=shown[f.id].floor, at=shown[f.id].at),
                f.side_len * SQUARE / 2,
            )
        }
        floor, at = combat.follow
        if floor != self._leader_floor:
            self._leader_floor = self.focus = floor
            self._show_floor()
        self.camera.look_at(at)
        if battle.winner is not None and self._after is None:
            self._evolve(combat)
        if combat.finished is not None:
            self._end_combat(combat, combat.finished)

    def _evolve(self, combat: CombatMode) -> None:
        """A luta acabou: a ficha guarda o que ficou dela e os Sucessos de Treino, e o
        painel do resultado conta o que cada um ganhou (docs/06 §5)."""
        battle = combat.battle
        book = battle.book
        sheets = [sheet_after(s, battle.fighters[s.id], book) for s in self.state.party]
        content = self._context.content
        party, growth = after_scene(sheets, battle.practices, evolution_book(content))
        self._after = party
        combat.summary = growth_lines(
            growth,
            {member.id: member.name for member in party},
            {aspect_id: a.name_key for aspect_id, a in content.aspects.items()},
            {form_id: f.name_key for form_id, f in content.forms.items()},
            self._context.text,
        )

    def _end_combat(self, combat: CombatMode, winner: Winner) -> None:
        """Vencido, o bando não volta; o objeto destruído também não. Cada um fica onde a
        luta o deixou, e a ficha guarda o que ficou da luta. Quem do grupo chegou a 0 rolou a
        Morte, e a cena `death_roll` resolve o resto: Cicatriz, Luto, Herança e, na derrota,
        o acordar (docs/06 §15). No teste do editor, ninguém morre, e a derrota volta ao
        editor."""
        battle = combat.battle
        self.combat = None
        self._hidden = frozenset()
        after, self._after = self._after, None
        if winner == "foes" and not self._saving:
            self._context.scenes.pop()
            return
        flags = set(self.state.flags)
        for band in self._bands.values():
            for recruit in band.members:
                state = battle.fighters[recruit.id].boss
                if state is not None:
                    flags |= {flaw_flag(recruit.creature, f) for f in state.known}
        for band_id, band in list(self._bands.items()):
            standing = [r for r in band.members if battle.fighters[r.id].standing]
            if not standing:
                flags.add(defeated_flag(self._map_id, band_id))
                del self._bands[band_id]
                continue
            band.members = standing
            for recruit in standing:
                fighter = battle.fighters[recruit.id]
                recruit.member.floor, recruit.member.at = fighter.square[0], center_point(fighter)
        flags |= {gone_flag(self._map_id, piece) for piece in battle.gone}
        leader = self.party.leader.id
        places = {
            f.id: Place(floor=f.square[0], at=center_point(f))
            for f in battle.fighters.values()
            if f.player
        }
        ids = [m.id for m in self.party.members]
        self.party = Party(self.party.navigator, self._rules, ids, places[leader], places)
        self.party.select(leader)
        party = after or tuple(
            sheet_after(s, battle.fighters[s.id], battle.book) for s in self.state.party
        )
        silver = self.state.silver + battle.silver
        loot = battle.loot()
        party = receive(party, loot, self._context.content.items)
        update = {"flags": frozenset(flags), "party": party, "silver": silver}
        self._apply(self.state.model_copy(update=update))
        self._view.set_map(self._live)
        self._seen = []
        self._look()
        self._calm |= {
            band_id
            for band_id, band in self._bands.items()
            if any(r.id in self._visible for r in band.members)
        }
        self._sync()
        falls = [
            Fall(f.id, f.death, f.out_limit or "body", f.blow)
            for f in battle.fighters.values()
            if f.player and f.death is not None
        ]
        if loot:
            self._tell(self._found_text(loot))
        if self._saving and (falls or winner == "foes"):
            self._context.scenes.push("death_roll", falls, winner == "foes", self._map_id)

    def _without(self, props: frozenset[str]) -> MapDef:
        """O mapa vivo sem os objetos que a luta destruiu, para o desenho."""
        floors = tuple(
            floor.model_copy(update={"props": tuple(p for p in floor.props if p.id not in props)})
            for floor in self._live.floors
        )
        return self._live.model_copy(update={"floors": floors})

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
