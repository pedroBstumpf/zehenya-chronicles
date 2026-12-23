"""CombatMode: a luta como um modo da exploração (docs/02, "Combate dentro da exploração";
docs/04, "Tela de combate"; docs/09).

O mapa, a câmera e a névoa continuam os da exploração. Aqui ficam a luta (`Battle`), quem
anima os eventos dela (`EventAnimator`) e a interface: as mãos e a barra rápida
(`QuickBar`), as abas de Magia, Movimento, Interação e Estória, a prévia, o teste de
tempo, os dados e as barras de Limite.

**Vez do grupo**: clicar num aliado que ainda não agiu o escolhe (vez livre), até o
turno dele começar. Z e X abrem as ações da mão esquerda e da direita: os golpes do que
ela segura, Preparar defesa, Mirar, Empurrar, Furtar e a Magia. 1 a 6 usam o item do
espaço da barra; a arma ou o escudo da barra vai para a mão (Trocar a arma). F1 a F4
abrem Magia, Movimento, Interação e Estória. W e S, ou o mouse, trocam a ação. O cursor no mapa
mira, e a prévia mostra chance, Poder, as tags que reagem, distância, cobertura e andar,
sempre antes do clique. Clique, ou Enter, confirma. Backspace desfaz o andar; R fecha o
turno, que também fecha sozinho quando as ações acabam.

**O par de Aspectos** (`▾`): o que mais soma já vem escolhido; Q, ou clique na linha do
par na prévia, passa para o próximo par que cabe. Se um Aspecto do par aplica Condição,
F troca a divisão do Poder: metade e metade, toda na ação ou toda nos Aspectos.

**Itens**: só o que está nas mãos e na barra serve na luta. A armadilha do grupo aparece
no chão; a do outro lado, não.

**Reação**, sem painel: cada mão diz, em cima dela, o que se recebe bloqueando ou
aparando, e uma linha curta mostra Esquivar, Resistir e a Magia. Z ou X bloqueia com a
mão, Shift esquiva, R resiste (só com armadura); Espaço para o marcador do teste de
tempo. F8 troca o modo do teste: normal, calmo, desligado. Com a Salvaguarda de um aliado
perto, G passa a Reação para ele, que recebe o que sobra.

**Habilidades de gatilho** (docs/06 §4): a Segunda Chance pergunta depois de uma Falha
(Enter rola de novo o menor dado, Esc fica); V pede a Ação Surpresa, que entra na próxima
brecha entre turnos; G liga o Engrandecer na magia com área.

**Pontos de Estória** (docs/06 §5), 1 vez por Cena cada: depois de uma Falha, P gasta 1 PE
e rola tudo de novo, com +5 no Poder final se der certo; a aba Estória (F4) lista os
Rótulos que mudam o mundo, e os que esperam um sistema aparecem apagados, com o motivo.

**Vez dos outros**: a IA dá um passo por vez (`combat_ai.step`), e cada passo espera a
animação do anterior. Ninguém pressiona a escolha do jogador: só o marcador corre.
"""

from collections.abc import Mapping, Sequence
from dataclasses import dataclass, replace
from itertools import combinations
from typing import Literal

from zehenya.domain import combat_ai
from zehenya.domain.combat import (
    LIMITS,
    Battle,
    CombatError,
    Fighter,
    Order,
    Pending,
    ReactionRow,
    Reply,
    ReplyKind,
    Side,
    Winner,
)
from zehenya.domain.combat_rules import ActionKind, Split, Timing
from zehenya.domain.conditions import limit_bar
from zehenya.domain.encounters import corner_at
from zehenya.domain.grid import Square, footprint
from zehenya.domain.hands import BAR_SLOTS, HANDS, Hand
from zehenya.domain.magic import Reach
from zehenya.domain.maps import Point
from zehenya.domain.movement import SQUARE
from zehenya.domain.rng import Rng
from zehenya.domain.rolls import outcome_of
from zehenya.domain.story import StoryEffect
from zehenya.engine.camera import Camera
from zehenya.engine.canvas import Area, Canvas
from zehenya.engine.effects import EffectPlayer
from zehenya.engine.floors import Sprite
from zehenya.engine.grid_overlay import GridOverlay
from zehenya.engine.input import POINT, Action
from zehenya.engine.token import TokenMarks
from zehenya.presentation.action_preview import SHOWN, ActionPreview, PreviewLine
from zehenya.presentation.character_view import CharacterView
from zehenya.presentation.context import GameContext
from zehenya.presentation.event_animator import EventAnimator, center_of
from zehenya.ui.dice_tray import DiceTray
from zehenya.ui.label import Label
from zehenya.ui.limit_bar import BarValue, LimitBar
from zehenya.ui.menu_list import MenuItem, MenuList
from zehenya.ui.panel import Panel
from zehenya.ui.power_slider import PowerSlider
from zehenya.ui.quick_bar import QuickBar, Slot
from zehenya.ui.tab_bar import TabBar
from zehenya.ui.timing_bar import TimingBar
from zehenya.ui.tooltip import Tooltip

# As abas; Itens e Combate ficaram nas mãos e na barra (F2-03c). Estória não é ação: são
# os Rótulos do PE.
GROUPS = ("magic", "movement", "interaction", "story")
STORY = "story."
TAB_KEYS = tuple(f"group_{n}" for n in range(1, len(GROUPS) + 1))
HAND_KEYS: dict[str, Hand] = {"hand_left": "left", "hand_right": "right"}
QUICK_KEYS = tuple(f"quick_{n}" for n in range(1, BAR_SLOTS + 1))
# O que a mão faz, além da Magia: os golpes do que ela segura e as ações sem item.
HAND_KINDS: tuple[ActionKind, ...] = ("attack", "defend", "aim", "push", "steal")
# O que o item da barra faz, nesta ordem; arma e escudo vão para a mão.
BAR_KINDS: tuple[ActionKind, ...] = ("use_item", "throw", "trap")
# Espaço para as legendas em cima da barra.
CAPTION = 48
TIMING_MODES = ("normal", "calm", "off")
MARGIN = 32
PADDING = 24
LINE_GAP = 8
# O que o grau do tempo diz na tela, em ordem: do melhor ao pior.
GRADES: tuple[Timing, ...] = ("center", "band", "miss")
# `open`: não age, abre os Métodos de uma Forma; `tab`: abre a aba da Magia.
Aim = Literal["none", "square", "area", "fighter", "open", "tab"]
# Como mirar a magia, pelo alcance do Método: En em si, In num lutador, Po numa área.
CAST_AIMS: dict[Reach, Aim] = {"self": "none", "touch": "fighter", "ranged": "area"}
# Como mirar o Rótulo do PE, pelo efeito dele.
STORY_AIMS: dict[StoryEffect, Aim] = {
    "condition": "fighter",
    "everyone": "none",
    "zone": "area",
    "trap": "area",
    "exit": "none",
}
# A primeira é a de partida (docs/06 §3, "Dividir o Poder").
SPLITS: tuple[Split, ...] = ("half", "first", "second")
# Onde as Condições dos Aspectos entram na divisão do Poder.
SPLIT_KINDS: tuple[ActionKind, ...] = ("attack", "throw", "talk", "trap")
# As ordens com prévia de rolagem; a que não vale diz por quê antes do clique.
PREVIEWED: tuple[ActionKind, ...] = (
    "attack",
    "talk",
    "cast",
    "push",
    "throw",
    "steal",
    "use_item",
    "trap",
    "defend",
    "aim",
)


@dataclass(frozen=True)
class Choice:
    """Uma ação no menu: a ordem sem o alvo, e como mirar. `area`: o lado da área."""

    key: str
    text: str
    order: Order
    aim: Aim
    area: int = 1


class CombatMode:
    def __init__(
        self,
        context: GameContext,
        battle: Battle,
        rng: Rng,
        camera: Camera,
        views: Mapping[str, CharacterView],
        names: Mapping[str, str],
        panel: Panel,
    ) -> None:
        """`views` e `names`: de cada lutador, pelo id. `camera`: a da exploração."""
        self.battle = battle
        self._context = context
        self._rng = rng
        self._camera = camera
        self._views = views
        self._names = names
        self._panel = panel
        theme, content = context.theme, context.content
        layout = content.document("ui/combat")
        self._overlay_colors = layout["overlay"]
        self._token_layout = layout["token"]
        self._timing_modes = layout["timing"]
        sizes = layout["layout"]
        animation = layout["animation"]
        width, height = theme.canvas.size
        self._size = (width, height)
        self._grid = GridOverlay(theme.canvas, SQUARE)
        self._marks = TokenMarks(theme.canvas)
        self._effects = EffectPlayer(theme.assets)
        # À esquerda, no meio da altura: em cima ficam a ajuda e o registro; embaixo, o menu.
        dice_area = (
            MARGIN,
            (height - sizes["dice_height"]) / 2,
            sizes["dice_width"],
            sizes["dice_height"],
        )
        self._tray = DiceTray(
            theme,
            panel,
            dice_area,
            rolling=animation["dice_rolling"],
            shown=animation["dice_shown"],
        )
        self.animator = EventAnimator(
            battle,
            content.texts,
            content.combinations,
            names,
            self._effects,
            layout["effects"],
            animation,
            self._show_dice,
        )
        self._preview = ActionPreview(content.texts, content.combinations, names)
        self._sizes = sizes
        self._bar = QuickBar(
            theme,
            panel,
            bottom=height - MARGIN,
            hand=sizes["hand_size"],
            cell=sizes["cell_size"],
        )
        bar_x, bar_y, _, bar_height = self._bar.area
        # As abas à esquerda da barra; o menu e a prévia em cima das legendas dela.
        self._tabs_area: Area = (
            MARGIN,
            bar_y + (bar_height - sizes["tabs_height"]) / 2,
            bar_x - MARGIN - PADDING,
            sizes["tabs_height"],
        )
        groups = [self._text(f"combat.group.{g}") for g in GROUPS]
        self._tabs = TabBar(theme, groups, self._tabs_area, role="reading")
        self._menu_bottom = bar_y - CAPTION
        # A linha da Reação: quem reage, Esquivar, Resistir e a Magia, em cima da barra.
        self._strip_title = Label(theme, "", role="reading", color="parchment_50")
        self._strip_options = [Label(theme, "", role="reading") for _ in range(3)]
        self._strip_magic = Label(theme, "", role="reading", color="parchment_400")
        self._strip_footer = Label(theme, "", role="measure", color="parchment_400")
        self._strip_guard = Label(theme, "", role="reading", color="parchment_400")
        self._strip_rects: list[tuple[Area, ReplyKind | None]] = []
        self._strip_kinds: list[ReplyKind | None] = []
        # A Ação Surpresa à direita da barra, no espaço que sobra até a margem.
        right = bar_x + self._bar.area[2] + PADDING
        self._surprise_area: Area = (right, bar_y, width - MARGIN - right, bar_height)
        self._surprise_label = Label(
            theme, "", role="reading", wrap_width=int(self._surprise_area[2] - PADDING)
        )
        self._timing_bar = TimingBar(
            theme,
            (
                (width - sizes["timing_width"]) / 2,
                self._menu_bottom - 6 * sizes["timing_height"],
                sizes["timing_width"],
                sizes["timing_height"],
            ),
        )
        self._slider_height = sizes["timing_height"] / 2
        self._slider = PowerSlider(theme, (0, 0, sizes["slider_width"], self._slider_height))
        self._tooltip = Tooltip(theme, panel)
        self._round = Label(theme, "", color="gold_300")
        self._log_labels = [
            Label(theme, "", role="reading", color="parchment_200")
            for _ in range(animation["log_lines"])
        ]
        self._preview_labels: list[Label] = []
        self._result = Label(theme, "", color="gold_300")
        self._hint = Label(theme, self._text("combat.result.continue"), role="reading")
        # O que cada um ganhou com a luta: a exploração preenche quando ela acaba (F2-04).
        self.summary: list[str] = []
        self._summary_labels: list[Label] = []
        self._popup_labels: dict[tuple[str, str], Label] = {}
        self._bars = {
            f.id: LimitBar(theme, sizes["party_width"] - 2 * PADDING) for f in self._party
        }
        self.chosen: str | None = None
        # O que o menu mostra: uma mão, uma aba (`GROUPS`) ou um espaço da barra (`bar.N`).
        self._source = "movement"
        self._last: Side | None = None
        self._menu: MenuList | None = None
        self._choices: list[Choice] = []
        self._menu_key: tuple[object, ...] = ()
        self._form: str | None = None
        self._hover: Point | None = None
        self._focus = 0
        self._ui: list[Area] = []
        self._reach_cache: tuple[tuple[object, ...], dict[Square, int]] = ((), {})
        self._reach_two_cache: tuple[tuple[object, ...], set[Square]] = ((), set())
        self._preview_key: tuple[object, ...] = ()
        self._cached_preview: list[PreviewLine] = []
        self._timing_mode = 0
        self._last_reaction: Reply | None = None
        self._reacting: Reply | None = None
        self._panel_shown = False
        # Salvaguarda: o aliado que reage no lugar. Ação Surpresa: quem espera a brecha.
        self._guard: str | None = None
        self._surprise_wanted: str | None = None
        # A troca do par e a divisão valem para a ação em foco; outra ação, de novo.
        self._tuned_for: str | None = None
        self._pair_index = 0
        self._split = 0
        self._aim = 0
        self._enlarge = False
        self._tune_lines: dict[int, str] = {}
        self._tune_rects: list[tuple[Area, str]] = []
        self.finished: Winner | None = None
        self._pick_chosen()

    # --- O que a exploração lê ------------------------------------------------------

    @property
    def follow(self) -> tuple[int, Point]:
        """O andar e o ponto que a câmera segue: quem age, ou quem o jogador escolheu."""
        fighter_id = self.battle.active or self.chosen or self._party[0].id
        if self.battle.pending is not None:
            fighter_id = self.battle.pending.target
        shown = self.animator.shown[fighter_id]
        return shown.floor, shown.at

    @property
    def gone(self) -> set[str]:
        """Os objetos que saíram do mapa, como o barril que explodiu."""
        return self.animator.gone

    # --- Entrada --------------------------------------------------------------------

    def handle(self, action: Action, focus: int) -> None:
        self._focus = focus
        battle = self.battle
        if action.name == POINT and action.pos is not None:
            self._point(action.pos)
        if self.finished is not None:
            return
        if battle.winner is not None:
            if not self.animator.busy and action.name == "confirm":
                self.finished = battle.winner
            return
        if action.name == "timing_mode":
            self._timing_mode = (self._timing_mode + 1) % len(TIMING_MODES)
            if self._panel_shown:
                self._show_reaction()
            return
        if action.name == "surprise":
            self._want_surprise()
            return
        if battle.pending is not None:
            self._handle_reaction(action)
        elif self._players_turn():
            self._handle_turn(action)

    def update(self, dt: float) -> None:
        battle = self.battle
        self.animator.update(dt)
        self._tray.update(dt)
        self._timing_bar.update(dt)
        if self.animator.busy:
            return
        if battle.pending is not None:
            result = self._timing_bar.result
            if self._reacting is not None and result is not None:
                self._respond(self._reacting, next(g for g in GRADES if g == result))
            elif not self._panel_shown:
                self._show_reaction()
            return
        if battle.winner is not None:
            return
        if self._surprise_wanted is not None and battle.active is None:
            self._surprise()
            return
        if self._ai_moment():
            self._last = combat_ai.step(battle, self._rng, self._last)
            self.animator.sync()
            return
        self._pick_chosen()

    # --- Desenho --------------------------------------------------------------------

    def tokens(self, floor_count: int, focus: int, visible: set[str]) -> list[list[Sprite]]:
        """O que vai sobre cada andar: a grade e as áreas, os tokens e os efeitos."""
        layers: list[list[Sprite]] = [[] for _ in range(floor_count)]
        for floor, sprites in self._overlays():
            if floor < floor_count:
                layers[floor] += sprites
        fighters = sorted(
            (f for f in self.battle.fighters.values() if f.id in visible or f.side == "party"),
            key=lambda f: (f.standing, f.id == self.chosen),
        )
        for fighter in fighters:
            shown = self.animator.shown[fighter.id]
            if shown.alpha == 0 or shown.floor >= floor_count:
                continue
            at = (shown.at[0] + shown.offset[0], shown.at[1] + shown.offset[1])
            diameter = fighter.side_len * SQUARE
            selected = fighter.id in (self.chosen, self.battle.active) and fighter.standing
            floor, sprite = self._views[fighter.id].token(
                shown.floor,
                at,
                diameter=diameter,
                selected=selected,
                down=shown.down,
                alpha=shown.alpha,
            )
            layers[floor].append(sprite)
            if fighter.standing:
                layers[floor] += self._marks_of(fighter, at, diameter, focus)
        for floor in range(floor_count):
            layers[floor] += self._effects.sprites(floor)
        return layers

    def draw(self, canvas: Canvas) -> None:
        self._ui = []
        self._draw_top()
        self._draw_party(canvas)
        self._draw_surprise(canvas)
        self._draw_popups()
        battle = self.battle
        if battle.winner is not None and not self.animator.busy:
            self._draw_result(canvas)
        elif battle.pending is not None and self._panel_shown and not self.animator.busy:
            self._draw_reaction(canvas)
        elif self._players_turn() and self.chosen is not None:
            self._draw_actions(canvas)
            self._draw_preview(canvas)
        self._tray.draw()
        self._tooltip.draw()

    # --- Vez do grupo ---------------------------------------------------------------

    @property
    def _party(self) -> list[Fighter]:
        return [f for f in self.battle.fighters.values() if f.player]

    def _players_turn(self) -> bool:
        battle = self.battle
        if battle.winner or battle.pending or self.animator.busy:
            return False
        if battle.active is not None:
            return battle.fighters[battle.active].player
        return any(battle.fighters[i].player for i in battle.choosable())

    def _ai_moment(self) -> bool:
        """A vez é da IA: um inimigo, ou um aliado que não é do jogador, ou a Lendária."""
        battle = self.battle
        if battle.active is not None:
            return not battle.fighters[battle.active].player
        if self._last == "party" and combat_ai.legendary_ready(battle) is not None:
            return True
        ids = battle.choosable()
        return bool(ids) and not any(battle.fighters[i].player for i in ids)

    def _pick_chosen(self) -> None:
        """Quem o jogador comanda: o ativo, ou o escolhido se ainda pode, ou o primeiro."""
        battle = self.battle
        if battle.active is not None:
            if battle.fighters[battle.active].player:
                self.chosen = battle.active
            return
        ids = [i for i in battle.choosable() if battle.fighters[i].player]
        if self.chosen not in ids:
            self.chosen = ids[0] if ids else None
            self._open("movement")

    def _open(self, source: str) -> None:
        """Abre no menu uma mão, uma aba ou um espaço da barra."""
        self._source = source
        self._form = None
        self._tabs.active = GROUPS.index(source) if source in GROUPS else -1

    def _quick(self, slot: int) -> None:
        """1 a 6: o item do espaço. Trocar a arma age na hora; o resto mira, e a mesma
        tecla de novo usa no alvo sob o cursor (a poção, em si)."""
        fighter = self.battle.fighters[self.chosen or ""]
        choices = self._bar_choices(fighter, slot)
        if not choices:
            self._say(self._text("combat.bar.empty"))
            return
        source = f"bar.{slot}"
        again = self._source == source
        self._open(source)
        self._sync_menu()
        if choices[0].aim == "none" or again:
            self._use(choices[0].key)

    def _surpriser(self) -> str | None:
        """Quem faz a Ação Surpresa: o escolhido, se pode, ou o primeiro do grupo que pode."""
        battle = self.battle
        ids = [
            f.id
            for f in self._party
            if f.standing and f.joined and battle.uses_left(f.id, "out_of_turn")
        ]
        if self.chosen in ids:
            return self.chosen
        return ids[0] if ids else None

    def _want_surprise(self) -> None:
        """V pede a Ação Surpresa, que entra na próxima brecha entre turnos; V de novo
        desiste."""
        if self._surprise_wanted is not None:
            self._surprise_wanted = None
            return
        who = self._surpriser()
        if who is None:
            self._say(self._text("combat.surprise.none"))
            return
        self._surprise_wanted = who

    def _surprise(self) -> None:
        who, self._surprise_wanted = self._surprise_wanted, None
        if who is None:
            return
        try:
            self.battle.surprise(who)
        except CombatError:
            self._say(self._text("combat.surprise.none"))
            return
        self.chosen = who
        self._open("right")
        self.animator.sync()

    def _handle_turn(self, action: Action) -> None:
        battle = self.battle
        if action.name in TAB_KEYS:
            self._open(GROUPS[TAB_KEYS.index(action.name)])
            return
        if action.name in HAND_KEYS:
            self._open(HAND_KEYS[action.name])
            return
        if action.name in QUICK_KEYS:
            self._quick(QUICK_KEYS.index(action.name))
            return
        if action.name == "confirm" and action.pos is not None:
            slot = self._bar.hit(action.pos)
            if slot in HANDS:
                self._open(slot)
                return
            if slot is not None:
                self._quick(int(slot))
                return
        if action.name == "cancel" and self._form is not None:
            self._form = None
            return
        if action.name == "end_turn" and battle.active is not None:
            battle.end_turn()
            self._pick_chosen()
            return
        if action.name == "undo_move" and battle.active is not None:
            try:
                battle.undo_move()
            except CombatError:
                self._say(self._text("combat.no_undo"))
            return
        menu = self._menu
        choice = self._focused()
        if action.name in ("swap_aspects", "split", "aim_trait"):
            self._tune(action.name)
            return
        if action.name == "ability" and choice is not None:
            self._toggle_enlarge(choice)
            return
        if action.name == "confirm" and action.pos is not None:
            for (x, y, w, h), what in self._tune_rects:
                if x <= action.pos[0] < x + w and y <= action.pos[1] < y + h:
                    self._tune(what)
                    return
        if choice is not None and choice.order.method and self._slider.handle(action):
            return
        tab = self._tabs.handle(action)
        if tab is not None:
            self._open(GROUPS[tab])
            return
        if menu is not None:
            key = menu.handle(action)
            if key is not None:
                self._use(key)
                return
            if action.pos is not None and self._over_ui(action.pos):
                return
        if action.name == "confirm" and action.pos is not None:
            self._click(self._camera.to_map(action.pos))

    def _click(self, point: Point) -> None:
        """Num aliado que ainda não agiu, antes de o turno começar: ele passa a agir.
        No resto: a ação em foco, mirada no ponto."""
        battle = self.battle
        clicked = self._fighter_at(point)
        if (
            battle.active is None
            and clicked is not None
            and clicked != self.chosen
            and clicked in battle.choosable()
            and battle.fighters[clicked].player
        ):
            self.chosen = clicked
            return
        self._hover = point
        choice = self._focused()
        if choice is not None:
            self._use(choice.key)

    def _use(self, key: str) -> None:
        choice = next((c for c in self._choices if c.key == key), None)
        if choice is None or self.chosen is None:
            return
        if choice.aim == "open":
            self._form = choice.order.form
            return
        if choice.aim == "tab":
            self._open("magic")
            return
        if key.startswith(STORY):
            self._tell(choice)
            return
        order = self._order(choice)
        if order is None:
            self._say(self._text("combat.preview.pick"))
            return
        battle, actor = self.battle, self.chosen
        try:
            if battle.active is None:
                self._check(order, actor)
                battle.begin(actor)
                self._last = "party"
            if choice.key == "flee":
                battle.flee()
            else:
                battle.perform(order)
        except CombatError:
            self._say(self._text("combat.invalid"))
            return
        self.animator.sync()
        if order.action == "move" and battle.active is not None:
            self._open("right")
        self._close_turn()

    def _tell(self, choice: Choice) -> None:
        """Mudar o mundo com 1 PE: o Rótulo, no alvo sob o cursor. Não gasta ação."""
        battle, actor = self.battle, self.chosen or ""
        reason = self._unavailable(battle.fighters[actor], choice)
        if reason:
            self._say(reason)
            return
        order = self._order(choice)
        if order is None:
            self._say(self._text("combat.preview.pick"))
            return
        try:
            if battle.active is None:
                battle.begin(actor)
                self._last = "party"
            battle.tell(choice.key.removeprefix(STORY), order.target)
        except CombatError:
            self._say(self._text("combat.invalid"))
            return
        self.animator.sync()
        self._close_turn()

    def _check(self, order: Order, actor: str) -> None:
        """Confere a ordem antes de começar o turno: um clique errado não gasta a vez."""
        battle = self.battle
        kind = battle.book.actions[order.action].kind
        if kind == "move" and order.target not in battle.reach(actor):
            raise CombatError("fora do alcance")
        if kind in PREVIEWED:
            battle.preview(order, actor)

    def _close_turn(self) -> None:
        """Sem ações e sem passos que sobrem, o turno fecha sozinho."""
        battle = self.battle
        if battle.pending or battle.winner or battle.active is None:
            return
        fighter = battle.fighters[battle.active]
        if not fighter.player:
            return
        walking = fighter.moving and fighter.move_left > 0
        acts = battle.actions_left(fighter.id) > 0
        if fighter.standing and (acts or walking or self._extra_left(fighter)):
            return
        battle.end_turn()
        self._pick_chosen()

    def _extra_left(self, fighter: Fighter) -> bool:
        """Ainda há uma magia de Ação Extra a fazer nesta rodada."""
        if fighter.extra_used:
            return False
        forms = self.battle.book.forms
        return any(
            method.extra_action for form in fighter.forms for method in forms[form].methods.values()
        )

    def _choices_now(self, fighter: Fighter) -> list[Choice]:
        source = self._source
        if source in HANDS:
            return self._hand_choices(fighter, "left" if source == "left" else "right")
        if source.startswith("bar."):
            return self._bar_choices(fighter, int(source.removeprefix("bar.")))
        return self._choices_for(fighter, source)

    def _hand_choices(self, fighter: Fighter, hand: Hand) -> list[Choice]:
        """O que a mão faz: os golpes da arma que ela segura (vazia ou com escudo, as mãos
        esmagam), as ações sem item e a Magia. Com escudo, Preparar defesa vem primeiro."""
        battle, book, text = self.battle, self.battle.book, self._text
        weapon = book.weapons[battle.wielded(fighter.id, hand).id]
        index = battle.holding(fighter.id, hand)
        shield = index is not None and book.items[fighter.bag[index].item].slot == "shield"
        found: list[Choice] = []
        for action in (a for a in book.actions.values() if a.kind in HAND_KINDS):
            name, order, key = (
                text(action.name_key),
                Order(action.id, hand=hand),
                f"{hand}.{action.id}",
            )
            if action.kind == "attack":
                if action.attack in weapon.attacks:
                    found.append(Choice(key, name, order, "area", weapon.area))
            elif action.kind == "defend" and shield:
                found.insert(0, Choice(key, name, order, "fighter"))
            else:
                found.append(
                    Choice(key, name, order, "none" if action.kind == "aim" else "fighter")
                )
        found.append(Choice("magic", text("combat.group.magic"), Order("cast"), "tab"))
        return found

    def _bar_choices(self, fighter: Fighter, slot: int) -> list[Choice]:
        """O que o item do espaço faz: arma e escudo vão para a mão; o resto, a primeira
        ação de Itens que ele permite. Espaço vazio: nada."""
        book, text = self.battle.book, self._text
        index = next((i for i, s in enumerate(fighter.bag) if s.bar == slot), None)
        if index is None:
            return []
        stock = fighter.bag[index]
        item = book.items[stock.item]
        key = f"bar.{slot}"
        kinds = {a.kind: a for a in book.actions.values()}
        if item.weapon is not None or item.slot == "shield":
            label = text("combat.swap").format(weapon=text(item.name_key))
            return [Choice(key, label, Order(kinds["swap_weapon"].id, item=index), "none")]
        for kind in BAR_KINDS:
            action = kinds[kind]
            found = self._item_choices(fighter, action.id, kind, text(action.name_key))
            mine = [c for c in found if c.order.item == index]
            if mine:
                return [replace(mine[0], key=key)]
        return []

    def _choices_for(self, fighter: Fighter, group: str) -> list[Choice]:
        book, text = self.battle.book, self._text
        if group == "story":
            return [
                Choice(
                    f"{STORY}{label.id}",
                    text(label.name_key),
                    Order("story"),
                    STORY_AIMS[label.effect] if label.effect else "none",
                    label.area,
                )
                for label in book.story_labels.values()
            ]
        found: list[Choice] = []
        for action in (a for a in book.actions.values() if a.group == group):
            name = text(action.name_key)
            match action.kind:
                case "cast" if self._form is None:
                    # Primeiro a Forma; Esc volta a ela depois de abrir os Métodos.
                    for form_id in sorted(fighter.forms):
                        form = book.forms[form_id]
                        order = Order(action.id, form=form_id)
                        found.append(Choice(f"form.{form_id}", text(form.name_key), order, "open"))
                case "cast":
                    form = book.forms[self._form or ""]
                    for method, definition in form.methods.items():
                        label = f"{text(form.name_key)} · {text(f'magic.method.{method}')}"
                        order = Order(action.id, form=form.id, method=method)
                        aim = CAST_AIMS[definition.reach]
                        key = f"cast.{form.id}.{method}"
                        found.append(Choice(key, label, order, aim, definition.area))
                case "move":
                    found.append(Choice(action.id, name, Order(action.id), "square"))
                case "talk":
                    found.append(Choice(action.id, name, Order(action.id), "fighter"))
                case _:
                    found.append(Choice(action.id, name, Order(action.id), "none"))
        if group == "movement" and set(fighter.spot) & self.battle.exits:
            found.append(Choice("flee", text("combat.flee"), Order("move"), "none"))
        return found

    def _item_choices(
        self, fighter: Fighter, action: str, kind: ActionKind, name: str
    ) -> list[Choice]:
        """Uma linha por item da mochila que serve à ação; o Kit mostra os usos."""
        book, text = self.battle.book, self._text
        found: list[Choice] = []
        for index, stock in enumerate(fighter.bag):
            item = book.items[stock.item]
            order = Order(action, item=index)
            item_name = text(item.name_key)
            label = text("combat.item").format(action=name, item=item_name)
            if stock.uses is not None:
                label = text("combat.item_uses").format(
                    action=name, item=item_name, uses=stock.uses
                )
            key = f"{action}.{index}"
            if kind == "use_item" and item.treats is not None:
                found.append(Choice(key, label, order, "fighter"))
            elif kind == "throw" and item.throw is not None:
                found.append(Choice(key, label, order, "area", item.throw.area))
            elif kind == "trap" and item.trap is not None:
                found.append(Choice(key, label, order, "area", item.trap.area))
        return found

    def _focused(self) -> Choice | None:
        if self._menu is None or not self._choices:
            return None
        return self._choices[min(self._menu.focus, len(self._choices) - 1)]

    def _order(self, choice: Choice) -> Order | None:
        """A ordem com o alvo sob o cursor, o par e a divisão. None se a ação pede um alvo
        e não há."""
        self._retune(choice)
        order = self._aimed(choice)
        if order is None:
            return None
        if self._pair_index:
            pairs = self._pairs(order)
            if len(pairs) > 1:
                order = replace(order, aspects=pairs[self._pair_index % len(pairs)])
        if self._aim:
            traits = self._traits(order)
            if traits:
                order = replace(order, aim=traits[(self._aim - 1) % len(traits)][1])
        return replace(order, split=SPLITS[self._split])

    def _traits(self, order: Order) -> list[tuple[str, str]]:
        """As Características Lendárias inteiras dos chefes na área do golpe, como (chefe,
        Característica): o que B pode mirar (docs/09, "Chefes")."""
        battle = self.battle
        if battle.book.actions[order.action].kind not in ("attack", "throw"):
            return []
        try:
            targets = battle.preview(replace(order, aim=None), self.chosen)
        except CombatError:
            return []
        found = []
        for target in targets:
            state = battle.fighters[target.target].boss
            if state is not None:
                found += [(target.target, t.id) for t in state.traits if state.trait(t.id)]
        return found

    def _retune(self, choice: Choice) -> None:
        """O par, a divisão e o Engrandecer valem para a ação em foco; outra, de novo."""
        if choice.key != self._tuned_for:
            self._tuned_for, self._pair_index, self._split = choice.key, 0, 0
            self._enlarge, self._aim = False, 0

    def _can_enlarge(self, choice: Choice) -> bool:
        order = choice.order
        if order.method is None or order.form is None:
            return False
        return self.battle.can_enlarge(self.chosen or "", order.form, order.method)

    def _grown(self, choice: Choice) -> bool:
        return self._enlarge and choice.key == self._tuned_for and self._can_enlarge(choice)

    def _side_of(self, choice: Choice) -> int:
        """O lado da área da ação; com o Engrandecer ligado, o da área crescida."""
        order = choice.order
        if not self._grown(choice) or order.form is None or order.method is None:
            return choice.area
        return self.battle.cast_area(self.chosen or "", order.form, order.method, True)

    def _toggle_enlarge(self, choice: Choice) -> None:
        """G liga e desliga o Engrandecer na magia com área (docs/06 §4)."""
        if choice.order.method is None:
            return
        if not self._can_enlarge(choice):
            self._say(self._text("combat.enlarge.cannot"))
            return
        self._retune(choice)
        self._enlarge = not self._enlarge

    def _aimed(self, choice: Choice) -> Order | None:
        actor = self.battle.fighters[self.chosen or ""]
        order = choice.order
        if order.action == "cast":
            order = replace(order, power=self._slider.value, enlarge=self._grown(choice))
        point = self._hover
        match choice.aim:
            case "none":
                return order
            case "square" | "area":
                if point is None:
                    return None
                side = actor.side_len if choice.aim == "square" else self._side_of(choice)
                return replace(order, target=corner_at(self._focus, point, side))
            case "fighter":
                target = self._fighter_at(point) if point is not None else None
                actions = self.battle.book.actions
                kind = actions[order.action].kind if order.action in actions else None
                foe = target is not None and self.battle.fighters[target].side != actor.side
                if kind in ("defend", "use_item") and (target is None or foe):
                    target = actor.id
                return None if target is None else replace(order, target=target)
            case "open" | "tab":
                return None
        return None

    def _pairs(self, order: Order) -> list[tuple[str, ...]]:
        """Os pares que cabem na rolagem, do que mais soma: o primeiro é o de partida."""
        try:
            keys = self.battle.fitting(order, self.chosen)
        except CombatError:
            return []
        if len(keys) <= 2:
            return [tuple(keys)] if keys else []
        return list(combinations(keys, 2))

    def _pair_of(self, order: Order) -> tuple[str, ...]:
        if order.aspects is not None:
            return order.aspects
        pairs = self._pairs(order)
        return pairs[0] if pairs else ()

    def _split_matters(self, order: Order) -> bool:
        """Algum Aspecto do par aplica Condição numa ação que divide o Poder."""
        battle = self.battle
        if battle.book.actions[order.action].kind not in SPLIT_KINDS:
            return False
        pair = self._pair_of(order)
        aspects = battle.fighters[self.chosen or ""].aspects
        return any(a.applies for a in aspects if a.key in pair)

    def _tune(self, what: str) -> None:
        """Q troca o par; F, a divisão do Poder; B, a Característica Lendária mirada. Só
        quando há o que trocar."""
        choice = self._focused()
        order = self._order(choice) if choice is not None else None
        if order is None:
            return
        if what == "swap_aspects" and len(self._pairs(order)) > 1:
            self._pair_index += 1
        elif what == "split" and self._split_matters(order):
            self._split = (self._split + 1) % len(SPLITS)
        elif what == "aim_trait" and (traits := self._traits(order)):
            self._aim = (self._aim + 1) % (len(traits) + 1)
        elif what == "ability" and choice is not None:
            self._toggle_enlarge(choice)

    def _fighter_at(self, point: Point) -> str | None:
        square = corner_at(self._focus, point, 1)
        for fighter in self.battle.fighters.values():
            if fighter.standing and square in fighter.spot:
                return fighter.id
        return None

    def _point(self, pos: tuple[int, int]) -> None:
        """O cursor: mira no mapa, mostra as Condições sob uma barra de Limite ou o nome do
        item sob um espaço da barra."""
        self._tooltip.hide()
        for fighter_id, bar in self._bars.items():
            index = bar.hit(pos)
            if index is not None:
                self._tooltip.show(self._conditions_text(fighter_id, LIMITS[index]), pos)
                return
        name = self._slot_name(pos)
        if name:
            self._tooltip.show(name, pos)
            return
        if not self._over_ui(pos):
            self._hover = self._camera.to_map(pos)

    def _slot_name(self, pos: tuple[int, int]) -> str:
        """O nome do item no espaço sob o cursor, de quem age ou reage."""
        battle = self.battle
        owner = self._reactor if battle.pending is not None else self.chosen
        slot = self._bar.hit(pos) if owner is not None else None
        if slot is None or owner is None:
            return ""
        fighter = battle.fighters[owner]
        if slot in HANDS:
            index = battle.holding(owner, "left" if slot == "left" else "right")
        else:
            index = next((i for i, s in enumerate(fighter.bag) if s.bar == int(slot)), None)
        if index is None:
            return ""
        return self._text(battle.book.items[fighter.bag[index].item].name_key)

    def _over_ui(self, pos: tuple[int, int]) -> bool:
        return any(x <= pos[0] < x + w and y <= pos[1] < y + h for x, y, w, h in self._ui)

    # --- Reação ---------------------------------------------------------------------

    def _show_reaction(self) -> None:
        """Monta a Reação na barra: em cima de cada mão, o que se recebe bloqueando ou
        aparando; na linha curta, Esquivar, Resistir e a Magia. Marca a última Reação, se
        ainda cabe, ou a sugerida."""
        battle, text = self.battle, self._text
        pending = battle.pending
        if pending is None:
            return
        if pending.kind == "reroll":
            self._show_reroll(pending)
            return
        guard = self._guard if self._guard in pending.guards else None
        self._guard = guard
        reactor = guard or pending.target
        rows = battle.reaction_rows(guard)
        if guard is None:
            suggested = battle.suggest()
        else:
            best = max(rows, key=lambda r: r.unharmed)
            suggested = Reply(best.kind, hand=best.hand, guard=guard)
        last = self._last_reaction
        fits = last is not None and any(
            r.kind == last.kind and (r.hand == last.hand or r.kind != "block") for r in rows
        )
        wanted = last if last is not None and fits else suggested
        captions: dict[str, tuple[str, str | None]] = {}
        for hand in HANDS:
            row = next((r for r in rows if r.kind == "block" and r.hand == hand), None)
            if row is None:
                captions[hand] = ("", text("combat.reaction.only_resist"))
                continue
            index = battle.holding(reactor, hand)
            item = (
                battle.book.items[battle.fighters[reactor].bag[index].item]
                if index is not None
                else None
            )
            verb = text(
                "combat.reaction.parry"
                if item is not None and item.weapon
                else "combat.reaction.block"
            )
            captions[hand] = (f"{verb} · {self._row_detail(row)}", None)
        marked = wanted.hand if wanted.kind == "block" else None
        self._bar.set(self._slots(battle.fighters[reactor], captions, marked))
        title = "combat.reaction.guard_title" if guard else "combat.reaction.title"
        self._strip_title.set(
            text(title).format(
                name=self._names.get(pending.target, pending.target),
                attacker=self._names.get(pending.attacker, pending.attacker),
                threat=pending.threat,
                guard=self._names.get(reactor, reactor),
            )
        )
        physical = "block" in pending.options
        lines: list[tuple[str, ReplyKind | None, bool]] = []
        dodge = next((r for r in rows if r.kind == "dodge"), None)
        if dodge is not None:
            line = text("combat.reaction.key_dodge").format(detail=self._row_detail(dodge))
            lines.append((line, "dodge", wanted.kind == "dodge"))
        elif physical:
            lines.append((text("combat.reaction.guard_no_dodge"), None, False))
        resist = next((r for r in rows if r.kind == "resist"), None)
        if resist is not None:
            line = text("combat.reaction.key_resist").format(detail=self._row_detail(resist))
            lines.append((line, "resist", wanted.kind == "resist"))
        else:
            lines.append((text("combat.reaction.no_armor"), None, False))
        forms = battle.reaction_forms(reactor)
        magic = "combat.reaction.magic_waits" if forms else "combat.reaction.no_magic"
        self._strip_magic.set(text(magic))
        self._strip_guard.set(self._guard_line(pending))
        self._strip_kinds = []
        for label, (line, kind, chosen) in zip(self._strip_options, lines, strict=False):
            color = "parchment_400" if kind is None else "gold_300" if chosen else "text"
            label.set(line, color)
            self._strip_kinds.append(kind)
        mode = text(f"combat.timing.{TIMING_MODES[self._timing_mode]}")
        self._strip_footer.set(text("combat.timing.mode").format(mode=mode))
        self._panel_shown = True

    @property
    def _reactor(self) -> str:
        """Quem escolhe agora fora da vez: o alvo, ou o aliado da Salvaguarda."""
        pending = self.battle.pending
        if pending is None:
            return self.chosen or ""
        return self._guard or pending.target

    def _guard_line(self, pending: Pending) -> str:
        """A linha da Salvaguarda: quem pode reagir no lugar, e quem está reagindo."""
        if not pending.guards:
            return ""
        names = ", ".join(self._names.get(g, g) for g in pending.guards)
        if self._guard is None:
            return self._text("combat.reaction.guard_offer").format(names=names)
        name = self._names.get(pending.target, pending.target)
        return self._text("combat.reaction.guard_back").format(name=name)

    def _show_reroll(self, pending: Pending) -> None:
        """A rolagem deu Falha: a Segunda Chance (docs/06 §4) rola de novo o menor dado; o
        PE (docs/06 §5, P) rola tudo de novo, com bônus no Poder final; Esc fica com ela.
        Enter escolhe a primeira."""
        battle, text = self.battle, self._text
        fighter = battle.fighters[pending.target]
        bonus = next((t.bonus for t in fighter.talents if t.effect == "reroll"), 0)
        outcome = text(f"outcome.{outcome_of(pending.total)}")
        name = self._names.get(fighter.id, fighter.id)
        title = text("combat.reroll.title").format(name=name, total=pending.total, outcome=outcome)
        self._strip_title.set(title)
        self._show_dice(pending.dice, title)
        self._bar.set(self._slots(fighter, {}, None))
        extra = text("combat.reroll.bonus").format(bonus=bonus) if bonus else ""
        story = text("combat.reroll.story").format(
            points=fighter.story_points, bonus=battle.book.rules.story.reroll_bonus
        )
        texts: dict[ReplyKind, str] = {
            "reroll": text("combat.reroll.again").format(low=min(pending.dice), bonus=extra),
            "story": story,
            "keep": text("combat.reroll.keep"),
        }
        self._strip_kinds = []
        for label, kind in zip(self._strip_options, pending.options, strict=False):
            label.set(texts[kind], "gold_300" if kind == pending.options[0] else "text")
            self._strip_kinds.append(kind)
        uses = battle.uses_left(fighter.id, "reroll")
        notes = (
            [text("combat.reroll.uses").format(uses=uses)] if "reroll" in pending.options else []
        )
        self._strip_magic.set(" · ".join(notes))
        self._strip_guard.set("")
        self._strip_footer.set("")
        self._panel_shown = True

    def _handle_reroll(self, action: Action) -> None:
        reply: Reply | None = None
        pending = self.battle.pending
        if pending is None:
            return
        if action.name == "confirm" and action.pos is None:
            reply = Reply(pending.options[0])
        elif action.name == "story" and "story" in pending.options:
            reply = Reply("story")
        elif action.name == "cancel":
            reply = Reply("keep")
        elif action.name == "confirm" and action.pos is not None:
            for (x, y, w, h), kind in self._strip_rects:
                if kind and x <= action.pos[0] < x + w and y <= action.pos[1] < y + h:
                    reply = Reply(kind)
        if reply is not None:
            self._respond(reply, None)

    def _row_detail(self, row: ReactionRow) -> str:
        text = self._text
        if len(row.left) == 1:
            return text("combat.reaction.receives").format(value=row.left[0][1])
        # Falha, parcial, sucesso e crítico (docs/04): a Falha Crítica cabe na Falha.
        left = {outcome: value for outcome, value, _ in row.left}
        # Grau impossível com esse Poder: um traço.
        levels = "/".join(str(left.get(outcome, "-")) for outcome in reversed(SHOWN))
        chance = round(100 * row.unharmed)
        return text("combat.reaction.detail").format(levels=levels, chance=chance)

    def _handle_reaction(self, action: Action) -> None:
        if self._reacting is not None:
            if action.name == "confirm":
                self._timing_bar.stop()
            return
        pending = self.battle.pending
        if not self._panel_shown or pending is None:
            return
        if pending.kind == "reroll":
            self._handle_reroll(action)
            return
        if action.name == "ability" and pending.guards:
            # G passa a Reação para o próximo aliado da Salvaguarda e, no fim, de volta.
            order = (None, *pending.guards)
            self._guard = order[(order.index(self._guard) + 1) % len(order)]
            self._show_reaction()
            return
        guard = self._guard
        reply: Reply | None = None
        if action.name in HAND_KEYS:
            reply = Reply("block", hand=HAND_KEYS[action.name], guard=guard)
        elif action.name == "react_dodge":
            reply = Reply("dodge", guard=guard)
        elif action.name == "react_resist":
            reply = Reply("resist", guard=guard)
        elif action.name == "confirm" and action.pos is not None:
            slot = self._bar.hit(action.pos)
            if slot in HANDS:
                reply = Reply("block", hand="left" if slot == "left" else "right", guard=guard)
            for (x, y, w, h), kind in self._strip_rects:
                if kind and x <= action.pos[0] < x + w and y <= action.pos[1] < y + h:
                    reply = Reply(kind, guard=guard)
        if reply is None:
            return
        if reply.kind not in self.battle.reaction_options(guard):
            if reply.kind == "dodge" and guard is not None:
                reason = "combat.reaction.guard_no_dodge"
            elif reply.kind == "resist":
                reason = "combat.reaction.no_armor"
            else:
                reason = "combat.reaction.only_resist"
            self._say(self._text(reason))
            return
        self._last_reaction = reply
        rolls = not (reply.kind == "resist" and "block" in pending.options)
        mode = TIMING_MODES[self._timing_mode]
        if not rolls:
            self._respond(reply, None)
        elif mode == "off":
            self._respond(reply, "off")
        else:
            spec = self._timing_modes[mode]
            self._timing_bar.start(spec["seconds"], spec["band"], spec["center"])
            self._reacting = reply

    def _respond(self, reply: Reply, timing: Timing | None) -> None:
        battle = self.battle
        if timing in GRADES:
            grade = self._text(f"combat.timing.{timing}")
            bonus = battle.book.rules.timing[timing]
            self._say(self._text("combat.timing.result").format(grade=grade, bonus=f"{bonus:+d}"))
        self._reacting = None
        self._panel_shown = False
        self._guard = None
        battle.respond(replace(reply, timing=timing))
        self.animator.sync()
        self._close_turn()

    # --- Desenho: partes ------------------------------------------------------------

    def _overlays(self) -> list[tuple[int, list[Sprite]]]:
        """Fogo no chão, a grade perto de quem age, onde se anda e a área sob o cursor."""
        battle, colors, theme = self.battle, self._overlay_colors, self._context.theme
        found: list[tuple[int, list[Sprite]]] = []
        fire = theme.color(colors["fire"])
        for piece in battle.pieces.values():
            if piece.kind == "zone" and battle.on_fire(piece):
                for floor in {s[0] for s in piece.squares}:
                    cells = [(s[1], s[2]) for s in piece.squares if s[0] == floor]
                    found.append((floor, self._grid.fill(cells, fire, colors["fire_alpha"])))
        zone = theme.color(colors["zone"])
        for temporary in battle.zones:
            for floor in {s[0] for s in temporary.squares}:
                cells = [(s[1], s[2]) for s in temporary.squares if s[0] == floor]
                found.append((floor, self._grid.fill(cells, zone, colors["zone_alpha"])))
        trap, lair = theme.color(colors["trap"]), theme.color(colors["lair"])
        for placed in battle.traps:
            # As do inimigo ficam escondidas; as do Covil, não: o chefe as cria às claras.
            from_lair = battle.fighters[placed.owner].boss is not None
            if placed.side != "party" and not from_lair:
                continue
            color = lair if from_lair else trap
            for floor in {s[0] for s in placed.squares}:
                cells = [(s[1], s[2]) for s in placed.squares if s[0] == floor]
                found.append((floor, self._grid.fill(cells, color, colors["trap_alpha"])))
        if not self._players_turn() or self.chosen is None:
            return found
        actor = battle.fighters[self.chosen]
        floor, column, row = actor.square
        radius = colors["grid_radius"]
        near = [
            (c, r)
            for c in range(max(column - radius, 0), min(column + radius, battle.grid.columns))
            for r in range(max(row - radius, 0), min(row + radius, battle.grid.rows))
            if battle.grid.fits((floor, c, r), 1)
        ]
        grid = theme.color(colors["grid"])
        found.append((floor, self._grid.edges(near, grid, colors["grid_alpha"])))
        choice = self._focused()
        if choice is None:
            return found
        if choice.aim == "square":
            one, two = self._reach(), self._reach_two()
            for painted, key in ((set(one), "reach_one"), (two, "reach_two")):
                color = theme.color(colors[key])
                for level in {s[0] for s in painted}:
                    cells = [(s[1], s[2]) for s in painted if s[0] == level]
                    found.append((level, self._grid.fill(cells, color, colors["reach_alpha"])))
        order = self._order(choice)
        if order is not None and isinstance(order.target, tuple):
            side = actor.side_len if choice.aim == "square" else self._side_of(choice)
            squares = footprint(order.target, side)
            color = theme.color(colors["area"])
            cells = [(s[1], s[2]) for s in squares]
            found.append((order.target[0], self._grid.fill(cells, color, colors["area_alpha"])))
        return found

    def _reach(self) -> dict[Square, int]:
        battle, actor = self.battle, self.battle.fighters[self.chosen or ""]
        key = (actor.id, actor.square, actor.moving, actor.move_left, len(battle.log))
        if self._reach_cache[0] != key:
            self._reach_cache = (key, battle.reach(actor.id))
        return self._reach_cache[1]

    def _reach_two(self) -> set[Square]:
        """Aonde se chega gastando também a segunda ação, na outra cor (docs/09, "Turnos").
        Só antes de andar, com duas ações. É a soma dos dois passos, por isso aproximada."""
        battle, actor = self.battle, self.battle.fighters[self.chosen or ""]
        fresh = battle.active is None or (actor.actions >= 2 and not actor.moving)
        if not fresh:
            return set()
        key = (actor.id, actor.square, len(battle.log))
        if self._reach_two_cache[0] != key:
            budget = 2 * battle.book.actions["move"].range
            far = set(battle.reach(actor.id, budget)) - set(self._reach())
            self._reach_two_cache = (key, far)
        return self._reach_two_cache[1]

    def _marks_of(self, fighter: Fighter, at: Point, diameter: float, focus: int) -> list[Sprite]:
        """A barra do Limite mais cheio, as Condições como pontos e o selo de andar."""
        layout, theme, white = self._token_layout, self._context.theme, self._marks.white
        books = self.battle.book.conditions
        shares = []
        for limit in LIMITS:
            bar = limit_bar(limit, fighter.limits[limit], fighter.conditions, books)
            shares.append(bar.remaining / bar.cap if bar.cap else 0)
        share = min(shares)
        height = layout["bar_height"]
        x, y = at
        bottom = y + diameter / 2 + height
        sprites = [
            Sprite(white, (x, bottom), (diameter, height), tint=theme.color("leather_950")),
            Sprite(
                white,
                (x - diameter * (1 - share) / 2, bottom),
                (diameter * share, height),
                tint=theme.color("moss" if share >= 1 else "seal_light"),
            ),
        ]
        chip = height * 1.5
        for index, condition in enumerate(fighter.conditions[: layout["chips"]]):
            color = "moss" if books[condition.definition].positive else "seal"
            spot = (x - diameter / 2 + chip * (index + 0.5) * 1.2, y - diameter / 2 - chip / 2)
            sprites.append(Sprite(white, spot, (chip, chip), tint=theme.color(color)))
        floor = fighter.square[0]
        if floor != focus:
            seal = self._marks.up if floor > focus else self._marks.down
            size = layout["seal_size"]
            sprites.append(Sprite(seal, (x + diameter / 2, y - diameter / 2), (size, size)))
        return sprites

    def _draw_top(self) -> None:
        battle, text = self.battle, self._text
        side = text(f"combat.turn.{battle.side}")
        self._round.set(text("combat.round").format(round=battle.round, side=side))
        width = self._size[0]
        y = MARGIN
        self._round.draw((width - self._round.size[0]) / 2, y)
        y += self._round.size[1] + LINE_GAP
        for line, label in zip(self.animator.lines, self._log_labels, strict=False):
            label.set(line)
            label.draw((width - label.size[0]) / 2, y)
            y += label.size[1]

    def _draw_party(self, canvas: Canvas) -> None:
        width = self._sizes["party_width"]
        x = self._size[0] - MARGIN - width
        heights = 0.0
        # Primeiro mede, desenhando fora; depois o painel por baixo e as barras por cima.
        rows = []
        for fighter in self._party:
            values = []
            for limit in LIMITS:
                bar = limit_bar(
                    limit, fighter.limits[limit], fighter.conditions, self.battle.book.conditions
                )
                values.append(BarValue(self._text(f"combat.limit.{limit}"), bar.remaining, bar.cap))
            rows.append((fighter, values))
        line = self._context.theme.font("reading").get_linesize()
        measure = self._context.theme.font("measure").get_linesize()
        each = line + 6 + 3 * (measure + 6) + LINE_GAP
        heights = each * len(rows)
        area = (x, MARGIN, width, heights + 2 * PADDING)
        self._panel.draw(canvas, area)
        self._ui.append(area)
        y = MARGIN + PADDING
        for fighter, values in rows:
            color = "gold_300" if fighter.id == self.chosen else "parchment_50"
            if not fighter.standing:
                color = "leather_600"
            name = self._names.get(fighter.id, fighter.id)
            self._bars[fighter.id].draw(x + PADDING, y, name, values, color)
            y += each

    def _draw_surprise(self, canvas: Canvas) -> None:
        """A Ação Surpresa, sempre à vista ao lado da barra, se alguém tem a Habilidade:
        quem a faz e os usos, ou que ela espera a brecha."""
        battle, text = self.battle, self._text
        owners = [f for f in self._party if any(t.effect == "out_of_turn" for t in f.talents)]
        if not owners or battle.winner is not None:
            return
        wanted, who = self._surprise_wanted, self._surpriser()
        if wanted is not None:
            line = text("combat.surprise.queued").format(name=self._names.get(wanted, wanted))
            color = "gold_300"
        elif who is not None:
            uses = battle.uses_left(who, "out_of_turn")
            line = text("combat.surprise.ready").format(name=self._names.get(who, who), uses=uses)
            color = "text"
        else:
            line, color = text("combat.surprise.spent"), "parchment_400"
        label = self._surprise_label
        label.set(line, color)
        x, y, width, height = self._surprise_area
        top = y + (height - label.size[1] - PADDING) / 2
        area = (x, top, width, label.size[1] + PADDING)
        self._panel.draw(canvas, area)
        self._ui.append(area)
        label.draw(x + PADDING / 2, top + PADDING / 2)

    def _sync_menu(self) -> None:
        """Monta o menu do que está aberto, se algo mudou: a mão, a aba, o espaço da barra,
        a Forma, as ações que restam ou os itens."""
        battle, fighter = self.battle, self.battle.fighters[self.chosen or ""]
        key = (
            fighter.id,
            self._source,
            self._form,
            tuple(s.place for s in fighter.bag),
            battle.actions_left(fighter.id),
            fighter.moving,
            len(battle.log),
        )
        if key == self._menu_key:
            return
        same = self._menu is not None and key[:3] == self._menu_key[:3]
        focus = self._menu.focus if self._menu is not None and same else 0
        self._menu_key = key
        self._choices = self._choices_now(fighter)
        items = [MenuItem(c.key, c.text, self._unavailable(fighter, c)) for c in self._choices]
        if not items:
            items = [MenuItem("", self._text("combat.nothing"), "")]
        line = self._sizes["menu_line"]
        self._menu = MenuList(
            self._context.theme,
            items,
            x=MARGIN + PADDING,
            y=self._menu_bottom - len(items) * line - PADDING,
            width=self._sizes["actions_width"] - 2 * PADDING,
            line_height=line,
        )
        self._menu.focus = min(focus, len(items) - 1)

    def _slots(
        self, fighter: Fighter, captions: Mapping[str, tuple[str, str | None]], marked: str | None
    ) -> list[Slot]:
        """As mãos e a barra de quem age ou reage: a imagem, a tecla, os usos do Kit e a
        legenda. A outra mão da arma de duas mãos aparece apagada."""
        battle, book, assets = self.battle, self.battle.book, self._context.theme.assets
        slots: list[Slot] = []
        for hand in HANDS:
            index = battle.holding(fighter.id, hand)
            icon, faded = None, False
            if index is not None:
                held = fighter.bag[index]
                icon, faded = assets.image(book.items[held.item].icon), held.hand != hand
            caption, unavailable = captions.get(hand, ("", None))
            keycap = self._text(f"combat.key.{hand}")
            slots.append(Slot(hand, keycap, icon, caption, "", unavailable, marked == hand, faded))
        for slot in range(BAR_SLOTS):
            stock = next((s for s in fighter.bag if s.bar == slot), None)
            icon, note = None, ""
            if stock is not None:
                icon = assets.image(book.items[stock.item].icon)
                note = "" if stock.uses is None else str(stock.uses)
            key = str(slot)
            caption, unavailable = captions.get(key, ("", None))
            slots.append(Slot(key, str(slot + 1), icon, caption, note, unavailable, marked == key))
        return slots

    def _draw_actions(self, canvas: Canvas) -> None:
        fighter = self.battle.fighters[self.chosen or ""]
        self._sync_menu()
        menu = self._menu
        if menu is None:
            return
        top = menu.item_rect(0)[1] - PADDING
        area: Area = (MARGIN, top, self._sizes["actions_width"], self._menu_bottom - top)
        choice = self._focused()
        if choice is not None and choice.order.method:
            area = self._draw_slider(fighter, choice, area)
        self._panel.draw(canvas, area)
        self._ui.append(area)
        menu.draw()
        if choice is not None and choice.order.method:
            self._slider.draw(self._slider_caption(fighter))
        self._panel.draw(canvas, self._tabs_area)
        self._ui.append(self._tabs_area)
        self._tabs.draw()
        source = self._source
        marked = source if source in HANDS else source.removeprefix("bar.")
        self._bar.set(self._slots(fighter, {}, marked))
        self._ui.append(self._bar.area)
        self._bar.draw()

    def _draw_reaction(self, canvas: Canvas) -> None:
        """A barra de quem reage, com as legendas nas mãos, e em cima dela três linhas:
        quem reage e o modo do teste de tempo; Esquivar e Resistir; a Magia."""
        self._ui.append(self._bar.area)
        self._bar.draw()
        options = self._strip_options[: len(self._strip_kinds)]
        title, footer, magic = self._strip_title, self._strip_footer, self._strip_magic
        guard = self._strip_guard
        first = max(title.size[1], footer.size[1])
        second = max((label.size[1] for label in options), default=0)
        height = first + second + magic.size[1] + 2 * LINE_GAP
        if guard.text:
            height += guard.size[1] + LINE_GAP
        x, _, width, _ = self._bar.area
        top = self._menu_bottom - height - 2 * PADDING
        area = (x, top, width, height + 2 * PADDING)
        self._panel.draw(canvas, area)
        self._ui.append(area)
        y = top + PADDING
        title.draw(x + PADDING, y)
        footer.draw(x + width - PADDING - footer.size[0], y + first - footer.size[1])
        y += first + LINE_GAP
        left = x + PADDING
        self._strip_rects = []
        for label, kind in zip(options, self._strip_kinds, strict=True):
            label.draw(left, y)
            self._strip_rects.append(((left, y, label.size[0], second), kind))
            left += label.size[0] + 2 * PADDING
        y += second + LINE_GAP
        magic.draw(x + PADDING, y)
        if guard.text:
            guard.draw(x + PADDING, y + magic.size[1] + LINE_GAP)
        if self._reacting is not None:
            bar_w, bar_h = self._timing_bar.area[2:]
            self._timing_bar.area = ((self._size[0] - bar_w) / 2, top - 3 * bar_h, bar_w, bar_h)
            self._timing_bar.draw(self._text("combat.timing.caption"))

    def _draw_slider(self, fighter: Fighter, choice: Choice, area: Area) -> Area:
        """Põe o controle de Poder em cima do menu e devolve o painel crescido."""
        cap = self.battle.cast_cap(fighter.id, choice.order.form or "", choice.order.method)
        if self._slider.maximum != cap:
            self._slider.set(self._slider.value, cap)
        x, top, width, height = area
        grown = 4 * self._slider_height + self._context.theme.font("measure").get_linesize()
        slider_y = top - grown + PADDING
        self._slider.area = (
            x + PADDING,
            slider_y,
            self._sizes["slider_width"],
            self._slider_height,
        )
        return x, top - grown, width, height + grown

    def _slider_caption(self, fighter: Fighter) -> str:
        bar = limit_bar(
            "spirit", fighter.limits["spirit"], fighter.conditions, self.battle.book.conditions
        )
        power = self._slider.value
        left = max(bar.remaining - power, 0)
        return self._text("combat.power").format(power=power, left=left)

    def _unavailable(self, fighter: Fighter, choice: Choice) -> str | None:
        if choice.key.startswith(STORY):
            return self._story_reason(fighter, choice)
        if self.battle.active != fighter.id:
            return None
        walking = fighter.moving and fighter.move_left > 0
        if self.battle.actions_left(fighter.id) > 0 or (choice.order.action == "move" and walking):
            return None
        if choice.order.method and not fighter.extra_used:
            form = self.battle.book.forms[choice.order.form or ""]
            if form.methods[choice.order.method or "en"].extra_action:
                return None
        return self._text("combat.no_actions")

    def _story_reason(self, fighter: Fighter, choice: Choice) -> str | None:
        """Por que o Rótulo não cabe: espera um sistema, falta PE ou já mudou o mundo."""
        label = self.battle.book.story_labels[choice.key.removeprefix(STORY)]
        if label.waits_key is not None:
            return self._text(label.waits_key)
        if self.battle.story_left(fighter.id, "label"):
            return None
        used = fighter.used.get("story.label", 0)
        return self._text("combat.story.used" if used else "combat.story.no_points")

    def _story_lines(self, choice: Choice) -> list[PreviewLine]:
        """A prévia do Rótulo: o que ele faz, o PE que gasta e o Poder da rolagem."""
        battle, text = self.battle, self._text
        fighter = battle.fighters[self.chosen or ""]
        label = battle.book.story_labels[choice.key.removeprefix(STORY)]
        found = [PreviewLine(choice.text, "gold_300"), PreviewLine(text(label.text_key))]
        reason = self._story_reason(fighter, choice)
        if reason:
            return [*found, PreviewLine(reason, "seal_light")]
        power = battle.story_power(fighter.id)
        line = text("combat.story.cost").format(points=fighter.story_points, power=f"{power:+d}")
        found.append(PreviewLine(line, "parchment_200"))
        if choice.aim != "none" and self._order(choice) is None:
            found.append(PreviewLine(text("combat.preview.pick"), "parchment_400"))
        return found

    def _draw_preview(self, canvas: Canvas) -> None:
        choice = self._focused()
        self._tune_rects = []
        if choice is None:
            return
        lines = self._preview_lines(choice)
        theme = self._context.theme
        width = self._sizes["preview_width"]
        if len(self._preview_labels) < len(lines):
            self._preview_labels += [
                Label(theme, "", role="reading", wrap_width=width - 2 * PADDING)
                for _ in range(len(lines) - len(self._preview_labels))
            ]
        labels = self._preview_labels[: len(lines)]
        for label, line in zip(labels, lines, strict=True):
            label.set(line.text, line.color)
        height = sum(label.size[1] for label in labels) + LINE_GAP * (len(labels) - 1)
        x = self._size[0] - MARGIN - width
        y = self._menu_bottom - height - 2 * PADDING
        area = (x, y, width, height + 2 * PADDING)
        self._panel.draw(canvas, area)
        self._ui.append(area)
        y += PADDING
        self._tune_rects = []
        for index, label in enumerate(labels):
            label.draw(x + PADDING, y)
            what = self._tune_lines.get(index)
            if what is not None:
                self._tune_rects.append(((x, y, width, label.size[1]), what))
            y += label.size[1] + LINE_GAP

    def _preview_lines(self, choice: Choice) -> list[PreviewLine]:
        battle, actor = self.battle, self.chosen or ""
        order = self._order(choice)
        key = (choice.key, order, len(battle.log), battle.active, self._slider.value)
        if key == self._preview_key:
            return self._cached_preview
        self._preview_key = key
        self._tune_lines = {}
        text = self._text
        title = PreviewLine(choice.text, "gold_300")
        if choice.key.startswith(STORY):
            self._cached_preview = self._story_lines(choice)
            return self._cached_preview
        kind = battle.book.actions[order.action].kind if order is not None else None
        if choice.aim == "open":
            found = [title, PreviewLine(text("combat.preview.method"), "parchment_400")]
        elif order is None:
            found = [title, PreviewLine(text("combat.preview.pick"), "parchment_400")]
        elif order.action == "move" and choice.key != "flee":
            cost = self._reach().get(order.target) if isinstance(order.target, tuple) else None
            if cost is None:
                found = [title, PreviewLine(text("combat.preview.invalid"), "seal_light")]
            else:
                fighter = battle.fighters[actor]
                budget = fighter.move_left if fighter.moving else battle.book.actions["move"].range
                line = text("combat.preview.move").format(cost=cost, left=budget - cost)
                found = [title, PreviewLine(line)]
        elif kind == "use_item" and not self._can_treat(order):
            found = [title, PreviewLine(text("combat.preview.cannot_treat"), "seal_light")]
        elif kind == "use_item" and (power := self._potion(order)) is not None:
            found = [title, PreviewLine(text("combat.preview.potion").format(power=power))]
        elif kind in PREVIEWED:
            found = [title, *self._tuning_lines(order), *self._preview.lines(battle, order, actor)]
        else:
            found = [title, PreviewLine(text("combat.preview.ready"), "parchment_200")]
        self._cached_preview = found
        return found

    def _tuning_lines(self, order: Order) -> list[PreviewLine]:
        """O par que entra (`▾` se há outro) e, se conta, a divisão do Poder. Logo abaixo
        do título: as linhas 1 e 2 da prévia."""
        text, found = self._text, []
        pair = self._pair_of(order)
        if pair:
            aspects = {a.key: a for a in self.battle.fighters[self.chosen or ""].aspects}
            names = " + ".join(f"{text(key)} {aspects[key].level}" for key in pair)
            more = len(self._pairs(order)) > 1
            line = text("combat.preview.pair_more" if more else "combat.preview.pair")
            found.append(PreviewLine(line.format(pair=names), "parchment_200"))
            if more:
                self._tune_lines[len(found)] = "swap_aspects"
        if self._split_matters(order):
            split = text(f"combat.split.{order.split}")
            found.append(PreviewLine(text("combat.preview.split").format(split=split)))
            self._tune_lines[len(found)] = "split"
        traits = self._traits(order)
        if traits:
            line = text("combat.preview.aim_boss")
            if order.aim is not None:
                boss, _ = next(t for t in traits if t[1] == order.aim)
                boss_state = self.battle.fighters[boss].boss
                trait = boss_state.trait(order.aim) if boss_state else None
                if boss_state is not None and trait is not None:
                    left = trait.durability - boss_state.wear.get(trait.id, 0)
                    line = text("combat.preview.aim_trait").format(
                        trait=text(trait.name_key), left=left
                    )
            found.append(PreviewLine(line, "gold_300" if order.aim else "parchment_200"))
            self._tune_lines[len(found)] = "aim_trait"
        choice = self._focused()
        if choice is not None and self._can_enlarge(choice):
            state = text("combat.enlarge.on" if order.enlarge else "combat.enlarge.off")
            side = self._side_of(choice)
            line = text("combat.preview.enlarge").format(state=state, side=side)
            found.append(PreviewLine(line, "gold_300" if order.enlarge else "parchment_200"))
            self._tune_lines[len(found)] = "ability"
        return found

    def _can_treat(self, order: Order) -> bool:
        try:
            self.battle.preview(order, self.chosen)
        except CombatError:
            return False
        return True

    def _potion(self, order: Order) -> int | None:
        """O quanto a poção trata, sem rolar; None se o item rola (o Kit)."""
        fighter = self.battle.fighters[self.chosen or ""]
        if order.item is None or not 0 <= order.item < len(fighter.bag):
            return None
        treats = self.battle.book.items[fighter.bag[order.item].item].treats
        return treats.power if treats is not None else None

    def _draw_popups(self) -> None:
        seconds = self.animator.timing["popup_seconds"]
        for popup in self.animator.popups:
            if popup.floor != self._focus:
                continue
            key = (popup.text, popup.color)
            label = self._popup_labels.get(key)
            if label is None:
                label = Label(self._context.theme, popup.text, color=popup.color)
                self._popup_labels[key] = label
            x, y = self._camera.to_screen(popup.at)
            rise = 60 * popup.time / seconds
            label.draw(x - label.size[0] / 2, y - 50 - rise)

    def _draw_result(self, canvas: Canvas) -> None:
        """O resultado, o que cada um ganhou com a luta e a tecla para seguir."""
        winner = self.battle.winner or "fled"
        self._result.set(self._text(f"combat.result.{winner}"))
        if len(self._summary_labels) != len(self.summary):
            theme = self._context.theme
            self._summary_labels = [Label(theme, "", role="reading") for _ in self.summary]
        for label, line in zip(self._summary_labels, self.summary, strict=True):
            label.set(line)
        lines = [self._result, *self._summary_labels, self._hint]
        width = max(label.size[0] for label in lines) + 2 * PADDING
        height = sum(label.size[1] for label in lines) + LINE_GAP * (len(lines) - 1)
        height += 2 * PADDING
        x = (self._size[0] - width) / 2
        y = (self._size[1] - height) / 2
        self._panel.draw(canvas, (x, y, width, height))
        line_y = y + PADDING
        for label in lines:
            label.draw(x + (width - label.size[0]) / 2, line_y)
            line_y += label.size[1] + LINE_GAP

    # --- Apoio ----------------------------------------------------------------------

    def _show_dice(self, faces: Sequence[int], line: str, every: bool = False) -> None:
        """Os dois maiores contam; o chefe rola três. `every`: contam todos (a Sorte)."""
        order = sorted(range(len(faces)), key=lambda i: faces[i])
        self._tray.show(faces, order if every else order[-2:], line)

    def _conditions_text(self, fighter_id: str, limit: str) -> str:
        fighter, books = self.battle.fighters[fighter_id], self.battle.book.conditions
        names = [
            f"{self._text(books[c.definition].name_key)} {c.level}"
            for c in fighter.conditions
            if books[c.definition].limit == limit
        ]
        return ", ".join(names) or self._text("combat.conditions.none")

    def _say(self, line: str) -> None:
        self.animator.say(line)

    def _text(self, key: str) -> str:
        return self._context.text(key)


def center_point(fighter: Fighter) -> Point:
    """O centro do espaço de um lutador, em metros: onde o token volta à exploração."""
    return center_of(fighter.square, fighter.side_len)
