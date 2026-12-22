"""Rolagem de Morte, Cicatriz e Herança, por cima do mapa, depois da luta (docs/04;
docs/06 §15).

A luta já rolou a Morte de quem chegou a 0 (`Fall`); aqui, um por vez, aparecem os 3d6 e
o que deram, e o jogador escolhe:

- **Quase Morte**: uma de duas Cicatrizes sorteadas;
- **Por um fio**: uma de duas Cicatrizes graves, ou aposentar (sai do grupo);
- **Morte**: só o adeus; quem tinha Laço fica de Luto.

Se o protagonista (o primeiro do grupo) morreu, a história passa ao próximo, que escolhe
a Herança de dois pares sorteados. No fim: ninguém sobrou, volta ao último save; todos
caídos, o grupo acorda na entrada do mapa (o assentamento, os períodos e a Influência
chegam na Fase 3); alguém saiu, o mapa abre de novo com quem ficou.
"""

from collections import deque
from collections.abc import Sequence
from typing import Literal

from zehenya.content.loader import death_rules
from zehenya.domain.characters import Character
from zehenya.domain.death import (
    Fall,
    Heritage,
    ScarDef,
    heritages,
    inherit,
    leave,
    scar_options,
    take_scar,
)
from zehenya.domain.evolution import EvolutionRules
from zehenya.domain.rolls import luck_value
from zehenya.engine.canvas import Canvas
from zehenya.engine.input import Action
from zehenya.presentation.context import GameContext
from zehenya.ui.dice_tray import DiceTray
from zehenya.ui.label import Label
from zehenya.ui.menu_list import MenuItem, MenuList
from zehenya.ui.panel import Panel

PADDING = 48
LINE_GAP = 16
# Os dados ficam à vista até a próxima escolha.
FOREVER = 1e9

Stage = Literal["fall", "heritage", "end"]


class DeathRollScene:
    def __init__(
        self, context: GameContext, falls: Sequence[Fall], defeated: bool, map_id: str
    ) -> None:
        """`defeated`: a luta foi perdida, e quem ficou vivo acorda na entrada do mapa."""
        self._context = context
        content, theme = context.content, context.theme
        self._rules = death_rules(content)
        evolution = EvolutionRules.model_validate(content.document("rules/evolution"))
        self._max_points = evolution.max_story_points
        self._rng = context.rng("death")
        self._defeated = defeated
        self._map_id = map_id
        self._party = list(context.state.party)
        self._before = [member.id for member in self._party]
        self._lost: Character | None = None
        self._queue = deque(falls)
        self._fall: Fall | None = None
        self._scars: tuple[ScarDef, ...] = ()
        self._pairs: tuple[Heritage, ...] = ()
        self._stage: Stage = "fall"
        layout = content.document("ui/menus")
        frame = layout["panel"]
        self._panel = Panel(theme.assets.image(frame["image"]), frame["slice"], frame["border"])
        width = layout["death_width"]
        self._width = width
        self._line_height = layout["line_height"]
        screen_w, screen_h = theme.canvas.size
        self._x = (screen_w - width) / 2
        self._screen_h = screen_h
        wrap = int(width - 2 * PADDING)
        self._title = Label(theme, "", color="gold_300")
        self._body = Label(theme, "", role="reading", color="parchment_50", wrap_width=wrap)
        dice_w, dice_h = layout["death_dice"]
        self._dice_bottom = PADDING + dice_h
        self._top = 0.0
        animation = content.document("ui/combat")["animation"]
        self._tray = DiceTray(
            theme,
            self._panel,
            ((screen_w - dice_w) / 2, PADDING, dice_w, dice_h),
            rolling=animation["dice_rolling"],
            shown=FOREVER,
        )
        self._wrap = wrap
        self._menu = MenuList(theme, [], x=0, y=0, width=wrap, line_height=self._line_height)
        self._next()

    # --- Cena -----------------------------------------------------------------------

    def handle(self, action: Action) -> None:
        key = self._menu.handle(action)
        if key is None:
            return
        if key == "continue" and self._stage == "end":
            self._finish()
            return
        self._choose(key)
        self._next()

    def update(self, dt: float) -> None:
        self._tray.update(dt)

    def draw(self, canvas: Canvas) -> None:
        y = self._top
        area = (self._x, y - PADDING, self._width, self._height() + 2 * PADDING)
        self._panel.draw(canvas, area)
        left = self._x + PADDING
        self._title.draw(left, y)
        y += self._title.size[1] + LINE_GAP
        self._body.draw(left, y)
        self._menu.draw()
        self._tray.draw()

    # --- Passos ---------------------------------------------------------------------

    def _next(self) -> None:
        """O próximo que caiu; depois, a Herança, se o protagonista morreu; e o fim."""
        while self._queue:
            fall = self._queue.popleft()
            character = self._member(fall.id)
            if character is not None:
                self._show_fall(fall, character)
                return
        self._fall = None
        heir = self._party[0] if self._party else None
        if self._lost is not None and heir is not None and self._stage != "heritage":
            aspects = self._context.content.aspects
            self._pairs = heritages(self._lost, heir, aspects, self._rules, self._rng)
            if self._pairs:
                self._show_heritage(self._lost, heir)
                return
        self._show_end()

    def _show_fall(self, fall: Fall, character: Character) -> None:
        self._stage, self._fall = "fall", fall
        text, rules = self._text, self._rules
        fate = text(f"death.party.{fall.roll.fate}")
        self._title.set(text("death.title").format(name=character.name, fate=fate))
        values = " ".join(f"{luck_value(face):+d}" for face in fall.roll.dice)
        line = text("death.dice").format(values=values, points=f"{fall.roll.points:+d}", fate=fate)
        self._tray.show(fall.roll.dice, range(len(fall.roll.dice)), line)
        bar = text(f"combat.limit.{fall.limit}")
        scars = self._context.content.scars
        items: list[MenuItem] = []
        if fall.roll.fate == "death":
            body = text("death.death.text").format(name=character.name)
            grief = self._grieving(character)
            if grief:
                body += " " + text("death.mourning").format(names=grief)
            items.append(MenuItem("die", text("death.farewell")))
        else:
            self._scars = scar_options(character, fall.limit, fall.blow, scars, rules, self._rng)
            grave = fall.roll.fate == "thread"
            level = rules.grave_level if grave else rules.scar_level
            body = text(f"death.{fall.roll.fate}.text").format(
                name=character.name, level=level, limit=rules.scar_limit, bar=bar
            )
            prefix = "grave" if grave else "scar"
            items += [
                MenuItem(
                    f"{prefix}.{scar.id}",
                    text("death.scar").format(
                        name=text(scar.name_key), level=level, when=text(scar.text_key)
                    ),
                )
                for scar in self._scars
            ]
            if grave:
                items.append(MenuItem("retire", text("death.retire").format(name=character.name)))
            if not items:
                items.append(MenuItem("unmarked", text("death.no_scar")))
        self._body.set(body)
        self._set_items(items)

    def _show_heritage(self, dead: Character, heir: Character) -> None:
        self._stage = "heritage"
        text, content, rules = self._text, self._context.content, self._rules
        self._title.set(text("death.heritage.title").format(name=heir.name))
        self._body.set(
            text("death.heritage.text").format(
                heir=heir.name,
                dead=dead.name,
                aspect=rules.heritage_aspect_level,
                flaw=rules.heritage_flaw_level,
            )
        )
        flaws = content.every_flaw
        self._set_items(
            [
                MenuItem(
                    f"heritage.{index}",
                    text("death.heritage.item").format(
                        aspect=text(content.aspects[pair.aspect].name_key),
                        flaw=text(flaws[pair.flaw].name_key),
                        aspect_level=rules.heritage_aspect_level,
                        flaw_level=rules.heritage_flaw_level,
                    ),
                )
                for index, pair in enumerate(self._pairs)
            ]
        )

    def _show_end(self) -> None:
        """O fim: diz o que acontece agora, ou volta ao mapa direto se não há o que dizer."""
        self._stage = "end"
        text = self._text
        if not self._party:
            lines = [text("death.end.gone")]
        else:
            lines = []
            if self._party[0].id != self._before[0]:
                lines.append(text("death.end.successor").format(name=self._party[0].name))
            if self._defeated:
                lines.append(text("death.end.woke"))
        if not lines:
            self._finish()
            return
        self._title.set(text("death.end.title"))
        self._body.set(" ".join(lines))
        self._set_items([MenuItem("continue", text("death.continue"))])

    def _choose(self, key: str) -> None:
        fall, rules = self._fall, self._rules
        kind, _, rest = key.partition(".")
        if kind == "heritage":
            heir = self._party[0]
            self._party[0] = inherit(heir, self._pairs[int(rest)], rules)
            return
        if fall is None:
            return
        character = self._member(fall.id)
        if character is None:
            return
        if kind in ("scar", "grave"):
            scar = self._context.content.scars[rest]
            marked = take_scar(character, scar, rules, self._max_points, grave=kind == "grave")
            self._party = [marked if m.id == fall.id else m for m in self._party]
        elif kind in ("die", "retire"):
            dead = kind == "die"
            if dead and character.id == self._before[0]:
                self._lost = character
            self._party = list(leave(self._party, character, rules, dead=dead))

    def _finish(self) -> None:
        """Aplica o que se escolheu e volta ao jogo."""
        context = self._context
        if not self._party:
            latest = context.saves.latest()
            if latest is not None and context.playable(latest):
                context.load(latest)
            else:
                context.scenes.reset("title")
            return
        state = context.state.with_party(self._party)
        if self._defeated:
            state = state.model_copy(update={"location": None})
        context.state = state
        if self._defeated or [m.id for m in self._party] != self._before:
            context.scenes.reset("exploration", context.content.maps[self._map_id])
        else:
            context.scenes.pop()

    # --- Apoio ----------------------------------------------------------------------

    def _member(self, member_id: str) -> Character | None:
        return next((m for m in self._party if m.id == member_id), None)

    def _grieving(self, gone: Character) -> str:
        """Quem fica de Luto, e de que Nível: o Laço positivo com quem morreu."""
        found = []
        for member in self._party:
            level = next((b.level for b in member.bonds if b.id == gone.id), 0)
            if member.id != gone.id and level > 0:
                found.append(f"{member.name} {level}")
        return ", ".join(found)

    def _height(self) -> float:
        return self._title.size[1] + self._body.size[1] + 2 * LINE_GAP + self._menu.height

    def _set_items(self, items: Sequence[MenuItem]) -> None:
        """As opções do passo, embaixo do texto, e o painel no meio da tela, abaixo dos
        dados."""
        rows = (len(items) + 1) * self._line_height
        height = self._title.size[1] + self._body.size[1] + 2 * LINE_GAP + rows
        self._top = max((self._screen_h - height) / 2, self._dice_bottom + 2 * PADDING)
        y = self._top + self._title.size[1] + self._body.size[1] + 2 * LINE_GAP
        self._menu = MenuList(
            self._context.theme,
            items,
            x=self._x + PADDING,
            y=y,
            width=self._wrap,
            line_height=self._line_height,
        )

    def _text(self, key: str) -> str:
        return self._context.text(key)
