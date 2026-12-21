"""CombatMode: a luta como um modo da exploração (docs/02, "Combate dentro da exploração";
docs/04, "Tela de combate"; docs/09).

O mapa, a câmera e a névoa continuam os da exploração. Aqui ficam a luta (`Battle`), quem
anima os eventos dela (`EventAnimator`) e a interface: abas de ações, prévia, painel de
Reação, teste de tempo, dados e barras de Limite.

**Vez do grupo**: clicar num aliado que ainda não agiu o escolhe (vez livre), até o
turno dele começar. F1 a F5 trocam o grupo de ações; W e S, ou o mouse, trocam a ação. O
cursor no mapa mira, e a prévia mostra chance, Poder, as tags que reagem, distância,
cobertura e andar, sempre antes do clique. Clique, ou Enter, confirma. Backspace desfaz o
andar; R fecha o turno, que também fecha sozinho quando as ações acabam.

**O par de Aspectos** (`▾`): o que mais soma já vem escolhido; Q, ou clique na linha do
par na prévia, passa para o próximo par que cabe. Se um Aspecto do par aplica Condição,
F troca a divisão do Poder: metade e metade, toda na ação ou toda nos Aspectos.

**Itens**: cada item da mochila que serve vira uma linha (Usar, Arremessar, Armar). A
armadilha do grupo aparece no chão; a do outro lado, não.

**Reação**: 1 a 3 escolhem; Espaço repete a última (ou a sugerida) e para o marcador do
teste de tempo. F8 troca o modo do teste: normal, calmo, desligado.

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
    ReactionKind,
    ReactionRow,
    Reply,
    Side,
    Winner,
)
from zehenya.domain.combat_rules import ActionKind, Split, Timing
from zehenya.domain.conditions import limit_bar
from zehenya.domain.encounters import corner_at
from zehenya.domain.grid import Square, footprint
from zehenya.domain.magic import Reach
from zehenya.domain.maps import Point
from zehenya.domain.movement import SQUARE
from zehenya.domain.rng import Rng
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
from zehenya.ui.reaction_panel import ReactionOption, ReactionPanel
from zehenya.ui.tab_bar import TabBar
from zehenya.ui.timing_bar import TimingBar
from zehenya.ui.tooltip import Tooltip

GROUPS = ("items", "combat", "magic", "movement", "interaction")
TAB_KEYS = tuple(f"group_{n}" for n in range(1, len(GROUPS) + 1))
TIMING_MODES = ("normal", "calm", "off")
MARGIN = 32
PADDING = 24
LINE_GAP = 8
# O que o grau do tempo diz na tela, em ordem: do melhor ao pior.
GRADES: tuple[Timing, ...] = ("center", "band", "miss")
# `open`: não age, abre os Métodos de uma Forma.
Aim = Literal["none", "square", "area", "fighter", "open"]
# Como mirar a magia, pelo alcance do Método: En em si, In num lutador, Po numa área.
CAST_AIMS: dict[Reach, Aim] = {"self": "none", "touch": "fighter", "ranged": "area"}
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
        tabs_area = (
            MARGIN,
            height - MARGIN - sizes["tabs_height"],
            sizes["actions_width"],
            sizes["tabs_height"],
        )
        groups = [self._text(f"combat.group.{g}") for g in GROUPS]
        self._tabs = TabBar(theme, groups, tabs_area, role="reading")
        reaction_area = (
            (width - sizes["reaction_width"]) / 2,
            height - MARGIN - sizes["reaction_height"],
            sizes["reaction_width"],
            sizes["reaction_height"],
        )
        self._reaction = ReactionPanel(theme, panel, reaction_area)
        self._timing_bar = TimingBar(
            theme,
            (
                (width - sizes["timing_width"]) / 2,
                reaction_area[1] - 3 * sizes["timing_height"],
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
        self._popup_labels: dict[tuple[str, str], Label] = {}
        self._bars = {
            f.id: LimitBar(theme, sizes["party_width"] - 2 * PADDING) for f in self._party
        }
        self.chosen: str | None = None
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
        self._last_reaction: ReactionKind | None = None
        self._reacting: ReactionKind | None = None
        self._panel_shown = False
        # A troca do par e a divisão valem para a ação em foco; outra ação, de novo.
        self._tuned_for: str | None = None
        self._pair_index = 0
        self._split = 0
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
        self._draw_popups()
        battle = self.battle
        if battle.winner is not None and not self.animator.busy:
            self._draw_result(canvas)
        elif battle.pending is not None and self._panel_shown and not self.animator.busy:
            self._ui.append(self._reaction.area)
            self._reaction.draw()
            if self._reacting is not None:
                self._timing_bar.draw(self._text("combat.timing.caption"))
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
            self._tabs.active = GROUPS.index("movement")
            self._form = None

    def _handle_turn(self, action: Action) -> None:
        battle = self.battle
        if action.name in TAB_KEYS:
            self._tabs.active = TAB_KEYS.index(action.name)
            self._form = None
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
        if action.name in ("swap_aspects", "split"):
            self._tune(action.name)
            return
        if action.name == "confirm" and action.pos is not None:
            for (x, y, w, h), what in self._tune_rects:
                if x <= action.pos[0] < x + w and y <= action.pos[1] < y + h:
                    self._tune(what)
                    return
        if choice is not None and choice.order.method and self._slider.handle(action):
            return
        if self._tabs.handle(action) is not None:
            self._form = None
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
            self._tabs.active = GROUPS.index("combat")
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
        if fighter.standing and (fighter.actions > 0 or walking or self._extra_left(fighter)):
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

    def _choices_for(self, fighter: Fighter, group: str) -> list[Choice]:
        book, text = self.battle.book, self._text
        found: list[Choice] = []
        for action in (a for a in book.actions.values() if a.group == group):
            name = text(action.name_key)
            match action.kind:
                case "attack":
                    weapon = book.weapons[self.battle.wielded(fighter.id).id]
                    if action.attack in weapon.attacks:
                        order = Order(action.id)
                        found.append(Choice(action.id, name, order, "area", weapon.area))
                case "swap_weapon":
                    for index, stock in enumerate(fighter.bag):
                        item = book.items[stock.item]
                        if stock.bar is not None and (item.weapon or item.slot == "shield"):
                            label = text("combat.swap").format(weapon=text(item.name_key))
                            order = Order(action.id, item=index)
                            found.append(Choice(f"swap.{index}", label, order, "none"))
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
                case "use_item" | "throw" | "trap":
                    found += self._item_choices(fighter, action.id, action.kind, name)
                case "defend" | "push" | "talk" | "steal":
                    found.append(Choice(action.id, name, Order(action.id), "fighter"))
                case _:
                    found.append(Choice(action.id, name, Order(action.id), "none"))
        if group == "movement" and set(fighter.spot) & self.battle.grid.exits:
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
        if choice.key != self._tuned_for:
            self._tuned_for, self._pair_index, self._split = choice.key, 0, 0
        order = self._aimed(choice)
        if order is None:
            return None
        if self._pair_index:
            pairs = self._pairs(order)
            if len(pairs) > 1:
                order = replace(order, aspects=pairs[self._pair_index % len(pairs)])
        return replace(order, split=SPLITS[self._split])

    def _aimed(self, choice: Choice) -> Order | None:
        actor = self.battle.fighters[self.chosen or ""]
        order = choice.order
        if order.action == "cast":
            order = replace(order, power=self._slider.value)
        point = self._hover
        match choice.aim:
            case "none":
                return order
            case "square" | "area":
                if point is None:
                    return None
                side = actor.side_len if choice.aim == "square" else choice.area
                return replace(order, target=corner_at(self._focus, point, side))
            case "fighter":
                target = self._fighter_at(point) if point is not None else None
                if target is None and order.action in ("defend", "use_item"):
                    target = actor.id
                return None if target is None else replace(order, target=target)
            case "open":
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
        """Q troca o par; F, a divisão do Poder. Só quando há o que trocar."""
        choice = self._focused()
        order = self._order(choice) if choice is not None else None
        if order is None:
            return
        if what == "swap_aspects" and len(self._pairs(order)) > 1:
            self._pair_index += 1
        elif what == "split" and self._split_matters(order):
            self._split = (self._split + 1) % len(SPLITS)

    def _fighter_at(self, point: Point) -> str | None:
        square = corner_at(self._focus, point, 1)
        for fighter in self.battle.fighters.values():
            if fighter.standing and square in fighter.spot:
                return fighter.id
        return None

    def _point(self, pos: tuple[int, int]) -> None:
        """O cursor: mira no mapa, ou mostra as Condições sob uma barra de Limite."""
        self._tooltip.hide()
        for fighter_id, bar in self._bars.items():
            index = bar.hit(pos)
            if index is not None:
                self._tooltip.show(self._conditions_text(fighter_id, LIMITS[index]), pos)
                return
        if not self._over_ui(pos):
            self._hover = self._camera.to_map(pos)

    def _over_ui(self, pos: tuple[int, int]) -> bool:
        return any(x <= pos[0] < x + w and y <= pos[1] < y + h for x, y, w, h in self._ui)

    # --- Reação ---------------------------------------------------------------------

    def _show_reaction(self) -> None:
        battle, text = self.battle, self._text
        pending = battle.pending
        if pending is None:
            return
        rows = [row for row in battle.reaction_rows() if row.hand != "left"]
        options = [
            ReactionOption(
                row.kind,
                f"{n} {text(f'combat.reaction.{row.kind}')}",
                self._row_detail(row),
            )
            for n, row in enumerate(rows, start=1)
        ]
        kinds = [row.kind for row in rows]
        wanted = self._last_reaction if self._last_reaction in kinds else battle.suggest().kind
        title = text("combat.reaction.title").format(
            name=self._names.get(pending.target, pending.target),
            attacker=self._names.get(pending.attacker, pending.attacker),
            threat=pending.threat,
        )
        mode = text(f"combat.timing.{TIMING_MODES[self._timing_mode]}")
        footer = text("combat.timing.mode").format(mode=mode)
        self._reaction.show(title, options, footer, kinds.index(wanted))
        self._panel_shown = True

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
        if not self._panel_shown:
            return
        key = self._reaction.handle(action)
        pending = self.battle.pending
        if key is None or pending is None:
            return
        kind = next(k for k in pending.options if k == key)
        self._last_reaction = kind
        rolls = not (kind == "resist" and "block" in pending.options)
        mode = TIMING_MODES[self._timing_mode]
        if not rolls:
            self._respond(kind, None)
        elif mode == "off":
            self._respond(kind, "off")
        else:
            spec = self._timing_modes[mode]
            self._timing_bar.start(spec["seconds"], spec["band"], spec["center"])
            self._reacting = kind

    def _respond(self, kind: ReactionKind, timing: Timing | None) -> None:
        battle = self.battle
        if timing in GRADES:
            grade = self._text(f"combat.timing.{timing}")
            bonus = battle.book.rules.timing[timing]
            self._say(self._text("combat.timing.result").format(grade=grade, bonus=f"{bonus:+d}"))
        self._reacting = None
        self._panel_shown = False
        battle.respond(Reply(kind, timing))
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
        trap = theme.color(colors["trap"])
        for placed in battle.traps:
            if placed.side != "party":
                continue
            for floor in {s[0] for s in placed.squares}:
                cells = [(s[1], s[2]) for s in placed.squares if s[0] == floor]
                found.append((floor, self._grid.fill(cells, trap, colors["trap_alpha"])))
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
            side = actor.side_len if choice.aim == "square" else choice.area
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

    def _draw_actions(self, canvas: Canvas) -> None:
        battle, fighter = self.battle, self.battle.fighters[self.chosen or ""]
        group = GROUPS[self._tabs.active]
        key = (
            fighter.id,
            group,
            self._form,
            tuple(s.place for s in fighter.bag),
            fighter.actions,
            fighter.moving,
            len(battle.log),
        )
        sizes = self._sizes
        if key != self._menu_key:
            focus = (
                self._menu.focus if self._menu is not None and key[:3] == self._menu_key[:3] else 0
            )
            self._menu_key = key
            self._choices = self._choices_for(fighter, group)
            items = [MenuItem(c.key, c.text, self._unavailable(fighter, c)) for c in self._choices]
            if not items:
                items = [MenuItem("", self._text("combat.nothing"), "")]
            lines = len(items) + 1
            top = self._size[1] - MARGIN - sizes["tabs_height"] - lines * sizes["menu_line"]
            self._menu = MenuList(
                self._context.theme,
                items,
                x=MARGIN + PADDING,
                y=top - PADDING,
                width=sizes["actions_width"] - 2 * PADDING,
                line_height=sizes["menu_line"],
            )
            self._menu.focus = min(focus, len(items) - 1)
        menu = self._menu
        if menu is None:
            return
        top = menu.item_rect(0)[1] - PADDING
        area: Area = (MARGIN, top, sizes["actions_width"], self._size[1] - MARGIN - top)
        choice = self._focused()
        if choice is not None and choice.order.method:
            area = self._draw_slider(fighter, choice, area)
        self._panel.draw(canvas, area)
        self._ui.append(area)
        menu.draw()
        self._tabs.draw()
        if choice is not None and choice.order.method:
            self._slider.draw(self._slider_caption(fighter))

    def _draw_slider(self, fighter: Fighter, choice: Choice, area: Area) -> Area:
        """Põe o controle de Poder em cima do menu e devolve o painel crescido."""
        cap = self.battle.cast_cap(fighter.id, choice.order.form or "")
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
        if self.battle.active != fighter.id:
            return None
        walking = fighter.moving and fighter.move_left > 0
        if fighter.actions > 0 or (choice.order.action == "move" and walking):
            return None
        if choice.order.method and not fighter.extra_used:
            form = self.battle.book.forms[choice.order.form or ""]
            if form.methods[choice.order.method or "en"].extra_action:
                return None
        return self._text("combat.no_actions")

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
        y = self._size[1] - MARGIN - height - 2 * PADDING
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
        winner = self.battle.winner or "fled"
        self._result.set(self._text(f"combat.result.{winner}"))
        width = max(self._result.size[0], self._hint.size[0]) + 2 * PADDING
        height = self._result.size[1] + LINE_GAP + self._hint.size[1] + 2 * PADDING
        x = (self._size[0] - width) / 2
        y = (self._size[1] - height) / 2
        self._panel.draw(canvas, (x, y, width, height))
        self._result.draw(x + (width - self._result.size[0]) / 2, y + PADDING)
        hint_y = y + PADDING + self._result.size[1] + LINE_GAP
        self._hint.draw(x + (width - self._hint.size[0]) / 2, hint_y)

    # --- Apoio ----------------------------------------------------------------------

    def _show_dice(self, faces: Sequence[int], line: str) -> None:
        """Os dois maiores contam; o chefe rola três."""
        kept = sorted(range(len(faces)), key=lambda i: faces[i])[-2:]
        self._tray.show(faces, kept, line)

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
