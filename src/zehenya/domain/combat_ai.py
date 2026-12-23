"""A IA do combate (docs/09, "IA dos inimigos").

Joga com as mesmas regras de todos: mede a prévia das ações em até 24 posições e escolhe
a melhor, sorteando entre as quase iguais. O comportamento de cada um vem de
`data/behaviors/`: em quem mirar e quando fugir. Quem não alcança ninguém se aproxima
pelos lugares que os inimigos não veem.

`act` faz uma coisa por vez (uma ordem, fugir ou fechar o turno), para a tela mostrar
cada passo. `play_turn` e `run` são para o simulador e os testes.
"""

import contextlib
import math
from collections.abc import Iterator
from dataclasses import dataclass

from zehenya.domain.combat import Battle, CombatError, Fighter, Order, Side
from zehenya.domain.combat_rules import BehaviorDef
from zehenya.domain.conditions import limit_bar
from zehenya.domain.grid import Square, distance, footprint
from zehenya.domain.labels import LimitName
from zehenya.domain.rng import Rng

# Quantas posições a IA mede antes de andar (docs/09).
POSITIONS = 24
# Entre as opções com ao menos esta parte da melhor nota, uma é sorteada.
NEAR_BEST = 0.85
# Quanto vale, na nota, cada Nível que cairia num aliado.
FRIENDLY_FIRE = 1.5
# A magia custa o Espírito: cada ponto pago tira isto da nota.
MANA_WEIGHT = 0.5
DEFAULT = BehaviorDef(id="default", target="best")


@dataclass(frozen=True)
class Choice:
    order: Order
    score: float


def choose_fighter(battle: Battle) -> str | None:
    """Quem do lado da vez age agora: primeiro quem está mais perto de alcançar alguém."""
    ids = battle.choosable()
    if not ids:
        return None
    return min(ids, key=lambda i: (_gap_to_strike(battle, battle.fighters[i]), i))


def act(battle: Battle, rng: Rng) -> None:
    """Uma decisão do lutador ativo: uma ordem, fugir ou fechar o turno."""
    if battle.active is None or battle.pending:
        return
    actor = battle.fighters[battle.active]
    behavior = battle.book.behaviors.get(actor.behavior, DEFAULT)
    if battle.lair_label(actor.id) is not None:
        with contextlib.suppress(CombatError):
            battle.lair(actor.id, _lair_target(battle, actor))
        return
    held = battle.held(actor.id)
    can_move = not held and (
        actor.actions > 0 or actor.free_move or (actor.moving and actor.move_left > 0)
    )
    if _fleeing(battle, actor, behavior):
        if held and _break_free(battle, actor):
            return
        if set(actor.spot) & battle.grid.exits:
            battle.flee()
            return
        escape = _escape(battle, actor) if can_move and not actor.moving else None
        if escape is not None:
            battle.perform(Order("move", escape))
            return
        battle.end_turn()
        return
    if actor.actions > 0:
        here = _best_here(battle, actor, behavior)
        if here is not None:
            _pick_and_do(battle, rng, here)
            return
    if held and _break_free(battle, actor):
        return
    if can_move and not actor.moving:
        spot = _best_spot(battle, actor, behavior)
        if spot is not None and spot != actor.square:
            battle.perform(Order("move", spot))
            return
    if actor.actions > 0 and _worth_defending(battle, actor):
        battle.perform(Order("defend", actor.id))
        return
    battle.end_turn()


def _lair_target(battle: Battle, boss: Fighter) -> Square | str | None:
    """Onde o Covil põe o Rótulo: a área que pega mais inimigos, ou o inimigo mais perto."""
    label = battle.lair_label(boss.id)
    enemies = [e for e in battle.enemies(boss) if e.joined]
    if label is None or not enemies:
        return None
    if label.effect == "condition":
        floor_squares = battle.book.rules.floor_squares
        return min(
            enemies,
            key=lambda e: (
                distance(boss.square, boss.side_len, e.square, e.side_len, floor_squares),
                e.id,
            ),
        ).id
    if label.effect not in ("zone", "trap"):
        return None
    best: tuple[int, Square] | None = None
    for enemy in enemies:
        floor, column, row = enemy.square
        for dc in range(-label.area + 1, enemy.side_len):
            for dr in range(-label.area + 1, enemy.side_len):
                corner = (floor, column + dc, row + dr)
                squares = footprint(corner, label.area)
                if not all(battle.grid.fits(s, 1) for s in squares):
                    continue
                caught = sum(1 for e in enemies if set(e.spot) & set(squares))
                if best is None or caught > best[0]:
                    best = (caught, corner)
    return best[1] if best is not None else None


def _break_free(battle: Battle, actor: Fighter) -> bool:
    """Preso e sem ataque daqui: gasta a ação para se soltar, se ainda tem uma."""
    if actor.actions <= 0:
        return False
    action = next((a for a in battle.book.actions.values() if a.kind == "break_free"), None)
    if action is None:
        return False
    battle.perform(Order(action.id))
    return True


def _worth_defending(battle: Battle, actor: Fighter) -> bool:
    """Preparar defesa de novo não soma: fica o maior `Protegido`."""
    defend = battle.book.actions.get("defend")
    if defend is None:
        return False
    return all(c.definition != defend.condition for c in actor.conditions)


def play_turn(battle: Battle, rng: Rng, fighter_id: str) -> None:
    """O turno inteiro de um lutador da IA. Para se um personagem do jogador precisar reagir."""
    battle.begin(fighter_id)
    while battle.active == fighter_id and not battle.pending and not battle.winner:
        act(battle, rng)


def run(battle: Battle, rng: Rng, max_rounds: int = 30) -> None:
    """Joga a luta inteira, com a IA nos dois lados: o simulador usa."""
    last: Side | None = None
    while battle.winner is None and battle.round <= max_rounds:
        if battle.pending:
            battle.respond(battle.suggest())
            continue
        last = step(battle, rng, last)
        if last is None:
            break


def step(battle: Battle, rng: Rng, last: Side | None) -> Side | None:
    """Um passo da IA: uma decisão do lutador ativo, a Ação Lendária ou o começo de um
    turno. `last`: o lado do último turno começado; volta o novo, ou None se ninguém pode
    agir. A tela chama um passo por vez e espera a animação entre eles."""
    if battle.active is not None:
        act(battle, rng)
        return last
    if last == "party" and (boss := legendary_ready(battle)) is not None:
        battle.legendary(boss)
        return "foes"
    fighter_id = choose_fighter(battle)
    if fighter_id is None:
        return None
    battle.begin(fighter_id)
    return battle.fighters[fighter_id].side


# --- Opções -------------------------------------------------------------------------


def _best_here(battle: Battle, actor: Fighter, behavior: BehaviorDef) -> list[Choice] | None:
    choices = [c for c in _options(battle, actor, behavior) if c.score > 0]
    return choices or None


def _pick_and_do(battle: Battle, rng: Rng, choices: list[Choice]) -> None:
    best = max(c.score for c in choices)
    close = sorted((c for c in choices if c.score >= best * NEAR_BEST), key=lambda c: -c.score)
    (face,) = rng.roll(1, len(close))
    battle.perform(close[face - 1].order)


def _options(battle: Battle, actor: Fighter, behavior: BehaviorDef) -> Iterator[Choice]:
    """Os ataques e as magias à distância contra os alvos que o comportamento aceita."""
    targets = _targets(battle, actor, behavior)
    weapon = battle.book.weapons[battle.wielded(actor.id).id]
    attacks = [
        a for a in battle.book.actions.values() if a.kind == "attack" and a.attack in weapon.attacks
    ]
    for target in targets:
        corner = _corner(actor, target, weapon.area)
        for action in attacks:
            order = Order(action.id, corner)
            score = _score(battle, actor, order)
            if score is not None:
                yield Choice(order, score)
        yield from _spells(battle, actor, target)


def _spells(battle: Battle, actor: Fighter, target: Fighter) -> Iterator[Choice]:
    spirit = actor.limits["spirit"] - _used(battle, actor, "spirit")
    for form_id in sorted(actor.forms):
        form = battle.book.forms[form_id]
        method = form.methods.get("po")
        if method is None or not method.split:
            continue
        cap = actor.schools.get(form.school, 0)
        power = min(cap, spirit - 2)
        if power < 1:
            continue
        order = Order(
            "cast", _corner(actor, target, method.area), form=form_id, method="po", power=power
        )
        score = _score(battle, actor, order)
        if score is not None:
            yield Choice(order, score - MANA_WEIGHT * power)


def _score(battle: Battle, actor: Fighter, order: Order) -> float | None:
    """A média do que fica nos inimigos, menos o que cairia nos aliados e em quem está
    de fora, que entraria na luta contra quem o atingiu."""
    try:
        previews = battle.preview(order, actor.id)
    except CombatError:
        return None
    score = 0.0
    for preview in previews:
        other = battle.fighters[preview.target]
        enemy = other.joined and other.side != actor.side
        weight = 1.0 if enemy else -FRIENDLY_FIRE
        score += weight * preview.expected
    return score


# --- Posições -----------------------------------------------------------------------


def _best_spot(battle: Battle, actor: Fighter, behavior: BehaviorDef) -> Square | None:
    """Para onde andar: o lugar de onde o melhor ataque rende mais; sem nenhum, chegar
    mais perto do alvo pelos lugares que os inimigos não veem."""
    reach = battle.reach(actor.id)
    targets = _targets(battle, actor, behavior)
    if not reach or not targets:
        return None
    floor_squares = battle.book.rules.floor_squares
    side = actor.side_len

    def gap(square: Square) -> int:
        return min(distance(square, side, t.square, t.side_len, floor_squares) for t in targets)

    candidates = sorted(reach, key=lambda s: (gap(s), reach[s], s))[:POSITIONS]
    if actor.actions >= 2 or actor.free_move:
        best: tuple[float, Square] | None = None
        for square in candidates:
            with battle.placed(actor.id, square):
                scores = [c.score for c in _options(battle, actor, behavior)]
            top = max(scores, default=0.0)
            if top > 0 and (best is None or top > best[0]):
                best = (top, square)
        if best is not None:
            return best[1]
    enemies = battle.enemies(actor)

    def approach(square: Square) -> tuple[int, int, int, Square]:
        seen = sum(1 for e in enemies if _seen_from(battle, e, square, side))
        return gap(square), seen, reach[square], square

    best_square = min(candidates, key=approach)
    return best_square if gap(best_square) < gap(actor.square) else None


def _escape(battle: Battle, actor: Fighter) -> Square | None:
    """Fugir: para a saída mais perto; sem saída, para longe dos inimigos."""
    reach = battle.reach(actor.id)
    exits = battle.grid.exits
    side = actor.side_len
    if exits:
        return min(
            reach,
            key=lambda s: min(math.dist((s[1], s[2]), (e[1], e[2])) for e in exits),
            default=None,
        )
    enemies = battle.enemies(actor)
    floor_squares = battle.book.rules.floor_squares
    return max(
        reach,
        key=lambda s: min(
            (distance(s, side, e.square, e.side_len, floor_squares) for e in enemies),
            default=0,
        ),
        default=None,
    )


# --- Ajudantes ----------------------------------------------------------------------


def _targets(battle: Battle, actor: Fighter, behavior: BehaviorDef) -> list[Fighter]:
    enemies = battle.enemies(actor)
    if behavior.target == "nearest" and enemies:
        floor_squares = battle.book.rules.floor_squares
        nearest = min(
            enemies,
            key=lambda e: (
                distance(actor.square, actor.side_len, e.square, e.side_len, floor_squares),
                e.id,
            ),
        )
        return [nearest]
    return enemies


def _corner(actor: Fighter, target: Fighter, area: int) -> Square:
    """O canto da área que ainda pega o alvo e fica mais perto de quem ataca; no empate, o
    que cobre o meio do alvo. Num alvo grande, o meio pode estar fora do alcance."""
    floor, column, row = target.square
    shift = (target.side_len - area) // 2

    def axis(start: int, own: int) -> int:
        def key(corner: int) -> tuple[int, int]:
            gap = max(corner - (own + actor.side_len - 1), own - (corner + area - 1), 0)
            return gap, abs(corner - (start + shift))

        return min(range(start - area + 1, start + target.side_len), key=key)

    return floor, axis(column, actor.square[1]), axis(row, actor.square[2])


def _fleeing(battle: Battle, actor: Fighter, behavior: BehaviorDef) -> bool:
    if behavior.flee_below is None:
        return False
    left = actor.limits["body"] - _used(battle, actor, "body")
    return left < actor.limits["body"] * behavior.flee_below


def _used(battle: Battle, fighter: Fighter, limit: LimitName) -> int:
    return limit_bar(limit, fighter.limits[limit], fighter.conditions, battle.book.conditions).used


def _gap_to_strike(battle: Battle, fighter: Fighter) -> int:
    weapon = battle.book.weapons[battle.wielded(fighter.id).id]
    floor_squares = battle.book.rules.floor_squares
    gaps = [
        distance(fighter.square, fighter.side_len, e.square, e.side_len, floor_squares)
        for e in battle.enemies(fighter)
    ]
    return min(gaps, default=0) - weapon.range


def _seen_from(battle: Battle, watcher: Fighter, square: Square, side: int) -> bool:
    return any(
        battle.grid.sight(watcher.middle, watcher.square[0], (s[1] + 0.5, s[2] + 0.5), s[0])
        != "blocked"
        for s in footprint(square, side)
    )


def legendary_ready(battle: Battle) -> str | None:
    """O chefe de pé com Ação Lendária guardada, se houver."""
    for fighter in battle.fighters.values():
        if fighter.standing and fighter.boss is not None and fighter.boss.legendary > 0:
            return fighter.id
    return None
