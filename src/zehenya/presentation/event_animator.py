"""EventAnimator: cada evento da luta vira uma animação, em ordem (docs/02, "Como uma ação
acontece"; docs/05, "Movimento dos tokens").

O domínio já resolveu tudo; aqui só se mostra, um passo por vez: o token desliza ao
andar, investe ao golpear, treme ao ser atingido, fica cinza ao cair. Por cima, os
números que sobem (`popups`), os efeitos por tag e as linhas do registro (`lines`),
com o motivo de cada combinação. Enquanto há passos na fila, `busy` é verdadeiro, e a
cena espera para a IA agir de novo.

Os passos andam com `dt`. Quando a fila esvazia, cada token volta ao lugar que o
domínio diz: a tela nunca fica longe da regra.
"""

import ast
import math
from collections import deque
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass, field
from typing import Any, Protocol

from zehenya.domain.combat import Battle, Event, Fighter
from zehenya.domain.combinations import Combination
from zehenya.domain.grid import Square, center
from zehenya.domain.movement import SQUARE
from zehenya.domain.rolls import outcome_of
from zehenya.engine.canvas import Color
from zehenya.engine.effects import EffectPlayer, EffectSpec
from zehenya.engine.tween import ease_out

Point = tuple[float, float]


class DiceShow(Protocol):
    """Mostra os dados e a conta. `every`: todos contam, como os 3d6 da Sorte; senão, os
    dois maiores."""

    def __call__(self, faces: Sequence[int], line: str, every: bool = False) -> None: ...


# Quanto do caminho até o alvo a investida anda antes de voltar.
LUNGE = 0.35
SHAKE = 0.08


@dataclass
class Shown:
    """Como um lutador aparece agora: pode estar no meio de um passo."""

    floor: int
    at: Point
    down: bool = False
    alpha: int = 255
    offset: Point = (0.0, 0.0)


@dataclass
class Popup:
    text: str
    color: str
    floor: int
    at: Point
    time: float = 0.0


@dataclass
class _Step:
    seconds: float
    begin: Callable[[], None] = lambda: None
    tick: Callable[[float], None] = lambda _: None
    time: float = 0.0
    started: bool = False


@dataclass
class _Timing:
    seconds_per_square: float
    lunge_seconds: float
    hit_seconds: float
    popup_seconds: float
    pause_seconds: float
    log_lines: int


@dataclass
class EventAnimator:
    battle: Battle
    texts: Mapping[str, str]
    combinations: Sequence[Combination]
    names: Mapping[str, str]
    effects: EffectPlayer
    specs: Mapping[str, Any]
    timing: Mapping[str, Any]
    dice: DiceShow
    shown: dict[str, Shown] = field(default_factory=dict)
    popups: list[Popup] = field(default_factory=list)
    gone: set[str] = field(default_factory=set)
    _queue: deque[_Step] = field(default_factory=deque)
    _seen: int = 0

    def __post_init__(self) -> None:
        self._time = _Timing(**{k: self.timing[k] for k in _Timing.__dataclass_fields__})
        self.lines: deque[str] = deque(maxlen=self._time.log_lines)
        self._incoming = {c.id: c.incoming for c in self.combinations}
        self._reasons = {c.id: self.texts[c.reason_key] for c in self.combinations}
        self._seen = len(self.battle.log)
        for fighter in self.battle.fighters.values():
            self.shown[fighter.id] = Shown(fighter.square[0], _middle(fighter))

    @property
    def busy(self) -> bool:
        return bool(self._queue)

    def sync(self) -> None:
        """Põe na fila os eventos novos do registro."""
        log = self.battle.log
        for event in log[self._seen :]:
            self._queue.extend(self._steps(event))
        self._seen = len(log)

    def say(self, line: str) -> None:
        self.lines.append(line)

    def update(self, dt: float) -> None:
        for popup in self.popups:
            popup.time += dt
        self.popups = [p for p in self.popups if p.time < self._time.popup_seconds]
        self.effects.update(dt)
        left = dt
        while self._queue and left >= 0:
            step = self._queue[0]
            if not step.started:
                step.started = True
                step.begin()
            used = min(step.seconds - step.time, left)
            step.time += used
            left -= used
            step.tick(min(step.time / step.seconds, 1.0) if step.seconds else 1.0)
            if step.time < step.seconds:
                break
            self._queue.popleft()
            if left <= 0:
                break
        if not self._queue:
            self._settle()

    # --- Um evento, um ou mais passos ---------------------------------------------

    def _steps(self, event: Event) -> list[_Step]:
        handler = getattr(self, f"_on_{event.kind}", None)
        return handler(event) if handler else []

    def _on_move(self, event: Event) -> list[_Step]:
        return [self._slide(event.fighter, ast.literal_eval(event.detail))]

    _on_push = _on_move

    def _on_roll(self, event: Event) -> list[_Step]:
        parts = event.detail.split(":")
        actor = event.fighter
        steps = []
        if parts[0] in self.battle.fighters and parts[0] != actor:
            steps.append(self._lunge(actor, parts[0]))
        total = next((int(p) for p in parts if p.lstrip("-").isdigit()), None)
        if event.dice and total is not None:
            kept = sorted(event.dice)[-2:]
            power = total - sum(kept)
            outcome = self.texts[f"outcome.{outcome_of(total)}"]
            line = self.texts["combat.dice"].format(
                dice=" + ".join(map(str, kept)), power=f"{power:+d}", total=total, outcome=outcome
            )
            dice = event.dice
            steps.insert(0, _Step(0, begin=lambda: self.dice(dice, line)))
        return steps

    def _on_reaction(self, event: Event) -> list[_Step]:
        kind = self.texts[f"combat.reaction.{event.detail}"]
        text = self.texts["combat.popup.reaction"].format(kind=kind, value=event.value)
        dice = event.dice

        def begin() -> None:
            self._popup(event.fighter, text, "parchment_50")
            if dice:
                self.dice(dice, text)

        return [_Step(self._time.pause_seconds, begin=begin)]

    def _on_condition(self, event: Event) -> list[_Step]:
        definition = self.battle.book.conditions[event.detail]
        name = self.texts[definition.name_key]
        positive = definition.positive
        key = "combat.popup.gain" if positive else "combat.popup.loss"
        text = self.texts[key].format(value=event.value, name=name)
        fighter = event.fighter

        def begin() -> None:
            self._popup(fighter, text, "moss" if positive else "seal_light")
            if not positive:
                shown = self.shown[fighter]
                self.effects.play(self._spec("hit"), shown.floor, shown.at)

        def tick(t: float) -> None:
            amount = 0.0 if positive else math.sin(t * 40) * SHAKE * (1 - t)
            self.shown[fighter].offset = (amount, 0.0)

        return [_Step(self._time.hit_seconds, begin=begin, tick=tick)]

    def _on_combination(self, event: Event) -> list[_Step]:
        tag = self._incoming.get(event.detail, "")
        floor, at = self._where(event.fighter)
        reason = self._reasons.get(event.detail, "")

        def begin() -> None:
            self.effects.play(self._spec(tag), floor, at)
            self.say(f"! {reason}")

        return [_Step(self._time.pause_seconds, begin=begin)]

    def _on_fall(self, event: Event) -> list[_Step]:
        name = self.names.get(event.fighter, event.fighter)
        text = self.texts["combat.log.fall"].format(name=name, threat=event.value)
        fighter = event.fighter
        landing: Square = ast.literal_eval(event.detail)

        def fade(t: float) -> None:
            self.shown[fighter].alpha = round(255 * (1 - t))

        def land() -> None:
            self.say(text)
            shown = self.shown[fighter]
            shown.floor = landing[0]
            shown.at = center_of(landing, self.battle.fighters[fighter].side_len)

        def appear(t: float) -> None:
            self.shown[fighter].alpha = round(255 * t)

        return [
            _Step(self._time.hit_seconds, tick=fade),
            _Step(self._time.hit_seconds, begin=land, tick=appear),
        ]

    def _on_down(self, event: Event) -> list[_Step]:
        name = self.names.get(event.fighter, event.fighter)

        def begin() -> None:
            self.shown[event.fighter].down = True
            self.say(self.texts["combat.log.down"].format(name=name))

        return [_Step(self._time.pause_seconds, begin=begin)]

    def _on_fled(self, event: Event) -> list[_Step]:
        name = self.names.get(event.fighter, event.fighter)

        def tick(t: float) -> None:
            self.shown[event.fighter].alpha = round(255 * (1 - t))

        return [_Step(self._time.hit_seconds, lambda: self._log("fled", name=name), tick)]

    def _on_phase(self, event: Event) -> list[_Step]:
        """A Fase nova e o que conta para ela (docs/09, "Chefes")."""
        name = self.names.get(event.fighter, event.fighter)
        state = self.battle.fighters[event.fighter].boss
        text = self.texts[state.phases[event.value].text_key] if state else ""

        def begin() -> None:
            self._log("phase", name=name, phase=event.value + 1)
            if text:
                self.say(text)

        return [_Step(self._time.pause_seconds, begin)]

    def _on_lair(self, event: Event) -> list[_Step]:
        name = self.names.get(event.fighter, event.fighter)
        state = self.battle.fighters[event.fighter].boss
        label = next(lab for lab in state.lair if lab.id == event.detail) if state else None
        if label is None:
            return []
        values = {"name": name, "label": self.texts[label.name_key], "level": event.value}
        text = self.texts[label.text_key]

        def begin() -> None:
            self._log("lair", **values)
            self.say(text)

        return [_Step(self._time.pause_seconds, begin)]

    def _on_wear(self, event: Event) -> list[_Step]:
        values = self._trait(event) | {"value": event.value}
        return [_Step(0, lambda: self._log("wear", **values))]

    def _on_broken(self, event: Event) -> list[_Step]:
        values = self._trait(event)

        def begin() -> None:
            self._log("broken", **values)
            self._popup(event.fighter, values["trait"], "seal_light")

        return [_Step(self._time.pause_seconds, begin)]

    def _on_weakness(self, event: Event) -> list[_Step]:
        """O Defeito escondido descoberto: o nome no token e o que ele quer dizer."""
        state = self.battle.fighters[event.fighter].boss
        flaw = next(f for f in state.flaws if f.id == event.detail) if state else None
        if flaw is None:
            return []
        name, text = self.texts[flaw.name_key], self.texts[flaw.text_key]

        def begin() -> None:
            self._log("weakness", flaw=name)
            self.say(text)
            self._popup(event.fighter, name, "gold_300")

        return [_Step(2 * self._time.pause_seconds, begin)]

    def _trait(self, event: Event) -> dict[str, str]:
        state = self.battle.fighters[event.fighter].boss
        trait = next(t for t in state.traits if t.id == event.detail) if state else None
        name = self.names.get(event.fighter, event.fighter)
        return {"name": name, "trait": self.texts[trait.name_key] if trait else event.detail}

    def _on_drain(self, event: Event) -> list[_Step]:
        text = self.texts["combat.popup.drain"].format(value=event.value)
        return [_Step(0, lambda: self._popup(event.fighter, text, "ink"))]

    def _on_backfire(self, event: Event) -> list[_Step]:
        name = self.names.get(event.fighter, event.fighter)
        return [_Step(self._time.pause_seconds, lambda: self._log("backfire", name=name))]

    def _on_ignite(self, event: Event) -> list[_Step]:
        floor, at = self._where(event.fighter)
        kind = self.battle.pieces[event.fighter].kind

        def begin() -> None:
            self.effects.play(self._spec("ignite"), floor, at)
            self._log(f"ignite_{kind}")

        return [_Step(self._time.pause_seconds, begin=begin)]

    def _on_burnt(self, event: Event) -> list[_Step]:
        return [_Step(0, lambda: self._log("burnt"))]

    def _on_burst(self, event: Event) -> list[_Step]:
        floor, at = self._where(event.fighter)

        def begin() -> None:
            self.gone.add(event.fighter)
            self.effects.play(self._spec("burst"), floor, at)
            self._log("burst", threat=event.value)

        return [_Step(self._time.hit_seconds * 2, begin=begin)]

    def _on_jump(self, event: Event) -> list[_Step]:
        origin, target = self.shown[event.detail], self.shown[event.fighter]
        name = self.names.get(event.fighter, event.fighter)

        def begin() -> None:
            self.effects.play(self._spec("jump"), origin.floor, origin.at, target.at)
            self._log("jump", name=name, power=event.value)

        return [_Step(self._time.pause_seconds, begin=begin)]

    def _on_join(self, event: Event) -> list[_Step]:
        name = self.names.get(event.fighter, event.fighter)
        side = self.texts[f"combat.side.{event.detail}"]
        return [_Step(self._time.pause_seconds, lambda: self._log("join", name=name, side=side))]

    def _on_treat(self, event: Event) -> list[_Step]:
        name = self.names.get(event.fighter, event.fighter)
        condition = self.texts[self.battle.book.conditions[event.detail].name_key]
        text = self.texts["combat.popup.loss"].format(value=event.value, name=condition)

        def begin() -> None:
            self._popup(event.fighter, text, "moss")
            self._log("treat", name=name, value=event.value, condition=condition)

        return [_Step(self._time.pause_seconds, begin=begin)]

    def _on_trap(self, event: Event) -> list[_Step]:
        name = self.names.get(event.fighter, event.fighter)
        return [
            _Step(self._time.pause_seconds, lambda: self._log("trap", name=name, power=event.value))
        ]

    def _on_spring(self, event: Event) -> list[_Step]:
        name = self.names.get(event.fighter, event.fighter)
        return [
            _Step(
                self._time.pause_seconds, lambda: self._log("spring", name=name, threat=event.value)
            )
        ]

    def _on_steal(self, event: Event) -> list[_Step]:
        name = self.names.get(event.fighter, event.fighter)
        return [
            _Step(
                self._time.pause_seconds, lambda: self._log("steal", name=name, silver=event.value)
            )
        ]

    def _on_counter(self, event: Event) -> list[_Step]:
        name = self.names.get(event.fighter, event.fighter)
        target = self.names.get(event.detail, event.detail)
        return [
            self._lunge(event.fighter, event.detail),
            _Step(0, lambda: self._log("counter", name=name, target=target, value=event.value)),
        ]

    def _on_reroll(self, event: Event) -> list[_Step]:
        name = self.names.get(event.fighter, event.fighter)
        values = {"name": name, "old": event.detail, "face": event.value}
        return [_Step(self._time.pause_seconds, lambda: self._log("reroll", **values))]

    def _on_surprise(self, event: Event) -> list[_Step]:
        name = self.names.get(event.fighter, event.fighter)
        return [_Step(self._time.pause_seconds, lambda: self._log("surprise", name=name))]

    def _on_guard(self, event: Event) -> list[_Step]:
        name = self.names.get(event.fighter, event.fighter)
        target = self.names.get(event.detail, event.detail)
        return [_Step(0, lambda: self._log("guard", name=name, target=target))]

    def _on_death(self, event: Event) -> list[_Step]:
        """A Rolagem de Morte, com os três dados da Sorte (docs/06 §15)."""
        name = self.names.get(event.fighter, event.fighter)
        side = "party" if self.battle.fighters[event.fighter].player else "foe"
        fate = self.texts[f"death.{side}.{event.detail}"]
        line = self.texts["combat.log.death"].format(
            name=name, points=f"{event.value:+d}", fate=fate
        )
        dice = event.dice

        def begin() -> None:
            self.dice(dice, line, True)
            self.say(line)

        return [_Step(2 * self._time.pause_seconds, begin=begin)]

    def _on_story_reroll(self, event: Event) -> list[_Step]:
        name = self.names.get(event.fighter, event.fighter)
        return [_Step(self._time.pause_seconds, lambda: self._log("story_reroll", name=name))]

    def _on_story(self, event: Event) -> list[_Step]:
        name = self.names.get(event.fighter, event.fighter)
        label = self.texts[self.battle.book.story_labels[event.detail].name_key]
        values = {"name": name, "label": label, "level": event.value}
        return [_Step(self._time.pause_seconds, lambda: self._log("story", **values))]

    # --- Peças dos passos -----------------------------------------------------------

    def _slide(self, fighter_id: str, square: Square) -> _Step:
        shown = self.shown[fighter_id]
        start: list[Point] = []
        end = center_of(square, self.battle.fighters[fighter_id].side_len)

        def begin() -> None:
            start.append(shown.at)
            shown.floor = square[0]

        def tick(t: float) -> None:
            (ax, ay), k = start[0], ease_out(t)
            shown.at = (ax + (end[0] - ax) * k, ay + (end[1] - ay) * k)

        squares = max(math.dist(shown.at, end) / SQUARE, 1.0)
        return _Step(squares * self._time.seconds_per_square, begin, tick)

    def _lunge(self, actor_id: str, target_id: str) -> _Step:
        shown, target = self.shown[actor_id], self.shown[target_id]
        home: list[Point] = []

        def begin() -> None:
            home.append(shown.at)

        def tick(t: float) -> None:
            (ax, ay), (bx, by) = home[0], target.at
            k = LUNGE * math.sin(math.pi * t)
            shown.at = (ax + (bx - ax) * k, ay + (by - ay) * k)

        return _Step(self._time.lunge_seconds, begin, tick)

    def _popup(self, fighter_id: str, text: str, color: str) -> None:
        shown = self.shown[fighter_id]
        self.popups.append(Popup(text, color, shown.floor, shown.at))

    def _log(self, key: str, **values: object) -> None:
        self.say(self.texts[f"combat.log.{key}"].format(**values))

    def _where(self, thing: str) -> tuple[int, Point]:
        """Onde fica um lutador, uma zona ou um objeto, em metros."""
        if thing in self.shown:
            return self.shown[thing].floor, self.shown[thing].at
        squares = sorted(self.battle.pieces[thing].squares)
        xs = [(s[1] + 0.5) * SQUARE for s in squares]
        ys = [(s[2] + 0.5) * SQUARE for s in squares]
        return squares[0][0], (sum(xs) / len(xs), sum(ys) / len(ys))

    def _spec(self, key: str) -> EffectSpec:
        spec = self.specs.get(key) or self.specs["tags"].get(key) or self.specs["default"]
        return EffectSpec(
            spec["image"], _rgb(spec["color"]), spec["seconds"], spec["size"], spec.get("grow", 1.6)
        )

    def _settle(self) -> None:
        for fighter in self.battle.fighters.values():
            shown = self.shown.setdefault(fighter.id, Shown(fighter.square[0], _middle(fighter)))
            shown.floor, shown.at, shown.offset = fighter.square[0], _middle(fighter), (0.0, 0.0)
            shown.down = fighter.out == "down"
            shown.alpha = 0 if fighter.out == "fled" else 255
        self.gone |= self.battle.gone


def center_of(square: Square, side: int) -> Point:
    """O centro de um espaço da grade, em metros."""
    x, y = center(square, side)
    return x * SQUARE, y * SQUARE


def _middle(fighter: Fighter) -> Point:
    return center_of(fighter.square, fighter.side_len)


def _rgb(value: str) -> Color:
    return int(value[1:3], 16), int(value[3:5], 16), int(value[5:7], 16)
