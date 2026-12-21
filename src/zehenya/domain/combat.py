"""Combate no domínio: turnos, ações, Reações, magia e chefes (docs/09; docs/06 §1, §4, §14).

A tela (F2-02) dá uma `Order`, e o `Battle` resolve com o `Rng`. **Um lançamento por
ação**: numa área, os dados servem a todos, e cada alvo tem as próprias Vantagens e
reage por si. Quando um personagem do jogador precisa reagir, a ordem para numa
`Pending`: a tela mostra o painel e o teste de tempo, e devolve a escolha em `respond`.
Quem não é do jogador reage sozinho, pela conta da prévia.

A ordem que espera uma Reação é um gerador: ele para no `yield` e continua de onde
estava quando a escolha chega. Assim a regra fica escrita em ordem, de cima a baixo.

**O cenário reage** (docs/06 §1): zonas e objetos com tags (`Scenery`) recebem as tags
das ações que os tocam, pelas mesmas combinações dos lutadores. A grama pega fogo
inteira e passa o fogo às zonas vizinhas uma vez por rodada; o barril explode em volta;
o raio salta de molhado em molhado. Cada um, lutador, zona ou objeto, é atingido no
máximo uma vez por ação.

**Quem está de fora** (`joined` falso, como outro bando no mapa) não age nem conta para
o fim da luta. Atingido, entra contra quem o atingiu, com o bando, e age na rodada
seguinte (docs/09, "IA dos inimigos").
"""

import math
from collections.abc import Callable, Generator, Iterator, Mapping, Sequence
from contextlib import contextmanager
from dataclasses import dataclass, field, replace
from typing import Literal

from zehenya.domain.aspects import Aspect, best_aspects
from zehenya.domain.combat_rules import (
    ActionDef,
    BehaviorDef,
    BossCategory,
    BossesRules,
    CombatProfile,
    CombatRules,
    CreatureDef,
    Phase,
    Timing,
    WeaponDef,
)
from zehenya.domain.combinations import Burst, Combination, JumpTo, Reaction, react
from zehenya.domain.conditions import afflict, end_round, limit_bar, treat
from zehenya.domain.grid import (
    CombatGrid,
    Scenery,
    Square,
    center,
    direction,
    distance,
    footprint,
    side_of,
)
from zehenya.domain.labels import Condition, ConditionDef, LimitName, Situation, TagDef
from zehenya.domain.magic import (
    FormDef,
    MagicRules,
    Method,
    School,
    action_tags,
    cast_power,
    inflictions,
    max_power,
    resolve_cast,
)
from zehenya.domain.rng import Rng
from zehenya.domain.rolls import (
    KEPT_DICE,
    SIDES,
    Outcome,
    Term,
    advantage_bonus,
    final_power,
    kept_sum,
    outcome_odds,
    outcome_of,
    power_result,
)

Side = Literal["party", "foes"]
ReactionKind = Literal["resist", "block", "dodge"]
Winner = Literal["party", "foes", "fled"]
Odds = tuple[tuple[int, float], ...]

LIMITS: tuple[LimitName, ...] = ("body", "mind", "spirit")
SCHOOLS: frozenset[str] = frozenset(
    {"elementalism", "illusion", "arcanism", "conjuration", "thaumaturgy"}
)


class CombatError(ValueError):
    """A ordem não vale agora: sem ação, fora do alcance, sem linha."""


@dataclass(frozen=True)
class CombatBook:
    """Tudo o que o combate lê de `data/`."""

    rules: CombatRules
    bosses: BossesRules
    actions: Mapping[str, ActionDef]
    weapons: Mapping[str, WeaponDef]
    conditions: Mapping[str, ConditionDef]
    tags: Mapping[str, TagDef]
    combinations: Sequence[Combination]
    forms: Mapping[str, FormDef]
    magic: MagicRules
    behaviors: Mapping[str, BehaviorDef]
    fall_power: int


@dataclass(frozen=True)
class Weapon:
    """Uma arma na mão de alguém: o tipo e o Nível do item, que reforça o Poder final."""

    id: str
    level: int = 0


@dataclass
class BossState:
    """O chefe na luta: em que Fase está, quanto do Limite dela já encheu e os turnos."""

    category: BossCategory
    phases: tuple[Phase, ...]
    phase: int = 0
    progress: int = 0
    limit: int = 0
    turns: int = 0
    legendary: int = 0


@dataclass
class Fighter:
    """Quem luta. As definições ficam no `CombatBook`; aqui, só o que muda na luta."""

    id: str
    side: Side
    size: int
    square: Square
    limits: dict[LimitName, int]
    aspects: tuple[Aspect, ...] = ()
    weapons: tuple[Weapon, ...] = (Weapon("unarmed"),)
    armor: int = 0
    shield: int = 0
    tags: frozenset[str] = frozenset()
    conditions: tuple[Condition, ...] = ()
    schools: dict[School, int] = field(default_factory=dict)
    forms: frozenset[str] = frozenset()
    behavior: str = "brute"
    player: bool = False
    name_key: str = ""
    boss: BossState | None = None
    equipped: int = 0
    acted: bool = False
    actions: int = 0
    extra_used: bool = False
    reactions: int = 0
    lost_actions: int = 0
    move_left: int = 0
    moving: bool = False
    free_move: bool = False
    out: Literal["down", "fled"] | None = None
    out_limit: LimitName | None = None
    joined: bool = True
    band: str = ""

    @property
    def side_len(self) -> int:
        return side_of(self.size)

    @property
    def weapon(self) -> Weapon:
        return self.weapons[self.equipped]

    @property
    def standing(self) -> bool:
        return self.out is None

    @property
    def spot(self) -> list[Square]:
        return footprint(self.square, self.side_len)

    @property
    def middle(self) -> tuple[float, float]:
        return center(self.square, self.side_len)


def fighter_from(
    creature: CreatureDef, fighter_id: str, square: Square, side: Side = "foes"
) -> Fighter:
    """Um lutador a partir de uma criatura de `data/creatures/`."""
    boss = None
    if creature.boss is not None:
        boss = BossState(creature.boss.category, creature.boss.phases)
    return Fighter(
        id=fighter_id,
        side=side,
        size=creature.size,
        square=square,
        limits=dict(creature.limits),
        aspects=tuple(Aspect(a.name_key, a.level, frozenset(a.supports)) for a in creature.aspects),
        weapons=(Weapon(creature.weapon.id, creature.weapon.level),),
        armor=creature.armor,
        shield=creature.shield,
        tags=frozenset(creature.tags),
        behavior=creature.behavior,
        name_key=creature.name_key,
        boss=boss,
    )


def fighter_from_profile(
    profile: CombatProfile, fighter_id: str, square: Square, name_key: str
) -> Fighter:
    """Um personagem do grupo, com os números do grupo de teste (até a F2-03)."""
    return Fighter(
        id=fighter_id,
        side="party",
        size=profile.size,
        square=square,
        limits=dict(profile.limits),
        aspects=tuple(Aspect(a.name_key, a.level, frozenset(a.supports)) for a in profile.aspects),
        weapons=tuple(Weapon(w.id, w.level) for w in profile.weapons),
        armor=profile.armor,
        shield=profile.shield,
        schools=dict(profile.schools),
        forms=frozenset(profile.forms),
        behavior="hunter",
        player=True,
        name_key=name_key,
    )


@dataclass(frozen=True)
class Order:
    """Uma ação pedida. `target` é um quadrado (o canto da área, ou para onde andar) ou o id
    de um lutador. `aspects`: a troca do par pelo jogador."""

    action: str
    target: Square | str | None = None
    form: str | None = None
    method: Method | None = None
    power: int = 0
    weapon: int | None = None
    aspects: tuple[str, ...] | None = None


@dataclass(frozen=True)
class Pending:
    """Um personagem do jogador precisa reagir a uma Ameaça de `threat`."""

    target: str
    attacker: str
    threat: int
    limit: LimitName
    options: tuple[ReactionKind, ...]
    ignore_armor: bool = False


@dataclass(frozen=True)
class Reply:
    """A Reação escolhida e o grau do teste de tempo (ADR-0014): o domínio nunca vê segundos."""

    kind: ReactionKind
    timing: Timing | None = None


@dataclass(frozen=True)
class Event:
    """Uma linha do registro da luta, para a tela e os testes.

    `kind`: `roll`, `reaction`, `condition`, `combination`, `move`, `push`, `fall`,
    `down`, `fled`, `phase`, `drain`, `backfire`; do cenário, `ignite` (pegou fogo),
    `burnt` (o fogo acabou), `burst` (explodiu, com a Ameaça), `jump` (o raio saltou,
    com o Poder; `detail` diz de quem) e `join` (entrou na luta; `detail`, o lado).
    `dice`: os dados rolados, nas rolagens (`roll`, `reaction`), para a tela mostrar.
    """

    kind: str
    fighter: str
    value: int = 0
    detail: str = ""
    dice: tuple[int, ...] = ()


@dataclass(frozen=True)
class TempZone:
    """Uma zona criada na luta, como a que a magia deixa (docs/06 §14)."""

    squares: frozenset[Square]
    tags: frozenset[str]
    rounds: int


@dataclass
class Piece:
    """Uma zona ou objeto na luta: o que ela tem agora. `burning`: rodadas em chamas;
    `gone`: o objeto que explodiu ou queimou inteiro."""

    id: str
    kind: Literal["zone", "object"]
    squares: frozenset[Square]
    tags: frozenset[str]
    conditions: tuple[Condition, ...] = ()
    burning: int = 0
    gone: bool = False

    @classmethod
    def of(cls, scenery: Scenery) -> "Piece":
        return cls(scenery.id, scenery.kind, scenery.squares, scenery.tags)


@dataclass(frozen=True)
class Defense:
    final: int
    escaped: bool = False
    dice: tuple[int, ...] = ()


@dataclass(frozen=True)
class ReactionRow:
    """O que uma Reação deixa no alvo, para o painel: em cada grau, os Níveis que ficam e
    a chance. `unharmed`: a chance de não receber nada. Já conta o cansaço."""

    kind: ReactionKind
    left: tuple[tuple[Outcome, int, float], ...]
    unharmed: float


@dataclass(frozen=True)
class TargetPreview:
    """O que a prévia mostra de um alvo: a conta, as chances, a média e as tags que reagem."""

    target: str
    terms: tuple[Term, ...]
    advantage: int
    odds: tuple[tuple[Outcome, float], ...]
    expected: float
    fired: tuple[str, ...]


Job = Generator[Pending, Reply]
Ask = Generator[Pending, Reply, Defense]


class Battle:
    """Uma luta. Muda com as ordens; o mesmo `Rng` e as mesmas ordens repetem a luta."""

    def __init__(
        self,
        fighters: Sequence[Fighter],
        grid: CombatGrid,
        book: CombatBook,
        rng: Rng,
        *,
        surprised: Side | None = None,
    ) -> None:
        self.fighters = {fighter.id: fighter for fighter in fighters}
        self.grid = grid
        self.book = book
        self.rng = rng
        self.round = 1
        self.surprised = surprised
        self.side: Side = "foes" if surprised == "party" else "party"
        self.active: str | None = None
        self.pending: Pending | None = None
        self.winner: Winner | None = None
        self.log: list[Event] = []
        self.zones: list[TempZone] = []
        self.pieces = {scenery.id: Piece.of(scenery) for scenery in grid.scenery}
        self._touching = _touching([p for p in self.pieces.values() if p.kind == "zone"])
        self._hit: set[str] = set()
        self._job: Job | None = None
        self._interrupt = False
        self._undo: tuple[Square, int, bool] | None = None
        party = sum(1 for f in fighters if f.side == "party")
        for fighter in fighters:
            if fighter.boss is not None:
                self._start_boss(fighter, party)
            if surprised == fighter.side:
                gain = book.rules.surprise
                self._afflict(fighter, gain.condition, gain.level)

    # --- Turnos ---------------------------------------------------------------------

    def choosable(self, side: Side | None = None) -> list[str]:
        """Quem do lado da vez pode começar um turno agora."""
        if self.winner or self.active or self.pending:
            return []
        wanted = side or self.side
        return [f.id for f in self.fighters.values() if f.side == wanted and self._can_start(f)]

    def begin(self, fighter_id: str) -> None:
        """Começa o turno de um lutador do lado da vez: duas ações, menos as perdidas."""
        if fighter_id not in self.choosable():
            raise CombatError(f"'{fighter_id}' não pode agir agora")
        fighter = self.fighters[fighter_id]
        rules = self.book.rules
        actions = rules.actions_per_turn
        free_move = False
        if fighter.boss is not None:
            category = self.book.bosses.categories[fighter.boss.category]
            actions, free_move = category.actions, category.free_move
            fighter.boss.turns -= 1
        lost = fighter.lost_actions + sum(
            1 for c in fighter.conditions if self._tags_of(c) & set(rules.lose_action_tags)
        )
        fighter.actions = max(actions - lost, 0)
        fighter.lost_actions = 0
        fighter.free_move = free_move
        fighter.move_left, fighter.moving = 0, False
        self.active = fighter_id

    def end_turn(self) -> None:
        """Fecha o turno: o chão que queima pega quem ficou nele; a vez passa ao outro lado."""
        if self.pending:
            raise CombatError("há uma Reação pendente")
        if self.active is None:
            raise CombatError("ninguém está agindo")
        fighter = self.fighters[self.active]
        fighter.actions = 0
        fighter.moving = False
        if self._interrupt:
            # A Ação Lendária não é um turno: a vez continua de quem era.
            self._interrupt = False
            self.active = None
            self._check_winner()
            return
        self._hazards(fighter)
        if fighter.boss is None or fighter.boss.turns <= 0:
            fighter.acted = True
        self.active = None
        self._undo = None
        self._check_winner()
        if self.winner:
            return
        other: Side = "foes" if self.side == "party" else "party"
        if self.choosable(other):
            self.side = other
        elif not self.choosable(self.side):
            self._end_round()

    def flee(self) -> None:
        """Quem está numa saída deixa a luta (docs/09, "Fugir")."""
        fighter = self._actor()
        if not set(fighter.spot) & self.grid.exits:
            raise CombatError("fugir só de uma saída do mapa")
        fighter.out = "fled"
        self.log.append(Event("fled", fighter.id))
        self.end_turn()

    def legendary(self, boss_id: str) -> None:
        """A Ação Lendária: uma ação fora do turno, entre os turnos dos outros."""
        boss = self.fighters[boss_id]
        if self.active or self.pending or self.winner:
            raise CombatError("a Ação Lendária espera o fim do turno")
        if boss.boss is None or boss.boss.legendary <= 0 or not boss.standing:
            raise CombatError(f"'{boss_id}' não tem Ação Lendária agora")
        boss.boss.legendary -= 1
        self._interrupt = True
        self.active = boss_id
        boss.actions, boss.free_move, boss.move_left, boss.moving = 1, False, 0, False

    # --- O que a tela e a IA leem ---------------------------------------------------

    @property
    def gone(self) -> set[str]:
        """Os objetos que explodiram ou queimaram: saem do mapa."""
        return {piece.id for piece in self.pieces.values() if piece.gone}

    def enemies(self, fighter: Fighter) -> list[Fighter]:
        """Quem luta do outro lado, de pé. Quem está de fora não conta."""
        return [
            f for f in self.fighters.values() if f.standing and f.joined and f.side != fighter.side
        ]

    def ground_tags(self, squares: Sequence[Square]) -> frozenset[str]:
        """As tags do chão nestes quadrados: zonas como estão agora e as da magia."""
        here = set(squares)
        found: set[str] = set()
        covered: set[Square] = set()
        for piece in self.pieces.values():
            if piece.kind == "zone" and piece.squares & here:
                found |= self._piece_tags(piece)
                covered |= piece.squares & here
        found |= self.grid.tags(s for s in squares if s not in covered)
        for zone in self.zones:
            if zone.squares & here:
                found |= zone.tags
        return frozenset(found)

    def line(self, actor_id: str, target_id: str) -> str:
        """A linha de um a outro: `clear`, `cover` ou `blocked`, para a prévia."""
        return self._sight_to(self.fighters[actor_id], self.fighters[target_id])

    def reaction_rows(self) -> list[ReactionRow]:
        """Cada Reação possível para a `pending`, com o que deixa em cada grau (docs/04,
        "Painel de Reação"). Sem o teste de tempo, que só se sabe depois."""
        if self.pending is None:
            raise CombatError("nenhuma Reação pendente")
        pending = self.pending
        target = self.fighters[pending.target]
        attacker = self.fighters[pending.attacker]
        physical = "block" in pending.options
        armor = 0 if pending.ignore_armor else target.armor
        threat = pending.threat
        rows = []
        for kind in pending.options:
            if physical and kind == "resist":
                left = max(threat - self._resist(target, armor), 0)
                rows.append(ReactionRow(kind, ((Outcome.SUCCESS, left, 1.0),), float(left == 0)))
                continue
            situation: Situation = "resist" if kind == "resist" else kind
            power = self._sum(target, situation, ()) + self._fatigue(target)
            if kind == "dodge":
                power += 2 * max(attacker.size - target.size, 0)
            boost = armor if kind == "block" else 0
            found = []
            for outcome, chance in outcome_odds(power, self._dice(target)):
                result = power_result(outcome, power)
                final = 0 if result < 0 else final_power(outcome, result, boost)
                found.append((outcome, max(threat - final, 0), chance))
            unharmed = sum(chance for _, left, chance in found if left == 0)
            rows.append(ReactionRow(kind, tuple(found), unharmed))
        return rows

    def cast_cap(self, fighter_id: str, form_id: str) -> int:
        """O Poder máximo dessa Forma para o lutador: a Escola mais um Aspecto mágico."""
        actor, form = self.fighters[fighter_id], self.book.forms[form_id]
        return max_power(actor.schools.get(form.school, 0), self._helper(actor, form))

    def on_fire(self, piece: Piece) -> bool:
        return any(c.definition == self.book.rules.fire_spread.condition for c in piece.conditions)

    # --- Ordens ---------------------------------------------------------------------

    def perform(self, order: Order) -> None:
        """Executa a ordem do lutador ativo. Pode parar numa `pending`."""
        if self.pending or self.winner:
            raise CombatError("a luta espera uma Reação" if self.pending else "a luta acabou")
        actor = self._actor()
        definition = self._action(order.action)
        job = self._run(actor, definition, order)
        self._job = job
        try:
            self._step(job, None)
        except CombatError:
            self._job = None
            raise

    def respond(self, reply: Reply) -> None:
        """A Reação escolhida para a `pending`."""
        if self.pending is None or self._job is None:
            raise CombatError("nenhuma Reação pendente")
        if reply.kind not in self.pending.options:
            raise CombatError(f"Reação '{reply.kind}' não cabe aqui")
        self.pending = None
        self._step(self._job, reply)

    def undo_move(self) -> None:
        """Desfaz o andar, se nada de outro tipo veio depois (docs/09, "Turnos")."""
        actor = self._actor()
        if not actor.moving or self._undo is None:
            raise CombatError("nada a desfazer")
        actor.square, actor.actions, actor.free_move = self._undo
        actor.move_left, actor.moving = 0, False
        self._undo = None

    def suggest(self) -> ReactionKind:
        """A Reação que a conta sugere para a `pending`: a tela a deixa marcada."""
        if self.pending is None:
            raise CombatError("nenhuma Reação pendente")
        pending = self.pending
        target = self.fighters[pending.target]
        attacker = self.fighters[pending.attacker]
        physical = "block" in pending.options
        return self._best_reaction(target, attacker, pending.threat, physical, pending.ignore_armor)

    def reach(self, fighter_id: str, budget: int | None = None) -> dict[Square, int]:
        """Para onde o lutador anda agora, com o custo: inimigos barram, aliados não."""
        fighter = self.fighters[fighter_id]
        if budget is None:
            budget = fighter.move_left if fighter.moving else self._walk().range
        enemies = self.enemies(fighter)
        # Quem está de fora não deixa passar, como um inimigo, mas não atrasa o passo.
        enemy_squares = {
            square
            for f in self.fighters.values()
            if f.standing and (f in enemies or not f.joined)
            for square in f.spot
        }
        rules = self.book.rules
        side = fighter.side_len

        blocked_at: dict[Square, bool] = {}
        extra_at: dict[Square, int] = {}
        difficult = set(rules.difficult_tags)

        def blocked(square: Square) -> bool:
            if square not in blocked_at:
                blocked_at[square] = any(s in enemy_squares for s in footprint(square, side))
            return blocked_at[square]

        def extra(square: Square) -> int:
            if square not in extra_at:
                hard = self._zone_tags(footprint(square, side)) & difficult
                near = any(
                    distance(square, side, e.square, e.side_len, rules.floor_squares)
                    <= rules.neighbor_squares
                    for e in enemies
                )
                extra_at[square] = 1 if hard or near else 0
            return extra_at[square]

        found = self.grid.search(
            fighter.square,
            side,
            budget,
            blocked=blocked,
            extra=extra,
            low_extra=rules.low_wall_squares,
        )
        others = {
            s for f in self.fighters.values() if f.standing and f is not fighter for s in f.spot
        }
        return {
            square: cost
            for square, (cost, _) in found.items()
            if not set(footprint(square, side)) & others
        }

    def afflict(
        self,
        fighter_id: str,
        condition: str,
        level: int,
        extra_tags: frozenset[str] = frozenset(),
        action_tags: frozenset[str] = frozenset(),
    ) -> None:
        """Aplica uma Condição que não vem de uma ordem, como o cenário ou a queda.

        `action_tags`: as tags de onde ela veio, que dizem se conta para a Fase do chefe.
        """
        self._afflict(self.fighters[fighter_id], condition, level, extra_tags, action_tags)

    @contextmanager
    def placed(self, fighter_id: str, square: Square) -> Iterator[None]:
        """Põe o lutador num lugar só durante a conta: a IA mede a prévia de cada posição."""
        fighter = self.fighters[fighter_id]
        before = fighter.square
        fighter.square = square
        try:
            yield
        finally:
            fighter.square = before

    def preview(self, order: Order, actor_id: str | None = None) -> list[TargetPreview]:
        """A conta de cada alvo, sem rolar nem mudar nada (docs/06 §1, item 6).

        `expected`: a média da Condição que fica no alvo, já com a melhor Reação dele.
        """
        actor = self.fighters[actor_id] if actor_id else self._actor()
        definition = self._action(order.action)
        if definition.kind == "attack":
            return self._preview_attack(actor, definition, order)
        if definition.kind == "talk":
            return self._preview_talk(actor, definition, order)
        if definition.kind == "cast":
            return self._preview_cast(actor, order)
        return []

    def defense_odds(
        self, target: Fighter, attacker: Fighter, physical: bool, ignore_armor: bool = False
    ) -> dict[ReactionKind, Odds]:
        """O Poder final de cada Reação possível, com a chance: a prévia e a IA usam."""
        options: dict[ReactionKind, Odds] = {}
        armor = 0 if ignore_armor else target.armor
        fatigue = self._fatigue(target)
        dice = self._dice(target)
        if not physical:
            power = self._sum(target, "resist", ()) + fatigue
            options["resist"] = _odds(power, dice, 0)
            return options
        options["resist"] = ((self._resist(target, armor), 1.0),)
        block = self._sum(target, "block", ()) + fatigue
        options["block"] = _odds(block, dice, armor)
        dodge = self._sum(target, "dodge", ()) + fatigue
        dodge += advantage_bonus(0, cap=0, size_steps=max(attacker.size - target.size, 0))
        options["dodge"] = _odds(dodge, dice, 0)
        return options

    # --- O que cada ação faz --------------------------------------------------------

    def _run(self, actor: Fighter, definition: ActionDef, order: Order) -> Job:
        self._hit = set()
        if definition.kind != "move":
            actor.moving, actor.move_left = False, 0
            self._undo = None
        match definition.kind:
            case "move":
                self._move(actor, definition, order)
            case "swap_weapon":
                self._swap(actor, order)
            case "attack":
                yield from self._attack(actor, definition, order)
            case "push":
                yield from self._push(actor, definition, order)
            case "defend" | "aim":
                self._boost(actor, definition, order)
            case "talk":
                yield from self._talk(actor, definition, order)
            case "inspire":
                self._inspire(actor, definition)
            case "break_free":
                self._break_free(actor, definition)
            case "cast":
                yield from self._cast(actor, order)

    def _move(self, actor: Fighter, definition: ActionDef, order: Order) -> None:
        if not isinstance(order.target, tuple):
            raise CombatError("andar pede um quadrado")
        if self._held(actor):
            raise CombatError("preso: gaste uma ação para se soltar")
        continuing = actor.moving and actor.move_left > 0
        budget = actor.move_left if continuing else definition.range
        found = self.reach(actor.id, budget)
        if order.target not in found:
            raise CombatError(f"{order.target} fora do alcance do andar")
        if not continuing:
            self._undo = (actor.square, actor.actions, actor.free_move)
            if actor.free_move:
                actor.free_move = False
            else:
                self._spend(actor)
        actor.square = order.target
        actor.move_left = budget - found[order.target]
        actor.moving = True
        self.log.append(Event("move", actor.id, found[order.target], str(order.target)))

    def _swap(self, actor: Fighter, order: Order) -> None:
        if order.weapon is None or not 0 <= order.weapon < len(actor.weapons):
            raise CombatError("trocar a arma pede uma arma da mochila")
        if order.weapon == actor.equipped:
            raise CombatError("essa arma já está na mão")
        self._spend(actor)
        actor.equipped = order.weapon

    def _attack(self, actor: Fighter, definition: ActionDef, order: Order) -> Job:
        weapon = self.book.weapons[actor.weapon.id]
        squares = self._attack_area(actor, definition, weapon, order)
        targets = self._targets_in(squares, actor)
        self._spend(actor)
        tags = self._attack_tags(actor, definition, weapon)
        situation = definition.situation or "strike"
        base = self._terms(actor, situation, tags, order.aspects)
        boosts = actor.weapon.level + self._imbued(actor)
        dice = self.rng.roll(self._dice(actor), SIDES)
        if self._fumbled(actor, kept_sum(dice), sum(t.value for t in base)):
            self._consume_attack_boosts(actor)
            return
        condition = definition.condition or ""

        def land(target: Fighter, left: int) -> None:
            if left:
                self._afflict(target, condition, left, self._wound_place(), tags)

        self._hit |= {t.id for t in targets}
        for target in targets:
            reaction = self._combine(target, tags)
            power = sum(t.value for t in base) + self._advantage(actor, target, definition)
            power += self._steps_bonus(reaction.advantage_steps)
            total = kept_sum(dice) + power
            outcome = outcome_of(total)
            result = power_result(outcome, power)
            boost = boosts - 2 * actor.weapon.level if reaction.item_inverted else boosts
            final = final_power(outcome, result, boost)
            if final > 0:
                final += reaction.power_bonus
            self.log.append(Event("roll", actor.id, final, f"{target.id}:{total}:{outcome}", dice))
            if final <= 0:
                continue
            defense = yield from self._react(
                target, actor, final, "body", True, squares, reaction.ignore_armor
            )
            land(target, 0 if defense.escaped else max(final - defense.final, 0))
            if reaction.jump is not None and not defense.escaped:
                yield from self._jump(actor, target, final, reaction.jump, tags, "body", land)
        yield from self._touch_area(actor, squares, tags)
        self._consume_attack_boosts(actor)

    def _push(self, actor: Fighter, definition: ActionDef, order: Order) -> Job:
        target = self._fighter_target(actor, order, definition.range)
        self._spend(actor)
        self._hit.add(target.id)
        tags = frozenset(definition.tags)
        power = sum(t.value for t in self._terms(actor, "strike", tags, order.aspects))
        power += self._advantage(actor, target, definition)
        dice = self.rng.roll(self._dice(actor), SIDES)
        roll_total = kept_sum(dice) + power
        outcome = outcome_of(roll_total)
        final = power_result(outcome, power)
        self.log.append(Event("roll", actor.id, final, f"{target.id}:{roll_total}:{outcome}", dice))
        if final < 0:
            self._afflict(actor, self.book.rules.fumble, -final)
        if final > 0:
            defense = yield from self._react(target, actor, final, "body", True, target.spot)
            left = 0 if defense.escaped else max(final - defense.final, 0)
            if left:
                self._shove(target, actor.middle, left)
        self._consume_attack_boosts(actor)

    def _boost(self, actor: Fighter, definition: ActionDef, order: Order) -> None:
        """Preparar defesa e Mirar: o Poder final vira a Condição em si ou num aliado."""
        target = actor
        if definition.kind == "defend" and isinstance(order.target, str):
            target = self._fighter_target(actor, order, definition.range, ally=True)
        self._spend(actor)
        final = self._simple_roll(actor, definition, order.aspects)
        if final > 0:
            self._afflict(target, definition.condition or "", final)

    def _talk(self, actor: Fighter, definition: ActionDef, order: Order) -> Job:
        target = self._fighter_target(actor, order, definition.range)
        self._spend(actor)
        self._hit.add(target.id)
        final = self._simple_roll(actor, definition, order.aspects, target)
        if final <= 0:
            return
        condition = self.book.conditions[definition.condition or ""]
        limit = condition.limit or "mind"
        defense = yield from self._react(target, actor, final, limit, False, target.spot)
        left = max(final - defense.final, 0)
        if left:
            self._afflict(target, condition.id, left, frozenset(), frozenset(definition.tags))

    def _inspire(self, actor: Fighter, definition: ActionDef) -> None:
        self._spend(actor)
        final = self._simple_roll(actor, definition, None)
        if final <= 0:
            return
        rules = self.book.rules
        for ally in self._standing(actor.side):
            near = distance(
                actor.square, actor.side_len, ally.square, ally.side_len, rules.floor_squares
            )
            if ally is not actor and near <= definition.range and self._sees(actor, ally):
                self._afflict(ally, definition.condition or "", final)

    def _break_free(self, actor: Fighter, definition: ActionDef) -> None:
        held = [i for i, c in enumerate(actor.conditions) if self._tags_of(c) & self._hold_tags()]
        if not held:
            raise CombatError("nada prende")
        self._spend(actor)
        final = self._simple_roll(actor, definition, None)
        if final > 0:
            worst = max(held, key=lambda i: actor.conditions[i].level)
            actor.conditions = treat(actor.conditions, worst, final)

    def _cast(self, actor: Fighter, order: Order) -> Job:
        form, method = self._form(actor, order)
        definition = form.methods[method]
        cap = self.cast_cap(actor.id, form.id)
        if not 1 <= order.power <= cap:
            raise CombatError(f"Poder {order.power} fora de 1 a {cap}")
        targets, squares = self._cast_targets(actor, form, method, order)
        if definition.extra_action and not actor.extra_used:
            actor.extra_used = True
        else:
            self._spend(actor)
        tags = action_tags(form, method)
        modifier = self._sum(actor, "magic", tags, aspects=False)
        dice = self.rng.roll(self._dice(actor), SIDES)
        whole = resolve_cast(dice, order.power, modifier, self.book.magic)
        if whole.power < 0:
            # Falha Crítica: a magia volta em quem a fez, e a Mana se perde (docs/06 §14).
            self._backfire(actor, form, method, -whole.power)
            targets, squares = [], []

        def land(target: Fighter, left: int) -> None:
            for infliction in inflictions(form, method, left):
                self._afflict(
                    target, infliction.condition, infliction.level, infliction.extra_tags, tags
                )

        self._hit |= {t.id for t in targets}
        for target in targets:
            hostile = not target.joined or target.side != actor.side or definition.reach == "ranged"
            reaction = self._combine(target, tags) if target is not actor else None
            steps = self._advantage(actor, target, None) if target is not actor else 0
            if reaction is not None:
                steps += self._steps_bonus(reaction.advantage_steps)
            cast = resolve_cast(dice, order.power, modifier + steps, self.book.magic)
            self.log.append(Event("roll", actor.id, cast.power, f"{target.id}:{cast.total}", dice))
            if cast.power <= 0:
                continue
            final = cast.power + (reaction.power_bonus if reaction else 0)
            left = final
            limit = self._form_limit(form, method)
            escaped = False
            if hostile and target is not actor:
                ignore = reaction.ignore_armor if reaction else False
                spot = squares or target.spot
                defense = yield from self._react(
                    target, actor, final, limit, limit == "body", spot, ignore
                )
                escaped = defense.escaped
                left = 0 if escaped else max(final - defense.final, 0)
            if left and definition.push and squares:
                middle = _middle(squares)
                self._shove(target, middle, left)
            land(target, left)
            if reaction is not None and reaction.jump is not None and not escaped:
                yield from self._jump(actor, target, final, reaction.jump, tags, limit, land)
        if squares:
            yield from self._touch_area(actor, squares, tags)
            self.zones.append(
                TempZone(frozenset(squares), frozenset(form.tags), self.book.magic.zone_rounds)
            )
        self._afflict(actor, self.book.rules.mana, order.power)
        self.log.append(Event("drain", actor.id, order.power, form.id))

    # --- Reação ---------------------------------------------------------------------

    def _react(
        self,
        target: Fighter,
        attacker: Fighter,
        threat: int,
        limit: LimitName,
        physical: bool,
        squares: Sequence[Square],
        ignore_armor: bool = False,
    ) -> Ask:
        """Todo alvo pode reagir (docs/09, "Reação"). Se a armadura segura tudo, o jogo
        resolve sozinho. O `Protegido` soma só nesta Reação."""
        if not target.joined:
            self._join(target, attacker)
        armor = 0 if ignore_armor else target.armor
        options: tuple[ReactionKind, ...] = (
            ("resist", "block", "dodge") if physical else ("resist",)
        )
        if physical and self._resist(target, armor) >= threat:
            reply = Reply("resist")
        elif target.player:
            reply = yield Pending(target.id, attacker.id, threat, limit, options, ignore_armor)
        else:
            reply = Reply(self._best_reaction(target, attacker, threat, physical, ignore_armor))
        defense = self._defend(target, attacker, reply, physical, armor, squares, threat)
        spent = set(self.book.rules.consumed_on_reaction)
        target.conditions = tuple(c for c in target.conditions if c.definition not in spent)
        self.log.append(Event("reaction", target.id, defense.final, reply.kind, defense.dice))
        return defense

    def _defend(
        self,
        target: Fighter,
        attacker: Fighter,
        reply: Reply,
        physical: bool,
        armor: int,
        squares: Sequence[Square],
        threat: int,
    ) -> Defense:
        """A rolagem da Reação. Esquivar que anula tudo sai da área, para o lugar livre
        mais perto; sem lugar, vale como bloqueio sem armadura (docs/09)."""
        if physical and reply.kind == "resist":
            return Defense(self._resist(target, armor))
        exit_square = None
        kind: Situation = "resist"
        if physical:
            kind = "block" if reply.kind == "block" else "dodge"
            if kind == "dodge":
                exit_square = self._exit(target, attacker, squares)
                if exit_square is None:
                    kind, armor = "block", 0
        power = self._sum(target, kind, ()) + self._fatigue(target)
        if kind == "dodge":
            power += 2 * max(attacker.size - target.size, 0)
        target.reactions += 1
        timing = self.book.rules.timing[reply.timing] if reply.timing else 0
        dice = self.rng.roll(self._dice(target), SIDES)
        total = kept_sum(dice) + power + timing
        outcome = outcome_of(total)
        result = power_result(outcome, power)
        if result < 0:
            self._afflict(target, self.book.rules.fumble, -result)
            return Defense(0, dice=dice)
        final = final_power(outcome, result, armor if kind == "block" else 0)
        if exit_square is not None and final >= threat:
            target.square = exit_square
            self.log.append(Event("move", target.id, 0, str(exit_square)))
            return Defense(final, escaped=True, dice=dice)
        return Defense(final, dice=dice)

    def _best_reaction(
        self, target: Fighter, attacker: Fighter, threat: int, physical: bool, ignore: bool
    ) -> ReactionKind:
        options = self.defense_odds(target, attacker, physical, ignore)
        return min(options, key=lambda kind: (_left(threat, options[kind]), kind != "resist"))

    def _exit(self, target: Fighter, attacker: Fighter, squares: Sequence[Square]) -> Square | None:
        """O lugar livre mais perto fora da área, até 3 quadrados; no empate, o mais longe
        de quem ataca."""
        area_set = set(squares)
        found = self.reach(target.id, self.book.rules.dodge_squares)
        free = [
            (cost, -math.dist(center(square, target.side_len), attacker.middle), square)
            for square, cost in found.items()
            if not set(footprint(square, target.side_len)) & area_set
        ]
        return min(free)[2] if free else None

    # --- Contas ---------------------------------------------------------------------

    def _terms(
        self,
        fighter: Fighter,
        situation: Situation,
        tags: frozenset[str] | tuple[str, ...],
        chosen: Sequence[str] | None = None,
        *,
        aspects: bool = True,
    ) -> tuple[Term, ...]:
        """Aspectos, Condições e o escudo ao bloquear (docs/06 §2)."""
        terms: list[Term] = []
        if aspects:
            if fighter.boss is not None:
                cap = self.book.bosses.aspect_cap
                terms += best_aspects(fighter.aspects, situation, tags, count=1, cap=cap)
            else:
                terms += best_aspects(fighter.aspects, situation, tags, chosen=chosen)
        for condition in fighter.conditions:
            if situation in self._situations(condition):
                positive = self.book.conditions[condition.definition].positive
                terms.append(
                    Term(
                        "condition", condition.definition, (1 if positive else -1) * condition.level
                    )
                )
        if situation == "block" and fighter.shield:
            terms.append(Term("item", "shield", fighter.shield))
        return tuple(terms)

    def _sum(
        self,
        fighter: Fighter,
        situation: Situation,
        tags: frozenset[str] | tuple[str, ...],
        *,
        aspects: bool = True,
    ) -> int:
        return sum(term.value for term in self._terms(fighter, situation, tags, aspects=aspects))

    def _resist(self, target: Fighter, armor: int) -> int:
        """Resistir não rola: a armadura e as Condições que pesam ao resistir."""
        return max(armor + self._sum(target, "resist", (), aspects=False), 0)

    def _fatigue(self, target: Fighter) -> int:
        table = self.book.rules.reaction_fatigue
        return table[min(target.reactions, len(table) - 1)]

    def _dice(self, fighter: Fighter) -> int:
        if fighter.boss is None:
            return KEPT_DICE
        return self.book.bosses.categories[fighter.boss.category].dice

    def _advantage(self, actor: Fighter, target: Fighter, definition: ActionDef | None) -> int:
        """As Vantagens de posição contra este alvo, já em Poder (docs/06 §2)."""
        rules = self.book.rules
        steps = 0
        if actor.square[0] > target.square[0]:
            steps += 1
        if self._flanked(actor, target):
            steps += 1
        if self._sight_to(actor, target) == "cover":
            steps -= 1
        size_steps = 0
        if definition is not None and definition.kind in ("attack", "push"):
            mine = self.book.weapons[actor.weapon.id].range
            theirs = self.book.weapons[target.weapon.id].range
            gap = distance(
                actor.square, actor.side_len, target.square, target.side_len, rules.floor_squares
            )
            if mine > theirs and gap > theirs:
                steps += 1
            if definition.situation == "strike":
                size_steps = max(actor.size - target.size, 0)
        return advantage_bonus(steps, cap=rules.advantage_cap, size_steps=size_steps)

    def _steps_bonus(self, steps: int) -> int:
        return advantage_bonus(steps, cap=self.book.rules.advantage_cap)

    def _flanked(self, actor: Fighter, target: Fighter) -> bool:
        """Dois do lado de quem ataca, colados ao alvo, em lados opostos dele."""
        floor_squares = self.book.rules.floor_squares
        tx, ty = target.middle
        vectors = [
            (f.middle[0] - tx, f.middle[1] - ty)
            for f in self._standing(actor.side)
            if distance(f.square, f.side_len, target.square, target.side_len, floor_squares) <= 1
        ]
        for i, (ax, ay) in enumerate(vectors):
            for bx, by in vectors[i + 1 :]:
                norm = math.hypot(ax, ay) * math.hypot(bx, by)
                if norm and (ax * bx + ay * by) / norm <= -0.7:
                    return True
        return False

    def _sight_to(self, actor: Fighter, target: Fighter) -> str:
        """`clear`, `cover` (parte do alvo fora da linha ou atrás de mureta) ou `blocked`."""
        seen = [
            self.grid.sight(actor.middle, actor.square[0], center(s, 1), s[0]) for s in target.spot
        ]
        if all(s == "blocked" for s in seen):
            return "blocked"
        return "clear" if all(s == "clear" for s in seen) else "cover"

    def _sees(self, actor: Fighter, target: Fighter) -> bool:
        return self._sight_to(actor, target) != "blocked"

    def _combine(self, target: Fighter, tags: frozenset[str]) -> "_Combined":
        """As combinações de tags no alvo (docs/06 §1). O que elas aplicam fica nele já."""
        present = target.tags | self._zone_tags(target.spot)
        reaction = react(
            tags, present, target.conditions, self.book.combinations, self.book.conditions
        )
        before = target.conditions
        target.conditions = reaction.conditions
        for combination in reaction.fired:
            self.log.append(Event("combination", target.id, 0, combination))
        if target.conditions != before:
            self._check_out(target)
        return _Combined(
            reaction.power_bonus,
            reaction.advantage_steps,
            reaction.ignore_armor,
            reaction.item_inverted,
            reaction.fired,
            reaction.jump,
        )

    def _afflict(
        self,
        target: Fighter,
        condition: str,
        level: int,
        extra_tags: frozenset[str] = frozenset(),
        action_tags: frozenset[str] = frozenset(),
    ) -> None:
        if level <= 0:
            return
        target.conditions = afflict(
            target.conditions, condition, level, self.book.conditions, extra_tags
        )
        self.log.append(Event("condition", target.id, level, condition))
        definition = self.book.conditions[condition]
        if target.boss is not None and not definition.positive:
            self._phase_damage(target, level, action_tags)
        self._check_out(target)

    def _check_out(self, fighter: Fighter) -> None:
        """Chegar a 0 num Limite tira da luta. O chefe só sai pelas Fases."""
        if fighter.boss is not None or not fighter.standing:
            return
        for limit in LIMITS:
            bar = limit_bar(limit, fighter.limits[limit], fighter.conditions, self.book.conditions)
            if bar.reached:
                fighter.out, fighter.out_limit = "down", limit
                self.log.append(Event("down", fighter.id, 0, limit))
                return

    def _phase_damage(self, boss: Fighter, level: int, tags: frozenset[str]) -> None:
        state = boss.boss
        if state is None or not boss.standing:
            return
        phase = state.phases[state.phase]
        if phase.counts is not None and phase.counts not in tags:
            return
        state.progress += level
        if state.progress < state.limit:
            return
        state.phase += 1
        state.progress = 0
        if state.phase >= len(state.phases):
            boss.out = "down"
            self.log.append(Event("down", boss.id, 0, "phase"))
            return
        clear = self.book.bosses.phase_clear
        kept: list[Condition] = []
        for condition in boss.conditions:
            if self.book.conditions[condition.definition].positive:
                kept.append(condition)
                continue
            level_left = condition.level - math.ceil(condition.level * clear)
            if level_left > 0:
                kept.append(replace(condition, level=level_left))
        boss.conditions = tuple(kept)
        self._enter_phase(boss)
        self.log.append(Event("phase", boss.id, state.phase))

    def _start_boss(self, boss: Fighter, party: int) -> None:
        state = boss.boss
        if state is None:
            return
        category = self.book.bosses.categories[state.category]
        state.limit = 0
        state.turns = self._boss_turns(party)
        state.legendary = category.legendary_actions
        self._enter_phase(boss, party)

    def _enter_phase(self, boss: Fighter, party: int | None = None) -> None:
        state = boss.boss
        if state is None:
            return
        if party is None:
            party = len(self._standing("party"))
        bosses = self.book.bosses
        whole = min(
            bosses.categories[state.category].phase_limit_per_character * party,
            bosses.phase_limit_cap,
        )
        phase = state.phases[state.phase]
        state.limit = max(math.ceil(whole * phase.limit_scale), 1)
        for gain in phase.gains:
            boss.conditions = afflict(
                boss.conditions, gain.condition, gain.level, self.book.conditions
            )

    def _boss_turns(self, party: int) -> int:
        return max(math.ceil(party / self.book.bosses.characters_per_turn), 1)

    def _shove(self, target: Fighter, source: tuple[float, float], squares: int) -> None:
        """Empurra para longe de `source`. Na beira, só cai com 6 ou mais de sobra."""
        step = direction(source, target.middle)
        others = {
            s for f in self.fighters.values() if f.standing and f is not target for s in f.spot
        }
        moved = 0
        for _ in range(min(squares, self.book.rules.push_squares)):
            floor, column, row = target.square
            ahead = (floor, column + step[0], row + step[1])
            clear_of_others = not set(footprint(ahead, target.side_len)) & others
            if not clear_of_others:
                break
            if self.grid.step(target.square, ahead, target.side_len) is not None:
                target.square = ahead
                moved += 1
                continue
            if (
                self.grid.ledge(ahead, target.side_len)
                and squares >= self.book.rules.push_down_power
            ):
                self._fall(target, ahead)
            break
        if moved:
            self.log.append(Event("push", target.id, moved, str(target.square)))

    def _fall(self, target: Fighter, ahead: Square) -> None:
        """Cai para o andar de baixo: Ameaça de 4 por andar e uma ação a menos (docs/09)."""
        _, column, row = ahead
        for floor in range(ahead[0] - 1, -1, -1):
            landing = (floor, column, row)
            if self.grid.fits(landing, target.side_len):
                floors = ahead[0] - floor
                target.square = landing
                threat = self.book.fall_power * floors
                self.log.append(Event("fall", target.id, threat, str(landing)))
                left = max(threat - self._resist(target, target.armor), 0)
                self._afflict(target, self.book.rules.fall_condition, left)
                target.lost_actions += 1
                return

    def _hazards(self, fighter: Fighter) -> None:
        """Quem termina o turno numa zona em chamas pega fogo, se não está Molhado (docs/06 §1)."""
        if not fighter.standing:
            return
        here = self._zone_tags(fighter.spot)
        mine = frozenset().union(*(self._tags_of(c) for c in fighter.conditions))
        for hazard in self.book.rules.zone_hazards:
            if hazard.tag in here and (hazard.unless is None or hazard.unless not in mine):
                self._afflict(fighter, hazard.condition, hazard.level)

    def _end_round(self) -> None:
        """Fim da rodada: as Condições passam ou crescem, e cada um volta a poder agir."""
        surprise = self.book.rules.surprise.condition
        party = len(self._standing("party"))
        for fighter in self.fighters.values():
            fighter.acted = False
            fighter.extra_used = False
            fighter.reactions = 0
            if not fighter.standing:
                continue
            conditions = end_round(fighter.conditions, self.book.conditions)
            if self.round == 1:
                conditions = tuple(c for c in conditions if c.definition != surprise)
            fighter.conditions = conditions
            if fighter.boss is not None:
                category = self.book.bosses.categories[fighter.boss.category]
                fighter.boss.turns = self._boss_turns(party)
                fighter.boss.legendary = category.legendary_actions
            self._check_out(fighter)
        self.zones = [
            replace(zone, rounds=zone.rounds - 1) for zone in self.zones if zone.rounds > 1
        ]
        self._fire_round()
        self.round += 1
        self.side = "party"
        self._check_winner()
        if not self.winner and not self.choosable("party"):
            self.side = "foes"

    def _fire_round(self) -> None:
        """O que está em chamas passa o fogo às zonas que toca e, depois das rodadas
        de `fire_spread`, se apaga sem o combustível (docs/06 §1, "Tags no espaço")."""
        spread = self.book.rules.fire_spread
        burning = [p for p in self.pieces.values() if not p.gone and self.on_fire(p)]
        for piece in burning:
            piece.burning += 1
            if piece.burning < spread.rounds:
                continue
            piece.conditions = tuple(
                c for c in piece.conditions if c.definition != spread.condition
            )
            piece.tags -= {spread.fuel}
            piece.burning = 0
            piece.gone = piece.kind == "object"
            self.log.append(Event("burnt", piece.id))
        for piece in burning:
            if not self.on_fire(piece):
                continue
            for other_id in sorted(self._touching.get(piece.id, ())):
                other = self.pieces[other_id]
                if not other.gone and not self.on_fire(other):
                    self._react_piece(other, frozenset({spread.tag}))

    def _check_winner(self) -> None:
        party = [f for f in self.fighters.values() if f.side == "party" and f.joined]
        foes = [f for f in self.fighters.values() if f.side == "foes" and f.joined]
        if not any(f.standing for f in foes):
            self.winner = "party"
        elif not any(f.standing for f in party):
            fled = any(f.out == "fled" for f in party)
            self.winner = "fled" if fled else "foes"

    # --- Previews -------------------------------------------------------------------

    def _preview_attack(
        self, actor: Fighter, definition: ActionDef, order: Order
    ) -> list[TargetPreview]:
        weapon = self.book.weapons[actor.weapon.id]
        squares = self._attack_area(actor, definition, weapon, order)
        tags = self._attack_tags(actor, definition, weapon)
        base = self._terms(actor, definition.situation or "strike", tags, order.aspects)
        boosts = actor.weapon.level + self._imbued(actor)
        found: list[TargetPreview] = []
        for target in self._targets_in(squares, actor):
            reaction = self._peek(target, tags)
            advantage = self._advantage(actor, target, definition)
            advantage += self._steps_bonus(reaction.advantage_steps)
            power = sum(t.value for t in base) + advantage
            boost = boosts - 2 * actor.weapon.level if reaction.item_inverted else boosts
            odds = outcome_odds(power, self._dice(actor))
            threat = tuple(
                (
                    _with_bonus(
                        final_power(o, power_result(o, power), boost), reaction.power_bonus
                    ),
                    p,
                )
                for o, p in odds
            )
            defense = self.defense_odds(target, actor, True, reaction.ignore_armor)
            found.append(
                TargetPreview(
                    target.id, base, advantage, odds, _expected(threat, defense), reaction.fired
                )
            )
        return found

    def _preview_talk(
        self, actor: Fighter, definition: ActionDef, order: Order
    ) -> list[TargetPreview]:
        target = self._fighter_target(actor, order, definition.range)
        base = self._terms(actor, definition.situation or "talk", definition.tags, order.aspects)
        advantage = self._advantage(actor, target, definition)
        power = sum(t.value for t in base) + advantage
        odds = outcome_odds(power, self._dice(actor))
        threat = tuple((power_result(o, power), p) for o, p in odds)
        defense = self.defense_odds(target, actor, False)
        return [TargetPreview(target.id, base, advantage, odds, _expected(threat, defense), ())]

    def _preview_cast(self, actor: Fighter, order: Order) -> list[TargetPreview]:
        form, method = self._form(actor, order)
        targets, _ = self._cast_targets(actor, form, method, order)
        tags = action_tags(form, method)
        modifier = self._sum(actor, "magic", tags, aspects=False)
        base = self._terms(actor, "magic", tags, aspects=False)
        found: list[TargetPreview] = []
        for target in targets:
            reaction = self._peek(target, tags) if target is not actor else None
            advantage = self._advantage(actor, target, None) if target is not actor else 0
            if reaction is not None:
                advantage += self._steps_bonus(reaction.advantage_steps)
            roll = order.power + modifier + advantage + self.book.magic.roll_bonus
            odds = outcome_odds(roll, self._dice(actor))
            bonus = reaction.power_bonus if reaction else 0
            threat = tuple((_with_bonus(cast_power(o, order.power), bonus), p) for o, p in odds)
            hostile = target is not actor and (
                target.side != actor.side or form.methods[method].reach == "ranged"
            )
            if hostile:
                limit = self._form_limit(form, method)
                ignore = reaction.ignore_armor if reaction else False
                defense = self.defense_odds(target, actor, limit == "body", ignore)
                expected = _expected(threat, defense)
            else:
                expected = sum(max(v, 0) * p for v, p in threat)
            fired = reaction.fired if reaction else ()
            found.append(TargetPreview(target.id, base, advantage, odds, expected, fired))
        return found

    def _peek(self, target: Fighter, tags: frozenset[str]) -> "_Combined":
        present = target.tags | self._zone_tags(target.spot)
        reaction = react(
            tags, present, target.conditions, self.book.combinations, self.book.conditions
        )
        return _Combined(
            reaction.power_bonus,
            reaction.advantage_steps,
            reaction.ignore_armor,
            reaction.item_inverted,
            reaction.fired,
            reaction.jump,
        )

    # --- Ajudantes ------------------------------------------------------------------

    def _step(self, job: Job, reply: Reply | None) -> None:
        try:
            pending = job.send(reply) if reply is not None else next(job)
        except StopIteration:
            self._job = None
            self._check_winner()
            return
        self.pending = pending

    def _actor(self) -> Fighter:
        if self.active is None:
            raise CombatError("ninguém está agindo")
        return self.fighters[self.active]

    def _action(self, action_id: str) -> ActionDef:
        if action_id not in self.book.actions:
            raise CombatError(f"ação '{action_id}' não existe")
        return self.book.actions[action_id]

    def _walk(self) -> ActionDef:
        return next(a for a in self.book.actions.values() if a.kind == "move")

    def _can_start(self, fighter: Fighter) -> bool:
        if not fighter.standing or not fighter.joined:
            return False
        if fighter.boss is not None:
            return fighter.boss.turns > 0
        return not fighter.acted

    def _spend(self, actor: Fighter) -> None:
        if actor.actions <= 0:
            raise CombatError(f"'{actor.id}' não tem mais ações")
        actor.actions -= 1

    def _standing(self, side: Side) -> list[Fighter]:
        return [f for f in self.fighters.values() if f.side == side and f.standing and f.joined]

    def _held(self, fighter: Fighter) -> bool:
        return any(self._tags_of(c) & self._hold_tags() for c in fighter.conditions)

    def _hold_tags(self) -> frozenset[str]:
        return frozenset(self.book.rules.hold_tags)

    def _tags_of(self, condition: Condition) -> frozenset[str]:
        return condition.tags(self.book.conditions)

    def _situations(self, condition: Condition) -> set[Situation]:
        return {s for t in self._tags_of(condition) for s in self.book.tags[t].situations}

    def _zone_tags(self, squares: Sequence[Square]) -> frozenset[str]:
        return self.ground_tags(squares)

    def _piece_tags(self, piece: Piece) -> frozenset[str]:
        """As tags da zona ou objeto, com as das Condições; em chamas, também o fogo."""
        found = piece.tags.union(*(self._tags_of(c) for c in piece.conditions))
        if self.on_fire(piece):
            found |= {self.book.rules.fire_spread.tag}
        return found

    def _present(self, fighter: Fighter) -> frozenset[str]:
        """Tudo o que o lutador tem: natureza, Condições e o chão onde está."""
        mine = frozenset().union(*(self._tags_of(c) for c in fighter.conditions))
        return fighter.tags | mine | self._zone_tags(fighter.spot)

    # --- Cenário, saltos e quem entra -----------------------------------------------

    def _touch_area(self, actor: Fighter, squares: Sequence[Square], tags: frozenset[str]) -> Job:
        """As zonas e os objetos que a área toca reagem, cada um uma vez por ação."""
        area_set = set(squares)
        for piece in list(self.pieces.values()):
            if piece.gone or piece.id in self._hit or not piece.squares & area_set:
                continue
            self._hit.add(piece.id)
            reaction = self._react_piece(piece, tags)
            if reaction.burst is not None:
                yield from self._burst(actor, piece, reaction.burst)

    def _react_piece(self, piece: Piece, tags: frozenset[str]) -> Reaction:
        before = self.on_fire(piece)
        reaction = react(
            tags, piece.tags, piece.conditions, self.book.combinations, self.book.conditions
        )
        piece.conditions = reaction.conditions
        for combination in reaction.fired:
            self.log.append(Event("combination", piece.id, 0, combination))
        if self.on_fire(piece) and not before:
            piece.burning = 0
            self.log.append(Event("ignite", piece.id))
        return reaction

    def _burst(self, actor: Fighter, piece: Piece, burst: Burst) -> Job:
        """A explosão: Ameaça sem rolar em volta do objeto, que some. Paredes cortam a
        área, e o que ela toca reage, como outro barril (docs/06 §1)."""
        piece.gone = piece.kind == "object"
        floor = next(iter(piece.squares))[0]
        middle = _middle(sorted(piece.squares))
        squares = [
            s
            for s in self._around(piece.squares, burst.area)
            if self.grid.sight(middle, floor, center(s, 1), floor) != "blocked"
        ]
        self.log.append(Event("burst", piece.id, burst.power, str(sorted(piece.squares)[0])))
        tags = frozenset(burst.tags)
        area_set = set(squares)
        caught = [
            f
            for f in self.fighters.values()
            if f.standing and f.id not in self._hit and set(f.spot) & area_set
        ]
        self._hit |= {f.id for f in caught}
        for target in caught:
            reaction = self._combine(target, tags)
            final = burst.power + reaction.power_bonus
            defense = yield from self._react(
                target, actor, final, "body", True, squares, reaction.ignore_armor
            )
            left = 0 if defense.escaped else max(final - defense.final, 0)
            if left:
                self._afflict(target, burst.condition, left, self._wound_place(), tags)
        yield from self._touch_area(actor, squares, tags)

    def _around(self, squares: frozenset[Square], reach: int) -> list[Square]:
        floor = next(iter(squares))[0]
        columns = [s[1] for s in squares]
        rows = [s[2] for s in squares]
        return [
            (floor, column, row)
            for row in range(min(rows) - reach, max(rows) + reach + 1)
            for column in range(min(columns) - reach, max(columns) + reach + 1)
            if self.grid.inside((floor, column, row))
        ]

    def _jump(
        self,
        actor: Fighter,
        origin: Fighter,
        threat: int,
        jump: JumpTo,
        tags: frozenset[str],
        limit: LimitName,
        land: Callable[[Fighter, int], None],
    ) -> Job:
        """O raio salta para quem tem a tag, perto e à vista, com parte do Poder; de cada
        um, salta de novo. Quem já foi atingido nesta ação fica de fora (docs/06 §1)."""
        power = int(threat * jump.scale)
        if power <= 0:
            return
        floor_squares = self.book.rules.floor_squares
        near = [
            f
            for f in self.fighters.values()
            if f.standing
            and f.id not in self._hit
            and distance(origin.square, origin.side_len, f.square, f.side_len, floor_squares)
            <= jump.squares
            and jump.tag in self._present(f)
            and self.grid.sight(origin.middle, origin.square[0], f.middle, f.square[0]) != "blocked"
        ]
        self._hit |= {f.id for f in near}
        for other in near:
            self.log.append(Event("jump", other.id, power, origin.id))
            reaction = self._combine(other, tags)
            final = power + reaction.power_bonus
            defense = yield from self._react(
                other, actor, final, limit, limit == "body", other.spot, reaction.ignore_armor
            )
            land(other, 0 if defense.escaped else max(final - defense.final, 0))
            if reaction.jump is not None and not defense.escaped:
                yield from self._jump(actor, other, final, reaction.jump, tags, limit, land)

    def _join(self, target: Fighter, attacker: Fighter) -> None:
        """Quem estava de fora entra contra quem o atingiu, com o bando, e age na
        rodada seguinte."""
        side: Side = "foes" if attacker.side == "party" else "party"
        for fighter in self.fighters.values():
            same_band = bool(target.band) and fighter.band == target.band
            if not fighter.joined and (fighter is target or same_band):
                fighter.joined, fighter.side, fighter.acted = True, side, True
                self.log.append(Event("join", fighter.id, 0, side))

    def _imbued(self, actor: Fighter) -> int:
        return sum(c.level for c in actor.conditions if c.definition == self.book.rules.imbue)

    def _attack_tags(
        self, actor: Fighter, definition: ActionDef, weapon: WeaponDef
    ) -> frozenset[str]:
        """As tags da ação: o ataque, a arma e o que o En da magia pôs nela (docs/06 §1)."""
        carried = frozenset().union(
            *(c.extra_tags for c in actor.conditions if c.definition == self.book.rules.imbue)
        )
        return frozenset(definition.tags) | frozenset(weapon.tags) | carried

    def _consume_attack_boosts(self, actor: Fighter) -> None:
        """O `Mirando` soma só no próximo ataque."""
        spent = set(self.book.rules.consumed_on_attack)
        actor.conditions = tuple(c for c in actor.conditions if c.definition not in spent)

    def _fumbled(self, actor: Fighter, dice: int, power: int) -> bool:
        """A Falha Crítica vale pela rolagem de quem age, antes das Vantagens de cada alvo:
        ele recebe o tropeço, com o Nível do Poder negativo (docs/06 §2)."""
        if outcome_of(dice + power) is not Outcome.CRITICAL_FAILURE:
            return False
        level = -power_result(Outcome.CRITICAL_FAILURE, power)
        self.log.append(Event("roll", actor.id, -level, f"{dice + power}:critical_failure"))
        self._afflict(actor, self.book.rules.fumble, level)
        return True

    def _simple_roll(
        self,
        actor: Fighter,
        definition: ActionDef,
        chosen: Sequence[str] | None,
        target: Fighter | None = None,
    ) -> int:
        """Uma rolagem sem alvo que reage por ela: o Poder final, ou negativo na Falha Crítica."""
        situation = definition.situation or "strike"
        # A Condição que a ação aplica não soma na rolagem dela: sem laço.
        terms = self._terms(actor, situation, definition.tags, chosen)
        power = sum(t.value for t in terms if t.key != definition.condition)
        if target is not None:
            power += self._advantage(actor, target, definition)
        dice = self.rng.roll(self._dice(actor), SIDES)
        total = kept_sum(dice) + power
        outcome = outcome_of(total)
        final = power_result(outcome, power)
        self.log.append(Event("roll", actor.id, final, f"{definition.id}:{total}:{outcome}", dice))
        if final < 0:
            self._afflict(actor, self.book.rules.fumble, -final)
        return final

    def _wound_place(self) -> frozenset[str]:
        """O lugar do ferimento, sorteado pela tabela de `rules/combat.json`."""
        parts = self.book.rules.body_parts
        (face,) = self.rng.roll(1, sum(part.weight for part in parts))
        for part in parts:
            face -= part.weight
            if face <= 0:
                return frozenset({part.tag}) if part.tag else frozenset()
        return frozenset()

    def _attack_area(
        self, actor: Fighter, definition: ActionDef, weapon: WeaponDef, order: Order
    ) -> list[Square]:
        if definition.attack not in weapon.attacks:
            raise CombatError(f"a arma '{weapon.id}' não permite '{definition.attack}'")
        if not isinstance(order.target, tuple):
            raise CombatError("o ataque pede o canto da área")
        squares = footprint(order.target, weapon.area)
        ranged = definition.attack == "shoot"
        if order.target[0] != actor.square[0] and not ranged:
            raise CombatError("entre andares, só à distância")
        rules = self.book.rules
        if any(
            distance(actor.square, actor.side_len, s, 1, rules.floor_squares) > weapon.range
            for s in squares
        ):
            raise CombatError("a área passa do alcance da arma")
        return [
            s
            for s in squares
            if self.grid.sight(actor.middle, actor.square[0], center(s, 1), s[0]) != "blocked"
        ]

    def _targets_in(self, squares: Sequence[Square], actor: Fighter) -> list[Fighter]:
        """Quem tem qualquer quadrado na área e está na linha, aliados também (docs/09)."""
        area_set = set(squares)
        return [
            f
            for f in self.fighters.values()
            if f.standing and f is not actor and set(f.spot) & area_set and self._sees(actor, f)
        ]

    def _fighter_target(
        self, actor: Fighter, order: Order, reach: int, *, ally: bool = False
    ) -> Fighter:
        if not isinstance(order.target, str) or order.target not in self.fighters:
            raise CombatError("a ação pede um lutador")
        target = self.fighters[order.target]
        if not target.standing:
            raise CombatError(f"'{target.id}' já saiu da luta")
        if ally and target.side != actor.side:
            raise CombatError("só em si ou num aliado")
        gap = distance(
            actor.square,
            actor.side_len,
            target.square,
            target.side_len,
            self.book.rules.floor_squares,
        )
        if target is not actor and (gap > reach or not self._sees(actor, target)):
            raise CombatError(f"'{target.id}' fora do alcance ou da linha")
        return target

    def _form(self, actor: Fighter, order: Order) -> tuple[FormDef, Method]:
        if order.form is None or order.method is None:
            raise CombatError("a magia pede a Forma e o Método")
        if order.form not in actor.forms:
            raise CombatError(f"'{order.form}' não está no Grimório")
        form = self.book.forms[order.form]
        if order.method not in form.methods:
            raise CombatError(f"a Forma '{form.id}' não tem o Método '{order.method}'")
        return form, order.method

    def _helper(self, actor: Fighter, form: FormDef) -> int:
        """O melhor outro Aspecto mágico que combina com a Forma (docs/06 §14)."""
        return max(
            (
                a.level
                for a in actor.aspects
                if a.magic and a.key not in SCHOOLS and a.needs <= frozenset(form.tags)
            ),
            default=0,
        )

    def _cast_targets(
        self, actor: Fighter, form: FormDef, method: Method, order: Order
    ) -> tuple[list[Fighter], list[Square]]:
        """Os alvos pelo Método: En em si, In ao toque, Po numa área à distância."""
        definition = form.methods[method]
        if definition.reach == "self":
            return [actor], []
        if definition.reach == "touch":
            return [self._fighter_target(actor, order, self.book.rules.touch_squares)], []
        if not isinstance(order.target, tuple):
            raise CombatError("o Po pede o canto da área")
        squares = footprint(order.target, definition.area)
        rules = self.book.rules
        if any(
            distance(actor.square, actor.side_len, s, 1, rules.floor_squares) > definition.range
            for s in squares
        ):
            raise CombatError("a área passa do alcance da magia")
        middle = _middle(squares)
        floor = order.target[0]
        if self.grid.sight(actor.middle, actor.square[0], middle, floor) == "blocked":
            raise CombatError("sem linha até a área")
        # Paredes cortam a área: a explosão não atravessa a pedra (docs/06 §1).
        squares = [
            s for s in squares if self.grid.sight(middle, floor, center(s, 1), s[0]) != "blocked"
        ]
        area_set = set(squares)
        targets = [f for f in self.fighters.values() if f.standing and set(f.spot) & area_set]
        return targets, squares

    def _form_limit(self, form: FormDef, method: Method) -> LimitName:
        """O Limite que a magia ameaça: o da primeira Condição negativa da divisão."""
        for share in form.methods[method].split:
            definition = self.book.conditions[share.condition]
            if not definition.positive and definition.limit is not None:
                return definition.limit
        return "body"

    def _backfire(self, actor: Fighter, form: FormDef, method: Method, level: int) -> None:
        """Falha Crítica: a magia volta em quem a fez. O que ajudaria vira o tropeço."""
        self.log.append(Event("backfire", actor.id, level, form.id))
        for infliction in inflictions(form, method, level):
            definition = self.book.conditions[infliction.condition]
            condition = self.book.rules.fumble if definition.positive else definition.id
            self._afflict(actor, condition, infliction.level, infliction.extra_tags)


@dataclass(frozen=True)
class _Combined:
    power_bonus: int
    advantage_steps: int
    ignore_armor: bool
    item_inverted: bool
    fired: tuple[str, ...]
    jump: JumpTo | None = None


def _odds(power: int, dice: int, boost: int) -> Odds:
    """O Poder final de uma rolagem e a chance de cada um. Falha Crítica conta como 0."""
    values: dict[int, float] = {}
    for outcome, chance in outcome_odds(power, dice):
        final = max(final_power(outcome, power_result(outcome, power), boost), 0)
        values[final] = values.get(final, 0.0) + chance
    return tuple(sorted(values.items()))


def _left(threat: int, defense: Odds) -> float:
    return sum(chance * max(threat - value, 0) for value, chance in defense)


def _expected(threat: Sequence[tuple[int, float]], defense: Mapping[ReactionKind, Odds]) -> float:
    """A média do que sobra, com o alvo escolhendo a melhor Reação para cada Ameaça."""
    return sum(
        chance * min(_left(value, odds) for odds in defense.values())
        for value, chance in threat
        if value > 0
    )


def _touching(zones: Sequence[Piece]) -> dict[str, set[str]]:
    """Que zonas se tocam: um quadrado de uma ao lado, ou em cima, de um da outra."""
    grown = {
        zone.id: {
            (floor, column + dx, row + dy)
            for floor, column, row in zone.squares
            for dx in (-1, 0, 1)
            for dy in (-1, 0, 1)
        }
        for zone in zones
    }
    return {
        zone.id: {
            other.id for other in zones if other is not zone and grown[zone.id] & other.squares
        }
        for zone in zones
    }


def _with_bonus(value: int, bonus: int) -> int:
    return value + bonus if value > 0 else value


def _middle(squares: Sequence[Square]) -> tuple[float, float]:
    xs = [s[1] + 0.5 for s in squares]
    ys = [s[2] + 0.5 for s in squares]
    return sum(xs) / len(xs), sum(ys) / len(ys)
