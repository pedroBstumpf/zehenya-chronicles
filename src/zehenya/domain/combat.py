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

**A ficha na luta** (docs/06 §3, §7): os Aspectos somam pelos filtros de cada um, os
Defeitos subtraem quando as conferências deles valem, o Background soma +2 onde combina
e o item que ajuda soma o Nível. Os Aspectos do par acrescentam as Condições deles à
divisão do Poder (`Order.split`). Os itens da mochila servem às ações de Itens: tratar,
arremessar, armar armadilha; e Furtar tira Pratas de uma pessoa.
"""

import math
from collections.abc import Callable, Generator, Iterator, Mapping, Sequence
from contextlib import contextmanager
from dataclasses import dataclass, field, replace
from typing import Literal

from zehenya.domain.abilities import (
    AbilityDef,
    Effect,
    Talent,
    fatigue_index,
    grown_area,
    raised_limits,
    talents,
)
from zehenya.domain.aspects import PAIR_CAP, Aspect, Context, aspect_terms, pick_aspects
from zehenya.domain.characters import (
    AspectDef,
    BackgroundDef,
    Carried,
    Character,
    Check,
    FlawDef,
    Lasting,
)
from zehenya.domain.combat_rules import (
    ActionDef,
    BehaviorDef,
    BossCategory,
    BossesRules,
    CombatRules,
    CreatureDef,
    HiddenFlaw,
    Phase,
    Split,
    Timing,
    Trait,
    WeaponDef,
)
from zehenya.domain.combinations import Burst, Combination, JumpTo, Reaction, react
from zehenya.domain.conditions import afflict, end_round, limit_bar, treat
from zehenya.domain.death import DeathRoll, DeathRules, Mortality, death_roll
from zehenya.domain.evolution import Practice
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
from zehenya.domain.hands import HANDS, HELD, Hand, Kind, Place, draw, held, kind_of
from zehenya.domain.items import ItemDef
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
from zehenya.domain.story import StoryLabelDef

Side = Literal["party", "foes"]
ReactionKind = Literal["resist", "block", "dodge"]
# Depois de uma Falha: a Segunda Chance rola de novo o menor dado; `story` gasta 1 PE e
# rola tudo de novo, com o bônus no Poder final; `keep` fica com o que saiu.
ReplyKind = Literal["resist", "block", "dodge", "reroll", "story", "keep"]
PendingKind = Literal["reaction", "reroll"]
Winner = Literal["party", "foes", "fled"]
# Os usos do PE na luta, 1 vez por Cena cada (docs/06 §5): refazer e mudar o mundo.
StoryUse = Literal["reroll", "label"]
WORKED = (Outcome.PARTIAL, Outcome.SUCCESS, Outcome.CRITICAL_SUCCESS)
Odds = tuple[tuple[int, float], ...]

LIMITS: tuple[LimitName, ...] = ("body", "mind", "spirit")
SCHOOLS: frozenset[str] = frozenset(
    {"elementalism", "illusion", "arcanism", "conjuration", "thaumaturgy"}
)


class CombatError(ValueError):
    """A ordem não vale agora: sem ação, fora do alcance, sem linha."""


@dataclass(frozen=True)
class CombatBook:
    """Tudo o que o combate lê de `data/`. Sem `death`, quem cai não rola a Morte."""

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
    aspects: Mapping[str, AspectDef] = field(default_factory=dict)
    flaws: Mapping[str, FlawDef] = field(default_factory=dict)
    backgrounds: Mapping[str, BackgroundDef] = field(default_factory=dict)
    items: Mapping[str, ItemDef] = field(default_factory=dict)
    abilities: Mapping[str, AbilityDef] = field(default_factory=dict)
    background_bonus: int = 2
    species: Mapping[str, tuple[str, ...]] = field(default_factory=dict)
    death: DeathRules | None = None
    story_labels: Mapping[str, StoryLabelDef] = field(default_factory=dict)


@dataclass(frozen=True)
class Weapon:
    """Uma arma na mão de alguém: o tipo e o Nível do item, que reforça o Poder final.
    `item`: a Carta de Item de onde ela veio, nos personagens."""

    id: str
    level: int = 0
    item: str | None = None


@dataclass(frozen=True)
class Help:
    """Um Rótulo de item equipado que ajuda a conseguir: soma o Nível nas situações dele."""

    key: str
    level: int
    situations: frozenset[Situation]


@dataclass
class Stock:
    """Um item na mochila durante a luta; `uses`, o que resta de um Kit. `equipped`: a
    armadura ou o amuleto em uso; `hand` e `bar`: onde está, como na ficha (docs/06 §7)."""

    item: str
    uses: int | None = None
    equipped: bool = False
    hand: Hand | None = None
    bar: int | None = None

    @property
    def place(self) -> Place:
        return Place(self.hand, self.bar)


@dataclass(frozen=True)
class Trap:
    """Uma armadilha armada: quem é do outro lado e pisa nela recebe a Ameaça (docs/06 §9).
    `applies`: as Condições dos Aspectos de quem a armou."""

    squares: frozenset[Square]
    power: int
    condition: str
    side: "Side"
    owner: str
    applies: tuple[str, ...] = ()


@dataclass
class BossState:
    """O chefe na luta: em que Fase está, quanto do Limite dela já encheu e os turnos.

    `traits`: as Características Lendárias; `wear`, os Níveis que cada uma já recebeu, e
    `broken`, as quebradas. `flaws`: os Defeitos escondidos; `known`, os que o grupo já
    descobriu. `lair`: os Rótulos do Covil; `lair_used`, se já criou um nesta rodada, e
    `lair_next`, qual vem depois."""

    category: BossCategory
    phases: tuple[Phase, ...]
    phase: int = 0
    progress: int = 0
    limit: int = 0
    turns: int = 0
    legendary: int = 0
    traits: tuple[Trait, ...] = ()
    wear: dict[str, int] = field(default_factory=dict)
    broken: set[str] = field(default_factory=set)
    flaws: tuple[HiddenFlaw, ...] = ()
    known: set[str] = field(default_factory=set)
    lair: tuple[StoryLabelDef, ...] = ()
    lair_used: bool = False
    lair_next: int = 0

    def trait(self, trait_id: str) -> Trait | None:
        """A Característica Lendária ainda inteira com este id."""
        if trait_id in self.broken:
            return None
        return next((t for t in self.traits if t.id == trait_id), None)


@dataclass
class Fighter:
    """Quem luta. As definições ficam no `CombatBook`; aqui, só o que muda na luta.

    Habilidades (docs/06 §4): `talents`, as da ficha; `quick`, as ações da Rapidez que
    sobram no turno, por Aspecto; `used`, os usos na Cena das que têm limite, por id, e os
    do PE (`story.reroll`, `story.label`); `guarded`, as Salvaguardas nesta rodada.

    Morte (docs/06 §15): `story_points`, os PE da ficha; `death`, a Rolagem de Morte de quem
    chegou a 0; `blow`, as tags da Condição que o derrubou, para sortear a Cicatriz.
    """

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
    flaws: tuple[tuple[str, int], ...] = ()
    backgrounds: tuple[str, ...] = ()
    helps: tuple[Help, ...] = ()
    worn: frozenset[str] = frozenset()
    gear_tags: frozenset[str] = frozenset()
    bag: list[Stock] = field(default_factory=list)
    moved: bool = False
    done: list[str] = field(default_factory=list)
    last_attacker: str | None = None
    robbed: bool = False
    learning: tuple[Aspect, ...] = ()
    talents: tuple[Talent, ...] = ()
    quick: dict[str, int] = field(default_factory=dict)
    used: dict[str, int] = field(default_factory=dict)
    guarded: int = 0
    story_points: int = 0
    death: DeathRoll | None = None
    blow: frozenset[str] = frozenset()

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
    creature: CreatureDef,
    fighter_id: str,
    square: Square,
    side: Side = "foes",
    known: frozenset[str] = frozenset(),
) -> Fighter:
    """Um lutador a partir de uma criatura de `data/creatures/`. Do chefe, as
    Características Lendárias já reforçam a arma e a armadura; `known`: os Defeitos
    escondidos que o grupo já descobriu."""
    boss = None
    weapon, armor = creature.weapon.level, creature.armor
    if creature.boss is not None:
        definition = creature.boss
        boss = BossState(
            definition.category,
            definition.phases,
            traits=definition.traits,
            flaws=definition.flaws,
            known={f.id for f in definition.flaws if f.id in known},
            lair=definition.lair,
        )
        weapon += sum(t.weapon for t in definition.traits)
        armor += sum(t.armor for t in definition.traits)
    return Fighter(
        id=fighter_id,
        side=side,
        size=creature.size,
        square=square,
        limits=dict(creature.limits),
        aspects=tuple(Aspect(a.name_key, a.level, frozenset(a.supports)) for a in creature.aspects),
        weapons=(Weapon(creature.weapon.id, weapon),),
        armor=armor,
        shield=creature.shield,
        tags=frozenset(creature.tags),
        behavior=creature.behavior,
        name_key=creature.name_key,
        boss=boss,
    )


def fighter_from_character(character: Character, book: CombatBook, square: Square) -> Fighter:
    """Um personagem do grupo, pela ficha (docs/06 §3, §7). As Escolas de Magia viram o
    Nível de cada Escola; a armadura e o amuleto em uso dão a armadura e o que ajuda. O que
    as mãos seguram fica na mochila (`bag`) e vale na hora, pela mão de cada ação. Os
    Aspectos novos em Treino vêm em `learning`, no Nível 0: não somam, mas treinam onde
    apoiariam (docs/06 §5). As Habilidades vêm em `talents`, e as de Limite já somam."""
    aspects: list[Aspect] = []
    schools: dict[School, int] = {}
    for trait in character.aspects():
        definition = book.aspects[trait.id]
        if definition.school is not None:
            schools[definition.school] = trait.level
            continue
        aspects.append(_aspect(definition, trait.level))
    known = {trait.id for trait in character.aspects()}
    found = talents(
        character.abilities, {t.id: t.level for t in character.aspects()}, book.abilities
    )
    learning = tuple(
        _aspect(book.aspects[slot.aspect], 0)
        for theme in character.themes
        for slot in theme.training
        if slot.aspect is not None
        and slot.aspect not in known
        and book.aspects[slot.aspect].school is None
    )
    armor, helps, worn, gear = 0, [], set(), set()
    for carried in character.items:
        item = book.items[carried.item]
        if not carried.equipped or item.slot not in ("armor", "amulet"):
            continue
        gear |= set(item.tags)
        helps += [Help(h.name_key, h.level, frozenset(h.situations)) for h in item.helps()]
        if item.slot == "armor":
            worn.add(item.slot)
            armor += item.boost()
    return Fighter(
        id=character.id,
        side="party",
        size=character.size,
        square=square,
        limits=raised_limits(character.limits, found),
        aspects=tuple(aspects),
        armor=armor,
        tags=frozenset(book.species.get(character.species, ())),
        conditions=tuple(lasting.condition() for lasting in character.conditions),
        schools=schools,
        forms=frozenset(character.forms),
        behavior="hunter",
        player=True,
        flaws=tuple((t.id, t.level) for t in character.flaws()),
        backgrounds=tuple(pick.id for pick in character.backgrounds),
        helps=tuple(helps),
        worn=frozenset(worn),
        gear_tags=frozenset(gear),
        bag=[Stock(c.item, c.uses, c.equipped, c.hand, c.bar) for c in character.items],
        learning=learning,
        talents=found,
        story_points=character.story_points,
    )


def _aspect(definition: AspectDef, level: int) -> Aspect:
    return Aspect(
        definition.name_key,
        level,
        magic=definition.magic,
        filtered=definition.supports,
        applies=definition.applies,
        adds=frozenset(definition.adds),
        id=definition.id,
    )


def sheet_after(character: Character, fighter: Fighter, book: CombatBook) -> Character:
    """A ficha depois da luta: o que resta na mochila, onde cada item ficou, os PE e as
    Condições que duram. As passageiras acabam com a luta, até o relógio chegar (F3-01). Quem
    caiu e não morreu volta com 1 no Limite que alcançou."""
    defs = book.conditions
    kept = [c for c in fighter.conditions if defs[c.definition].duration != "fades"]
    limit = fighter.out_limit if fighter.out == "down" else None
    if limit is not None:
        bar = limit_bar(limit, fighter.limits[limit], tuple(kept), defs)
        excess = bar.used - bar.cap + 1
        for index in range(len(kept) - 1, -1, -1):
            definition = defs[kept[index].definition]
            if excess <= 0:
                break
            if definition.limit != limit or definition.positive or not definition.affects_bar:
                continue
            spent = min(excess, kept[index].level)
            excess -= spent
            kept = list(treat(tuple(kept), index, spent))
    items = [
        Carried(item=s.item, uses=s.uses, equipped=s.equipped, hand=s.hand, bar=s.bar)
        for s in fighter.bag
    ]
    return character.model_copy(
        update={
            "conditions": tuple(Lasting.of(c) for c in kept),
            "items": tuple(items),
            "story_points": fighter.story_points,
        }
    )


@dataclass(frozen=True)
class Order:
    """Uma ação pedida. `target` é um quadrado (o canto da área, ou para onde andar) ou o id
    de um lutador. `aspects`: a troca do par pelo jogador. `split`: como o Poder se divide
    entre a Condição da ação e as dos Aspectos. `item`: o lugar do item na mochila; na luta,
    só o das mãos e da barra. `hand`: a mão que age (Z ou X): o golpe usa a arma dela, e o
    que ela segura ajuda (docs/06 §7). `enlarge`: a magia com Engrandecer (docs/06 §4).
    `aim`: a Característica Lendária do chefe que o golpe mira (docs/09, "Chefes")."""

    action: str
    target: Square | str | None = None
    form: str | None = None
    method: Method | None = None
    power: int = 0
    aspects: tuple[str, ...] | None = None
    split: Split = "half"
    item: int | None = None
    hand: Hand | None = None
    enlarge: bool = False
    aim: str | None = None


@dataclass(frozen=True)
class Pending:
    """Um personagem do jogador precisa escolher fora da vez dele.

    `kind` "reaction": reagir a uma Ameaça de `threat`. `pierce`: o Poder da Reação que a
    Precisão de quem ataca ignora; `bare`, também os itens. `guards`: os aliados que podem
    reagir no lugar (Salvaguarda). `kind` "reroll": a rolagem dele deu Falha, e a Segunda
    Chance pode rolar de novo o menor dado (`dice`, o que saiu; `total`, a soma).
    """

    target: str
    attacker: str
    threat: int
    limit: LimitName
    options: tuple[ReplyKind, ...]
    ignore_armor: bool = False
    penalty: int = 0
    kind: PendingKind = "reaction"
    pierce: int = 0
    bare: bool = False
    guards: tuple[str, ...] = ()
    dice: tuple[int, ...] = ()
    total: int = 0


@dataclass(frozen=True)
class Reply:
    """A Reação escolhida e o grau do teste de tempo (ADR-0014): o domínio nunca vê segundos.
    `hand`: com que mão bloqueia ou apara; o que ela segura ajuda (o escudo). `guard`: o
    aliado que reage no lugar e recebe o que sobra (Salvaguarda). Na Segunda Chance, `kind`
    é `reroll` ou `keep`."""

    kind: ReplyKind
    timing: Timing | None = None
    hand: Hand | None = None
    guard: str | None = None


@dataclass(frozen=True)
class Event:
    """Uma linha do registro da luta, para a tela e os testes.

    `kind`: `roll`, `reaction`, `condition`, `combination`, `move`, `push`, `fall`,
    `down`, `fled`, `phase`, `drain`, `backfire`; do cenário, `ignite` (pegou fogo),
    `burnt` (o fogo acabou), `burst` (explodiu, com a Ameaça), `jump` (o raio saltou,
    com o Poder; `detail` diz de quem) e `join` (entrou na luta; `detail`, o lado).
    `dice`: os dados rolados, nas rolagens (`roll`, `reaction`), para a tela mostrar.
    Dos itens: `treat` (tratou; `detail`, a Condição), `trap` (armou, com o Poder),
    `spring` (pisou na armadilha) e `steal` (furtou, com as Pratas; `detail`, de quem).
    Das Habilidades: `counter` (o Contra-Ataque, com o Nível; `detail`, em quem), `reroll`
    (a Segunda Chance, com o dado novo), `surprise` (a Ação Surpresa) e `guard` (reagiu no
    lugar de `detail`). Da Morte e do PE: `death` (a Rolagem de Morte, com os Pontos de
    Sorte; `detail`, o que deram), `story_reroll` (refez a rolagem com 1 PE) e `story` (criou
    o Rótulo `detail`, com o Nível). Do chefe: `lair` (o Covil criou o Rótulo `detail`, com
    o Nível), `wear` (a Característica `detail` recebeu os Níveis), `broken` (ela quebrou)
    e `weakness` (o Defeito escondido `detail` foi descoberto).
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
    """O que a Reação deu. `aspects`: os ids do par que rolou (o Contra-Ataque lê);
    `receiver`: quem reagiu no lugar do alvo e recebe o que sobra (Salvaguarda)."""

    final: int
    escaped: bool = False
    dice: tuple[int, ...] = ()
    aspects: frozenset[str] = frozenset()
    receiver: str | None = None


@dataclass(frozen=True)
class ReactionRow:
    """O que uma Reação deixa no alvo, para a barra: em cada grau, os Níveis que ficam e
    a chance. `unharmed`: a chance de não receber nada. Já conta o cansaço. `hand`: a mão
    que bloqueia, no bloqueio de quem tem mãos."""

    kind: ReactionKind
    left: tuple[tuple[Outcome, int, float], ...]
    unharmed: float
    hand: Hand | None = None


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
Roll = Generator[Pending, Reply, tuple[tuple[int, ...], int, int]]
Final = Generator[Pending, Reply, int]


class Battle:
    """Uma luta. Muda com as ordens; o mesmo `Rng` e as mesmas ordens repetem a luta.
    `mortality`: na Branda, a Rolagem de Morte não mata (docs/06 §15). `exits`: as saídas do
    mapa e as que a Rota de Fuga criou."""

    def __init__(
        self,
        fighters: Sequence[Fighter],
        grid: CombatGrid,
        book: CombatBook,
        rng: Rng,
        *,
        surprised: Side | None = None,
        mortality: Mortality = "normal",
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
        self._undo: tuple[Square, int, bool, dict[str, int]] | None = None
        self.traps: list[Trap] = []
        self.silver = 0
        self.practices: list[Practice] = []
        self.mortality: Mortality = mortality
        self.exits: set[Square] = set(grid.exits)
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
        """Começa o turno de um lutador do lado da vez: duas ações, menos as perdidas, e
        as da Rapidez, que só servem a uma ação com o Aspecto dela."""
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
        fighter.quick = {t.aspect: t.value for t in fighter.talents if t.effect == "extra_action"}
        fighter.lost_actions = 0
        fighter.free_move = free_move
        fighter.move_left, fighter.moving = 0, False
        fighter.moved, fighter.done = False, []
        self.active = fighter_id

    def end_turn(self) -> None:
        """Fecha o turno: o chão que queima pega quem ficou nele; a vez passa ao outro lado."""
        if self.pending:
            raise CombatError("há uma Reação pendente")
        if self.active is None:
            raise CombatError("ninguém está agindo")
        fighter = self.fighters[self.active]
        fighter.actions = 0
        fighter.quick = {}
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
        if not set(fighter.spot) & self.exits:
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

    def surprise(self, fighter_id: str) -> None:
        """A Ação Surpresa (docs/06 §4): uma ação fora do turno, entre os turnos dos outros,
        como a Ação Lendária. Gasta um uso da Cena."""
        fighter = self.fighters[fighter_id]
        if self.active or self.pending or self.winner:
            raise CombatError("a Ação Surpresa espera o fim do turno")
        talent = self._talent(fighter, "out_of_turn")
        if talent is None or not self.uses_left(fighter_id, "out_of_turn"):
            raise CombatError(f"'{fighter_id}' não tem Ação Surpresa agora")
        if not fighter.standing or not fighter.joined:
            raise CombatError(f"'{fighter_id}' está fora da luta")
        fighter.used[talent.ability.id] = fighter.used.get(talent.ability.id, 0) + 1
        self._interrupt = True
        self.active = fighter_id
        fighter.actions, fighter.free_move, fighter.move_left, fighter.moving = 1, False, 0, False
        fighter.quick = {}
        self.log.append(Event("surprise", fighter_id))

    def tell(self, label_id: str, target: Square | str | None = None) -> None:
        """Mudar o mundo (docs/06 §5): quem age gasta 1 PE, sem gastar ação, e rola com os
        dois melhores Aspectos; o Poder final vira o Nível do Rótulo (`domain/story.py`).
        `target`: o lutador do `condition`, ou o canto da área do `zone` e do `trap`."""
        if self.pending or self.winner:
            raise CombatError("a luta espera uma Reação" if self.pending else "a luta acabou")
        actor = self._actor()
        label = self.book.story_labels.get(label_id)
        if label is None or label.effect is None:
            raise CombatError(f"o Rótulo '{label_id}' não cabe agora")
        if not self.story_left(actor.id, "label"):
            raise CombatError(f"'{actor.id}' não pode gastar PE agora")
        place = self._story_place(actor, label, target)
        job = self._story(actor, label, place)
        self._job = job
        try:
            self._step(job, None)
        except CombatError:
            self._job = None
            raise

    def lair(self, boss_id: str, target: Square | str | None = None) -> None:
        """O Covil (docs/09, "Chefes"): uma vez por rodada, na vez do chefe e sem gastar
        ação, ele rola com o melhor Aspecto, e o Poder final vira o Nível do Rótulo seguinte
        da lista. A armadilha do Covil cai na hora em quem está embaixo. `target`: o
        lutador do `condition`, ou o canto da área do `zone` e do `trap`."""
        label = self.lair_label(boss_id)
        if label is None:
            raise CombatError(f"'{boss_id}' não pode usar o Covil agora")
        boss = self.fighters[boss_id]
        state = boss.boss
        if state is None:
            raise CombatError(f"'{boss_id}' não é chefe")
        # Gasto antes de conferir o lugar: um lugar ruim perde o Covil da rodada.
        state.lair_used = True
        state.lair_next += 1
        reach = max(self.grid.columns, self.grid.rows)
        place = self._story_place(boss, label, target, reach)
        self._job = self._lair(boss, label, place)
        self._step(self._job, None)

    def lair_label(self, boss_id: str) -> StoryLabelDef | None:
        """O Rótulo que o Covil cria agora; None se o chefe não pode usá-lo."""
        boss = self.fighters[boss_id]
        state = boss.boss
        if state is None or not state.lair or state.lair_used or not boss.standing:
            return None
        if self.active != boss_id or self.pending or self.winner:
            return None
        return state.lair[state.lair_next % len(state.lair)]

    def loot(self) -> list[str]:
        """Os itens das Características Lendárias inteiras dos chefes vencidos (docs/09):
        quebrar uma deixa a luta mais fácil, mas ela se perde."""
        if self.winner != "party":
            return []
        return [
            trait.loot
            for fighter in self.fighters.values()
            if fighter.boss is not None and fighter.out == "down"
            for trait in fighter.boss.traits
            if trait.loot is not None and trait.id not in fighter.boss.broken
        ]

    # --- O que a tela e a IA leem ---------------------------------------------------

    def story_left(self, fighter_id: str, use: StoryUse) -> bool:
        """O personagem do jogador tem PE e ainda não o usou assim nesta Cena."""
        fighter = self.fighters[fighter_id]
        used = fighter.used.get(f"story.{use}", 0)
        return fighter.player and fighter.story_points > 0 and not used

    def story_power(self, fighter_id: str) -> int:
        """O Poder de mudar o mundo: os dois melhores Aspectos, Escolas incluídas."""
        fighter = self.fighters[fighter_id]
        levels = sorted((*(a.level for a in fighter.aspects), *fighter.schools.values()))
        return sum(levels[-2:])

    def uses_left(self, fighter_id: str, effect: Effect) -> int:
        """Os usos que sobram na Cena de uma Habilidade com limite: Ação Surpresa e Segunda
        Chance. Sem a Habilidade, 0."""
        fighter = self.fighters[fighter_id]
        talent = self._talent(fighter, effect)
        if talent is None:
            return 0
        return max(talent.value - fighter.used.get(talent.ability.id, 0), 0)

    def actions_left(self, fighter_id: str) -> int:
        """As ações do turno e as da Rapidez que sobram."""
        fighter = self.fighters[fighter_id]
        return fighter.actions + sum(fighter.quick.values())

    def can_enlarge(self, fighter_id: str, form_id: str, method: Method) -> bool:
        """A magia pode crescer com Engrandecer: tem área e a Habilidade na Escola ou no
        Aspecto que ajuda."""
        actor, form = self.fighters[fighter_id], self.book.forms[form_id]
        if form.methods[method].reach != "ranged":
            return False
        return self._talent(actor, "bigger_area", self._magic_ids(actor, form, method)) is not None

    def cast_area(self, fighter_id: str, form_id: str, method: Method, enlarge: bool) -> int:
        """O lado da área da magia; com Engrandecer, um passo maior por Nv. (docs/06 §4)."""
        actor, form = self.fighters[fighter_id], self.book.forms[form_id]
        side = form.methods[method].area
        if not enlarge:
            return side
        talent = self._talent(actor, "bigger_area", self._magic_ids(actor, form, method))
        if talent is None or form.methods[method].reach != "ranged":
            raise CombatError("Engrandecer pede a Habilidade e uma magia com área")
        return grown_area(side, talent.value)

    def guards(self, target_id: str, attacker_id: str) -> tuple[str, ...]:
        """Os aliados que podem reagir no lugar do alvo (Salvaguarda): de pé, perto, com uso
        na rodada, do jogador."""
        target = self.fighters[target_id]
        reach, floor_squares = self.book.rules.allies_squares, self.book.rules.floor_squares
        found = []
        for ally in self._standing(target.side):
            talent = self._talent(ally, "guard")
            if (
                ally is target
                or ally.id == attacker_id
                or not ally.player
                or talent is None
                or ally.guarded >= talent.value
            ):
                continue
            gap = distance(
                target.square, target.side_len, ally.square, ally.side_len, floor_squares
            )
            if gap <= reach:
                found.append(ally.id)
        return tuple(found)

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

    def reaction_rows(self, guard: str | None = None) -> list[ReactionRow]:
        """Cada Reação possível para a `pending`, com o que deixa em cada grau (docs/04,
        "Painel de Reação"). Sem o teste de tempo, que só se sabe depois. `guard`: as do
        aliado que reage no lugar (Salvaguarda), que não esquiva."""
        pending = self.pending
        if pending is None or pending.kind != "reaction":
            raise CombatError("nenhuma Reação pendente")
        attacker = self.fighters[pending.attacker]
        physical = "block" in pending.options
        target = self.fighters[guard or pending.target]
        options = self.reaction_options(guard)
        armor = 0 if pending.ignore_armor else target.armor
        threat, pierce = pending.threat, pending.pierce
        rows = []
        for kind in options:
            if physical and kind == "resist":
                left = max(threat - max(self._resist(target, armor) - pierce, 0), 0)
                rows.append(ReactionRow(kind, ((Outcome.SUCCESS, left, 1.0),), float(left == 0)))
                continue
            situation: Situation = "resist" if kind == "resist" else kind
            for hand in HANDS if kind == "block" else (None,):
                moment = _Moment(other=attacker, hand=hand, bare=pending.bare)
                power = self._sum(target, situation, (), moment)
                power += self._fatigue(target, situation, moment) + pending.penalty
                if kind == "dodge":
                    power += 2 * max(attacker.size - target.size, 0)
                boost = armor if kind == "block" else 0
                found = []
                for outcome, chance in outcome_odds(power, self._dice(target)):
                    result = power_result(outcome, power)
                    final = 0 if result < 0 else final_power(outcome, result, boost)
                    found.append((outcome, max(threat - max(final - pierce, 0), 0), chance))
                unharmed = sum(chance for _, left, chance in found if left == 0)
                rows.append(ReactionRow(kind, tuple(found), unharmed, hand))
        return rows

    def reaction_options(self, guard: str | None = None) -> tuple[ReactionKind, ...]:
        """As Reações da `pending`; com `guard`, as do aliado que reage no lugar: bloquear,
        ou resistir, sem esquivar por outro."""
        pending = self.pending
        if pending is None or pending.kind != "reaction":
            raise CombatError("nenhuma Reação pendente")
        if guard is None:
            return tuple(k for k in pending.options if k in ("resist", "block", "dodge"))
        if guard not in pending.guards:
            raise CombatError(f"'{guard}' não pode reagir no lugar")
        physical = "block" in pending.options
        return tuple(k for k in self._options(self.fighters[guard], physical) if k != "dodge")

    def reaction_forms(self, fighter_id: str) -> list[str]:
        """As Formas do Grimório que servem de Reação (um Método com `reaction`). O que
        elas fazem na Reação chega com a primeira, a Barreira (F3-09)."""
        forms = self.book.forms
        return sorted(
            form
            for form in self.fighters[fighter_id].forms
            if any(method.reaction for method in forms[form].methods.values())
        )

    def holding(self, fighter_id: str, hand: Hand) -> int | None:
        """O lugar na mochila do que a mão segura; a arma de duas mãos vale nas duas."""
        fighter = self.fighters[fighter_id]
        return held([s.place for s in fighter.bag], self._kinds(fighter), hand)

    def wielded(self, fighter_id: str, hand: Hand | None = None) -> Weapon:
        """A arma com que a mão golpeia (`_weapon`)."""
        return self._weapon(self.fighters[fighter_id], hand)

    def cast_cap(self, fighter_id: str, form_id: str, method: Method | None = None) -> int:
        """O Poder máximo dessa Forma para o lutador: a Escola mais um Aspecto mágico. O
        Poderoso na Escola ou no que ajuda conta Níveis acima (docs/06 §4)."""
        actor, form = self.fighters[fighter_id], self.book.forms[form_id]
        cap = max_power(actor.schools.get(form.school, 0), self._helper(actor, form, method))
        powerful = self._talent(actor, "raise_level", self._magic_ids(actor, form, method))
        return cap + (powerful.value if powerful is not None else 0)

    def fitting(self, order: Order, actor_id: str | None = None) -> list[str]:
        """Os Aspectos que cabem na rolagem da ordem, do que mais soma ao que menos: a troca
        do par (`▾`) escolhe entre eles (docs/04)."""
        actor = self.fighters[actor_id] if actor_id else self._actor()
        roll = self._roll_of(actor, order)
        if roll is None:
            return []
        situation, tags, moment = roll
        context = self._context(actor, tags, moment)
        picked = pick_aspects(actor.aspects, situation, context, count=len(actor.aspects))
        return [aspect.key for aspect in picked]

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
        """A escolha para a `pending`: a Reação, ou, na Segunda Chance, rolar de novo."""
        if self.pending is None or self._job is None:
            raise CombatError("nenhuma Reação pendente")
        if self.pending.kind == "reaction" and reply.kind not in ("reroll", "keep"):
            allowed: tuple[ReplyKind, ...] = self.reaction_options(reply.guard)
        else:
            allowed = self.pending.options
        if reply.kind not in allowed:
            raise CombatError(f"Reação '{reply.kind}' não cabe aqui")
        self.pending = None
        self._step(self._job, reply)

    def undo_move(self) -> None:
        """Desfaz o andar, se nada de outro tipo veio depois (docs/09, "Turnos")."""
        actor = self._actor()
        if not actor.moving or self._undo is None:
            raise CombatError("nada a desfazer")
        actor.square, actor.actions, actor.free_move, actor.quick = self._undo
        actor.move_left, actor.moving = 0, False
        self._undo = None

    def suggest(self) -> Reply:
        """A Reação que a conta sugere para a `pending`, com a mão que bloqueia melhor: a
        tela a deixa marcada. Depois da Falha, a primeira opção: a Segunda Chance, ou o PE."""
        if self.pending is None:
            raise CombatError("nenhuma Reação pendente")
        pending = self.pending
        if pending.kind == "reroll":
            return Reply(pending.options[0])
        target = self.fighters[pending.target]
        attacker = self.fighters[pending.attacker]
        physical = "block" in pending.options
        kind = self._best_reaction(
            target,
            attacker,
            pending.threat,
            physical,
            pending.ignore_armor,
            pending.penalty,
            pending.pierce,
            pending.bare,
        )
        hand = self._block_hand(target, _Moment(other=attacker)) if kind == "block" else None
        return Reply(kind, hand=hand)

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
        if definition.kind in ("attack", "throw"):
            return self._preview_attack(actor, definition, order)
        if definition.kind in ("push", "steal", "use_item", "trap", "defend", "aim"):
            return self._preview_simple(actor, definition, order)
        if definition.kind == "talk":
            return self._preview_talk(actor, definition, order)
        if definition.kind == "cast":
            return self._preview_cast(actor, order)
        return []

    def defense_odds(
        self,
        target: Fighter,
        attacker: Fighter,
        physical: bool,
        ignore_armor: bool = False,
        penalty: int = 0,
        pierce: int = 0,
        bare: bool = False,
    ) -> dict[ReactionKind, Odds]:
        """O Poder final de cada Reação possível, com a chance: a prévia e a IA usam.
        `pierce` e `bare`: o que a Precisão de quem ataca tira."""
        options: dict[ReactionKind, Odds] = {}
        armor = 0 if ignore_armor or bare else target.armor
        dice = self._dice(target)
        moment = _Moment(other=attacker, bare=bare)
        if not physical:
            power = self._sum(target, "resist", (), moment)
            power += self._fatigue(target, "resist", moment) + penalty
            options["resist"] = _pierced(_odds(power, dice, 0), pierce)
            return options
        if target.armor and not ignore_armor and not bare:
            options["resist"] = ((max(self._resist(target, armor) - pierce, 0), 1.0),)
        hand = self._block_hand(target, moment)
        held = replace(moment, hand=hand)
        block = self._sum(target, "block", (), held) + self._fatigue(target, "block", held)
        options["block"] = _pierced(_odds(block + penalty, dice, armor), pierce)
        dodge = self._sum(target, "dodge", (), moment) + self._fatigue(target, "dodge", moment)
        dodge += penalty + advantage_bonus(0, cap=0, size_steps=max(attacker.size - target.size, 0))
        options["dodge"] = _pierced(_odds(dodge, dice, 0), pierce)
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
                yield from self._spring(actor)
            case "swap_weapon":
                self._swap(actor, order)
            case "attack":
                yield from self._attack(actor, definition, order)
            case "push":
                yield from self._push(actor, definition, order)
            case "defend" | "aim":
                yield from self._boost(actor, definition, order)
            case "talk":
                yield from self._talk(actor, definition, order)
            case "inspire":
                yield from self._inspire(actor, definition, order)
            case "break_free":
                yield from self._break_free(actor, definition, order)
            case "cast":
                yield from self._cast(actor, order)
            case "use_item":
                yield from self._use_item(actor, definition, order)
            case "throw":
                yield from self._throw(actor, definition, order)
            case "trap":
                yield from self._set_trap(actor, definition, order)
            case "steal":
                yield from self._steal(actor, definition, order)
        actor.done.append(definition.id)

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
            self._undo = (actor.square, actor.actions, actor.free_move, dict(actor.quick))
            if actor.free_move:
                actor.free_move = False
            else:
                self._spend(actor, order)
        actor.square = order.target
        actor.move_left = budget - found[order.target]
        actor.moving = actor.moved = True
        self.log.append(Event("move", actor.id, found[order.target], str(order.target)))

    def _swap(self, actor: Fighter, order: Order) -> None:
        """Trocar a arma: passa uma arma ou o escudo da barra para a mão, e o que ela
        segurava fica no espaço dele (`hands.draw`)."""
        if order.item is None or not 0 <= order.item < len(actor.bag):
            raise CombatError("trocar a arma pede um item da barra")
        kinds = self._kinds(actor)
        if actor.bag[order.item].bar is None or kinds[order.item] not in HELD:
            raise CombatError("trocar a arma pede uma arma ou escudo da barra")
        self._spend(actor, order)
        places = draw([s.place for s in actor.bag], kinds, order.item)
        for stock, place in zip(actor.bag, places, strict=True):
            stock.hand, stock.bar = place.hand, place.bar

    def _attack(self, actor: Fighter, definition: ActionDef, order: Order) -> Job:
        wielded = self._weapon(actor, order.hand)
        weapon = self.book.weapons[wielded.id]
        squares = self._area(actor, order, weapon.area, weapon.range, definition.attack == "shoot")
        if definition.attack not in weapon.attacks:
            raise CombatError(f"a arma '{weapon.id}' não permite '{definition.attack}'")
        if order.aim is not None and not any(
            t.boss is not None and t.boss.trait(order.aim) for t in self._targets_in(squares, actor)
        ):
            raise CombatError(f"nenhum chefe na área tem '{order.aim}' inteira")
        self._spend(actor, order)
        tags = self._attack_tags(actor, definition, weapon)
        condition = definition.condition or ""
        yield from self._strike(actor, definition, order, squares, tags, condition, wielded.level)

    def _strike(
        self,
        actor: Fighter,
        definition: ActionDef,
        order: Order,
        squares: list[Square],
        tags: frozenset[str],
        condition: str,
        item_level: int,
    ) -> Job:
        """Um golpe ou disparo numa área: um lançamento, e cada alvo reage por si. Os
        Aspectos do par levam as tags deles e acrescentam as Condições à divisão."""
        targets = self._targets_in(squares, actor)
        situation = definition.situation or "strike"
        moment = _Moment(definition.id, attacking=True, hand=order.hand)
        picked = self._picked(actor, situation, tags, order.aspects, moment)
        tags = tags | frozenset().union(*(aspect.adds for aspect in picked))
        base = self._terms(actor, situation, tags, order.aspects, moment)
        boosts = item_level + self._imbued(actor)
        dice, bonus, lift = yield from self._roll(actor, sum(t.value for t in base))
        precision = self._talent(actor, "pierce", frozenset(a.id for a in picked))
        if self._fumbled(actor, kept_sum(dice) + bonus, sum(t.value for t in base)):
            if targets:
                self._practice(actor, picked, Outcome.CRITICAL_FAILURE, situation, tags, moment)
            self._consume_attack_boosts(actor)
            return

        def land(target: Fighter, left: int) -> None:
            if left:
                self._afflict(target, condition, left, self._wound_place(), tags)

        self._hit |= {t.id for t in targets}
        outcomes: list[Outcome] = []
        for target in targets:
            aimed = replace(moment, other=target)
            terms = self._terms(actor, situation, tags, order.aspects, aimed)
            reaction = self._combine(target, tags)
            power = sum(t.value for t in terms) + self._advantage(actor, target, definition)
            power += self._steps_bonus(reaction.advantage_steps)
            total = kept_sum(dice) + power + bonus
            outcome = outcome_of(total)
            outcomes.append(outcome)
            result = power_result(outcome, power)
            boost = boosts - 2 * item_level if reaction.item_inverted else boosts
            final = final_power(outcome, result, boost + lift)
            if final > 0:
                final += reaction.power_bonus
            self.log.append(Event("roll", actor.id, final, f"{target.id}:{total}:{outcome}", dice))
            if final <= 0:
                continue
            self._discover(actor, target, tags)
            defense = yield from self._react(
                target,
                actor,
                final,
                "body",
                True,
                squares,
                reaction.ignore_armor,
                precision=precision,
                guardable=True,
            )
            left = 0 if defense.escaped else max(final - defense.final, 0)
            chosen = self._picked(actor, situation, tags, order.aspects, aimed)
            receiver = self.fighters[defense.receiver] if defense.receiver else target
            if order.aim and receiver.boss is not None and receiver.boss.trait(order.aim):
                self._wear(receiver, order.aim, left)
            else:
                self._land(actor, receiver, left, condition, chosen, order.split, tags, wound=True)
            if not defense.escaped:
                self._counter(receiver, actor, defense, final, condition)
            if reaction.jump is not None and not defense.escaped:
                yield from self._jump(actor, target, final, reaction.jump, tags, "body", land)
        if outcomes:
            self._practice(actor, picked, _best(outcomes), situation, tags, moment)
        yield from self._touch_area(actor, squares, tags)
        self._consume_attack_boosts(actor)

    def _land(
        self,
        actor: Fighter,
        target: Fighter,
        left: int,
        condition: str,
        picked: Sequence[Aspect],
        split: Split,
        tags: frozenset[str],
        *,
        wound: bool = False,
    ) -> None:
        """O que sobra da Reação vira a Condição da ação e as dos Aspectos do par
        (docs/06 §2, "Dividir o Poder"): metade e metade, a não ser que o jogador escolha
        tudo num lado. Sem Condição de Aspecto, tudo vai para a da ação."""
        if left <= 0:
            return
        present = self._present(target)
        applies = [
            applied
            for aspect in picked
            for applied in aspect.applies
            if not applied.only_if or present & set(applied.only_if)
        ]
        first, second = left, 0
        if applies:
            first = {"first": left, "half": (left + 1) // 2, "second": 0}[split]
            second = left - first
        if first:
            place = self._wound_place() if wound else frozenset()
            self._afflict(target, condition, first, place, tags)
        if not second:
            return
        for applied in applies:
            for recipient in self._recipients(actor, target, applied.to):
                self._afflict(recipient, applied.condition, second, frozenset(), tags)

    def _recipients(self, actor: Fighter, target: Fighter, to: str) -> list[Fighter]:
        if to == "target":
            return [target]
        if to == "self":
            return [actor]
        reach, floor_squares = self.book.rules.allies_squares, self.book.rules.floor_squares
        return [
            ally
            for ally in self._standing(actor.side)
            if ally is not actor
            and distance(actor.square, actor.side_len, ally.square, ally.side_len, floor_squares)
            <= reach
        ]

    def _push(self, actor: Fighter, definition: ActionDef, order: Order) -> Job:
        target = self._fighter_target(actor, order, definition.range)
        self._spend(actor, order)
        self._hit.add(target.id)
        tags = frozenset(definition.tags)
        moment = _Moment(definition.id, other=target, attacking=True, hand=order.hand)
        power = sum(t.value for t in self._terms(actor, "strike", tags, order.aspects, moment))
        power += self._advantage(actor, target, definition)
        dice, bonus, lift = yield from self._roll(actor, power)
        roll_total = kept_sum(dice) + power + bonus
        outcome = outcome_of(roll_total)
        final = final_power(outcome, power_result(outcome, power), lift)
        self.log.append(Event("roll", actor.id, final, f"{target.id}:{roll_total}:{outcome}", dice))
        picked = self._picked(actor, "strike", tags, order.aspects, moment)
        self._practice(actor, picked, outcome, "strike", tags, moment)
        precision = self._talent(actor, "pierce", frozenset(a.id for a in picked))
        if final < 0:
            self._afflict(actor, self.book.rules.fumble, -final)
        if final > 0:
            defense = yield from self._react(
                target, actor, final, "body", True, target.spot, precision=precision
            )
            left = 0 if defense.escaped else max(final - defense.final, 0)
            if left:
                self._shove(target, actor.middle, left)
                yield from self._spring(target)
        self._consume_attack_boosts(actor)

    def _boost(self, actor: Fighter, definition: ActionDef, order: Order) -> Job:
        """Preparar defesa e Mirar: o Poder final vira a Condição em si ou num aliado."""
        target = actor
        if definition.kind == "defend" and isinstance(order.target, str):
            target = self._fighter_target(actor, order, definition.range, ally=True)
        self._spend(actor, order)
        moment = _Moment(definition.id, hand=order.hand)
        final = yield from self._simple_roll(actor, definition, order.aspects, moment=moment)
        if final > 0:
            self._afflict(target, definition.condition or "", final)

    def _talk(self, actor: Fighter, definition: ActionDef, order: Order) -> Job:
        target = self._fighter_target(actor, order, definition.range)
        self._spend(actor, order)
        self._hit.add(target.id)
        condition = self.book.conditions[definition.condition or ""]
        limit = condition.limit or "mind"
        moment = _Moment(definition.id, other=target, attacking=True, limit=limit)
        final = yield from self._simple_roll(
            actor, definition, order.aspects, target, moment=moment
        )
        if final <= 0:
            return
        tags = frozenset(definition.tags)
        picked = self._picked(actor, definition.situation or "talk", tags, order.aspects, moment)
        precision = self._talent(actor, "pierce", frozenset(a.id for a in picked))
        defense = yield from self._react(
            target, actor, final, limit, False, target.spot, precision=precision, guardable=True
        )
        left = max(final - defense.final, 0)
        receiver = self.fighters[defense.receiver] if defense.receiver else target
        self._land(actor, receiver, left, condition.id, picked, order.split, tags)

    def _inspire(self, actor: Fighter, definition: ActionDef, order: Order) -> Job:
        self._spend(actor, order)
        final = yield from self._simple_roll(actor, definition, None)
        if final <= 0:
            return
        rules = self.book.rules
        for ally in self._standing(actor.side):
            near = distance(
                actor.square, actor.side_len, ally.square, ally.side_len, rules.floor_squares
            )
            if ally is not actor and near <= definition.range and self._sees(actor, ally):
                self._afflict(ally, definition.condition or "", final)

    def _break_free(self, actor: Fighter, definition: ActionDef, order: Order) -> Job:
        held = [i for i, c in enumerate(actor.conditions) if self._tags_of(c) & self._hold_tags()]
        if not held:
            raise CombatError("nada prende")
        self._spend(actor, order)
        final = yield from self._simple_roll(actor, definition, None)
        if final > 0:
            worst = max(held, key=lambda i: actor.conditions[i].level)
            actor.conditions = treat(actor.conditions, worst, final)

    # --- Itens (docs/06 §4, §7, §9) -------------------------------------------------

    def _use_item(self, actor: Fighter, definition: ActionDef, order: Order) -> Job:
        """Usar item: a poção trata sem rolar; o Kit rola *tratar* e gasta um uso. Em si
        ou num aliado a até `range` quadrados, na pior Condição que o item trata. Com o
        Curador no par, o Kit que deu certo trata mais o Nível do Aspecto (docs/06 §4)."""
        stock, item, patient, index = self._patient(actor, definition, order)
        self._spend(actor, order)
        power = item.treats.power if item.treats is not None else None
        if power is None:
            roll = self._roll_of(actor, order)
            situation_tags = roll[1] if roll else frozenset(definition.tags)
            moment = _Moment(definition.id, other=patient if patient is not actor else None)
            power = yield from self._simple_roll(
                actor, definition, order.aspects, tags=situation_tags, moment=moment
            )
            situation = definition.situation or "treat"
            picked = self._picked(actor, situation, situation_tags, order.aspects, moment)
            healer = self._talent(actor, "healer", frozenset(a.id for a in picked))
            if power > 0 and healer is not None:
                power += healer.scaled
        self._consume(actor, stock)
        if power > 0:
            condition = patient.conditions[index].definition
            patient.conditions = treat(patient.conditions, index, power)
            self.log.append(Event("treat", patient.id, power, condition))

    def _patient(
        self, actor: Fighter, definition: ActionDef, order: Order
    ) -> tuple[Stock, ItemDef, Fighter, int]:
        """O item, quem recebe (si ou um aliado perto) e a Condição que ele trata."""
        stock, item = self._stock(actor, order)
        if item.treats is None:
            raise CombatError(f"'{item.id}' não se usa na luta")
        patient = actor
        if isinstance(order.target, str) and order.target != actor.id:
            patient = self._fighter_target(actor, order, definition.range, ally=True)
        index = self._worst(patient, item.treats.tags)
        if index is None:
            raise CombatError("nada a tratar")
        return stock, item, patient, index

    def _throw(self, actor: Fighter, definition: ActionDef, order: Order) -> Job:
        """Arremessar: o item vira o golpe, com a área, a Condição e as tags dele. Gasta-se,
        a não ser que volte à mão."""
        stock, item = self._stock(actor, order)
        squares, tags, level = self._throw_parts(actor, definition, order, item)
        throw = item.throw
        if throw is None:
            raise CombatError(f"'{item.id}' não se arremessa")
        self._spend(actor, order)
        if not throw.returns:
            self._consume(actor, stock)
        yield from self._strike(actor, definition, order, squares, tags, throw.condition, level)

    def _throw_parts(
        self, actor: Fighter, definition: ActionDef, order: Order, item: ItemDef
    ) -> tuple[list[Square], frozenset[str], int]:
        if item.throw is None:
            raise CombatError(f"'{item.id}' não se arremessa")
        squares = self._area(actor, order, item.throw.area, definition.range, True)
        return squares, self._throw_tags(definition, item), item.boost()

    def _throw_tags(self, definition: ActionDef, item: ItemDef) -> frozenset[str]:
        throw_tags = item.throw.tags if item.throw is not None else ()
        labels = (t for label in item.labels for t in label.tags)
        return frozenset((*definition.tags, *item.tags, *throw_tags, *labels))

    def _set_trap(self, actor: Fighter, definition: ActionDef, order: Order) -> Job:
        """Armar armadilha: rola *criar*, e o Poder final vira o da armadilha. Fica
        escondida de quem é do outro lado (docs/06 §9)."""
        stock, item, squares = self._trap_squares(actor, definition, order)
        if item.trap is None:
            raise CombatError(f"'{item.id}' não é armadilha")
        self._spend(actor, order)
        tags = frozenset((*definition.tags, *item.tags))
        moment = _Moment(definition.id)
        final = yield from self._simple_roll(
            actor, definition, order.aspects, tags=tags, moment=moment
        )
        self._consume(actor, stock)
        if final <= 0:
            return
        picked = self._picked(actor, definition.situation or "create", tags, order.aspects, moment)
        applies = tuple(a.condition for p in picked for a in p.applies if a.to == "target")
        trap = Trap(frozenset(squares), final, item.trap.condition, actor.side, actor.id, applies)
        self.traps.append(trap)
        self.log.append(Event("trap", actor.id, final, str(order.target)))

    def _trap_squares(
        self, actor: Fighter, definition: ActionDef, order: Order
    ) -> tuple[Stock, ItemDef, list[Square]]:
        """O item e os quadrados da armadilha: perto e no chão."""
        stock, item = self._stock(actor, order)
        if item.trap is None:
            raise CombatError(f"'{item.id}' não é armadilha")
        if not isinstance(order.target, tuple):
            raise CombatError("a armadilha pede um quadrado")
        squares = footprint(order.target, item.trap.area)
        rules = self.book.rules
        if any(
            not self.grid.fits(s, 1)
            or distance(actor.square, actor.side_len, s, 1, rules.floor_squares) > definition.range
            for s in squares
        ):
            raise CombatError("a armadilha fica perto e no chão")
        return stock, item, squares

    def _spring(self, fighter: Fighter) -> Job:
        """Quem é do outro lado e pisa numa armadilha recebe a Ameaça e reage com -2. Ela
        some. O Poder se divide com as Condições dos Aspectos de quem armou."""
        if not fighter.standing:
            return
        for trap in list(self.traps):
            if trap.side == fighter.side or not set(fighter.spot) & trap.squares:
                continue
            self.traps.remove(trap)
            self.log.append(Event("spring", fighter.id, trap.power, trap.owner))
            owner = self.fighters[trap.owner]
            penalty = self.book.rules.trap_reaction
            defense = yield from self._react(
                fighter, owner, trap.power, "body", True, fighter.spot, penalty=penalty
            )
            left = 0 if defense.escaped else max(trap.power - defense.final, 0)
            first = (left + 1) // 2 if trap.applies else left
            self._afflict(fighter, trap.condition, first)
            for condition in trap.applies:
                self._afflict(fighter, condition, left - first)

    def _steal(self, actor: Fighter, definition: ActionDef, order: Order) -> Job:
        """Furtar (docs/06 §4): rola *esconder* contra quem está colado. Cada ponto de
        Poder final vale Pratas, de uma pessoa, uma vez por luta."""
        target = self._victim(actor, definition, order)
        self._spend(actor, order)
        final = yield from self._simple_roll(actor, definition, order.aspects, target)
        if final > 0:
            target.robbed = True
            silver = final * self.book.rules.steal.silver
            self.silver += silver
            self.log.append(Event("steal", actor.id, silver, target.id))

    def _victim(self, actor: Fighter, definition: ActionDef, order: Order) -> Fighter:
        """De quem se furta: uma pessoa do outro lado, colada, ainda não furtada."""
        target = self._fighter_target(actor, order, definition.range)
        if target.side == actor.side or self.book.rules.steal.tag not in target.tags:
            raise CombatError("furtar só de uma pessoa do outro lado")
        if target.robbed:
            raise CombatError(f"'{target.id}' já foi furtado")
        return target

    def _stock(self, actor: Fighter, order: Order) -> tuple[Stock, ItemDef]:
        if order.item is None or not 0 <= order.item < len(actor.bag):
            raise CombatError("a ação pede um item da mochila")
        stock = actor.bag[order.item]
        if stock.hand is None and stock.bar is None:
            raise CombatError("na luta, só o que está nas mãos e na barra")
        return stock, self.book.items[stock.item]

    def _consume(self, actor: Fighter, stock: Stock) -> None:
        """O Kit perde um uso, e some no zero; o resto se gasta inteiro."""
        if stock.uses is not None and stock.uses > 1:
            stock.uses -= 1
            return
        actor.bag.remove(stock)

    def _worst(self, fighter: Fighter, tags: Sequence[str]) -> int | None:
        """A Condição negativa de Nível mais alto com uma destas tags."""
        wanted = set(tags)
        found = [
            index
            for index, condition in enumerate(fighter.conditions)
            if not self.book.conditions[condition.definition].positive
            and self._tags_of(condition) & wanted
        ]
        return max(found, key=lambda i: fighter.conditions[i].level, default=None)

    def _cast(self, actor: Fighter, order: Order) -> Job:
        form, method = self._form(actor, order)
        definition = form.methods[method]
        cap = self.cast_cap(actor.id, form.id, method)
        if not 1 <= order.power <= cap:
            raise CombatError(f"Poder {order.power} fora de 1 a {cap}")
        targets, squares = self._cast_targets(actor, form, method, order)
        if definition.extra_action and not actor.extra_used:
            actor.extra_used = True
        else:
            self._spend(actor, order)
        tags = action_tags(form, method)
        moment = _Moment("cast", method=method, school=form.school)
        modifier = self._sum(actor, "magic", tags, moment, aspects=False)
        involved = self._magic_ids(actor, form, method)
        precision = self._talent(actor, "pierce", involved)
        roll_bonus = self.book.magic.roll_bonus
        dice, bonus, lift = yield from self._roll(actor, order.power + modifier + roll_bonus)
        modifier += bonus
        whole = resolve_cast(dice, order.power, modifier, self.book.magic)
        studied = frozenset({form.school}) | self._helper_ids(actor, form, method)
        failed = whole.outcome in (Outcome.FAILURE, Outcome.CRITICAL_FAILURE)
        enlarge = self._talent(actor, "bigger_area", involved) if order.enlarge else None
        if failed and enlarge is not None and enlarge.ability.failure is not None:
            gain = enlarge.ability.failure
            self._afflict(actor, gain.condition, gain.level)
        if whole.power < 0:
            # Falha Crítica: a magia volta em quem a fez, e a Mana se perde (docs/06 §14).
            self._backfire(actor, form, method, -whole.power)
            if targets and actor.player:
                self.practices.append(Practice(actor.id, studied, Outcome.CRITICAL_FAILURE))
            targets, squares = [], []

        def land(target: Fighter, left: int) -> None:
            for infliction in inflictions(form, method, left):
                self._afflict(
                    target, infliction.condition, infliction.level, infliction.extra_tags, tags
                )

        self._hit |= {t.id for t in targets}
        outcomes: list[Outcome] = []
        for target in targets:
            hostile = not target.joined or target.side != actor.side or definition.reach == "ranged"
            reaction = self._combine(target, tags) if target is not actor else None
            steps = self._advantage(actor, target, None) if target is not actor else 0
            if reaction is not None:
                steps += self._steps_bonus(reaction.advantage_steps)
            aimed = replace(moment, other=target, attacking=hostile and target is not actor)
            mine = self._sum(actor, "magic", tags, aimed, aspects=False) + bonus
            mine += self._powerful_gap(actor, involved, target if target is not actor else None)
            cast = resolve_cast(dice, order.power, mine + steps, self.book.magic)
            if lift and cast.outcome in WORKED:
                cast = replace(cast, power=cast.power + lift)
            outcomes.append(cast.outcome)
            self.log.append(Event("roll", actor.id, cast.power, f"{target.id}:{cast.total}", dice))
            if cast.power <= 0:
                continue
            if hostile and target is not actor:
                self._discover(actor, target, tags)
            final = cast.power + (reaction.power_bonus if reaction else 0)
            left = final
            receiver = target
            limit = self._form_limit(form, method)
            escaped = False
            if hostile and target is not actor:
                ignore = reaction.ignore_armor if reaction else False
                spot = squares or target.spot
                defense = yield from self._react(
                    target,
                    actor,
                    final,
                    limit,
                    limit == "body",
                    spot,
                    ignore,
                    precision=precision,
                    guardable=True,
                )
                escaped = defense.escaped
                left = 0 if escaped else max(final - defense.final, 0)
                if defense.receiver:
                    receiver = self.fighters[defense.receiver]
            if left and definition.push and squares:
                middle = _middle(squares)
                self._shove(receiver, middle, left)
            land(receiver, left)
            if reaction is not None and reaction.jump is not None and not escaped:
                yield from self._jump(actor, target, final, reaction.jump, tags, limit, land)
        if outcomes and actor.player:
            self.practices.append(Practice(actor.id, studied, _best(outcomes)))
        if squares:
            yield from self._touch_area(actor, squares, tags)
            self.zones.append(
                TempZone(frozenset(squares), frozenset(form.tags), self.book.magic.zone_rounds)
            )
        cost = order.power
        mastery = self._talent(actor, "cheaper_magic", involved)
        if mastery is not None:
            cost = max(cost - mastery.value, 1)
        self._afflict(actor, self.book.rules.mana, cost)
        self.log.append(Event("drain", actor.id, cost, form.id))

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
        penalty: int = 0,
        *,
        precision: Talent | None = None,
        guardable: bool = False,
    ) -> Ask:
        """Todo alvo pode reagir (docs/09, "Reação"). Se a armadura segura tudo, o jogo
        resolve sozinho. O `Protegido` soma só nesta Reação. `penalty`: o que pesa contra,
        como os -2 de quem cai numa armadilha.

        `precision`: a Precisão de quem ataca tira Poder da Reação e, no Nv. 2, os itens
        dela. `guardable`: um aliado com Salvaguarda pode reagir no lugar; ele recebe o que
        sobra (`Defense.receiver`), e não pode esquivar por outro (docs/06 §4)."""
        if not target.joined:
            self._join(target, attacker)
        pierce, bare = self._piercing(precision)
        ignore_armor = ignore_armor or bare
        armor = 0 if ignore_armor else target.armor
        options = self._options(target, physical)
        guards = self.guards(target.id, attacker.id) if guardable and target.player else ()
        if physical and "resist" in options and self._resist(target, armor) - pierce >= threat:
            reply = Reply("resist")
        elif target.player:
            reply = yield Pending(
                target.id,
                attacker.id,
                threat,
                limit,
                options,
                ignore_armor,
                penalty,
                pierce=pierce,
                bare=bare,
                guards=guards,
            )
        else:
            kind = self._best_reaction(
                target, attacker, threat, physical, ignore_armor, penalty, pierce, bare
            )
            reply = Reply(kind)
        defender = target
        if reply.guard is not None:
            defender = self.fighters[reply.guard]
            defender.guarded += 1
            armor = 0 if ignore_armor else defender.armor
            self.log.append(Event("guard", defender.id, 0, target.id))
        defense = yield from self._defend(
            defender, attacker, reply, physical, armor, squares, threat, penalty, pierce, bare
        )
        if defender is not target:
            defense = replace(defense, receiver=defender.id)
        target.last_attacker = defender.last_attacker = attacker.id
        spent = set(self.book.rules.consumed_on_reaction)
        defender.conditions = tuple(c for c in defender.conditions if c.definition not in spent)
        self.log.append(Event("reaction", defender.id, defense.final, reply.kind, defense.dice))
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
        penalty: int = 0,
        pierce: int = 0,
        bare: bool = False,
    ) -> Ask:
        """A rolagem da Reação. Esquivar que anula tudo sai da área, para o lugar livre
        mais perto; sem lugar, vale como bloqueio sem armadura (docs/09). `pierce` e `bare`:
        o que a Precisão de quem ataca tira."""
        if physical and reply.kind == "resist":
            return Defense(max(self._resist(target, armor) - pierce, 0))
        exit_square = None
        kind: Situation = "resist"
        if physical:
            kind = "block" if reply.kind == "block" else "dodge"
            if kind == "dodge":
                exit_square = self._exit(target, attacker, squares)
                if exit_square is None:
                    kind, armor = "block", 0
        hand = reply.hand if kind == "block" else None
        moment = _Moment(other=attacker, hand=hand, bare=bare)
        power = self._sum(target, kind, (), moment)
        power += self._fatigue(target, kind, moment) + penalty
        if kind == "dodge":
            power += 2 * max(attacker.size - target.size, 0)
        target.reactions += 1
        timing = self.book.rules.timing[reply.timing] if reply.timing else 0
        dice, bonus, lift = yield from self._roll(target, power + timing)
        total = kept_sum(dice) + power + timing + bonus
        outcome = outcome_of(total)
        picked = self._picked(target, kind, (), None, moment)
        self._practice(target, picked, outcome, kind, (), moment)
        ids = frozenset(a.id for a in picked if a.id)
        result = power_result(outcome, power)
        if result < 0:
            self._afflict(target, self.book.rules.fumble, -result)
            return Defense(0, dice=dice, aspects=ids)
        boost = (armor if kind == "block" else 0) + lift
        final = max(final_power(outcome, result, boost) - pierce, 0)
        if exit_square is not None and final >= threat:
            target.square = exit_square
            self.log.append(Event("move", target.id, 0, str(exit_square)))
            return Defense(final, escaped=True, dice=dice, aspects=ids)
        return Defense(final, dice=dice, aspects=ids)

    def _piercing(self, precision: Talent | None) -> tuple[int, bool]:
        """O Poder da Reação que a Precisão ignora e se ignora também os itens dela."""
        if precision is None:
            return 0, False
        return precision.scaled, precision.rank >= 2 and precision.ability.bare

    def _counter(
        self, defender: Fighter, attacker: Fighter, defense: Defense, threat: int, condition: str
    ) -> None:
        """O Contra-Ataque (docs/09, "Reação"): se a Reação com o Aspecto dele passa do
        golpe, a sobra mais metade do Nível (Nv. 2: o Nível) volta no atacante, como a
        Condição do próprio golpe, sem nova Reação."""
        talent = self._talent(defender, "counter", defense.aspects)
        if talent is None or not condition or defense.final <= threat or not attacker.standing:
            return
        level = defense.final - threat + talent.scaled
        self.log.append(Event("counter", defender.id, level, attacker.id))
        self._afflict(attacker, condition, level, self._wound_place())

    def _options(self, target: Fighter, physical: bool) -> tuple[ReactionKind, ...]:
        """As Reações que cabem: contra o corpo, bloquear e esquivar, e resistir só com a
        armadura; contra a Mente e o Espírito, só resistir (docs/09, "Reação")."""
        if not physical:
            return ("resist",)
        return ("resist", "block", "dodge") if target.armor else ("block", "dodge")

    def _block_hand(self, target: Fighter, moment: "_Moment") -> Hand | None:
        """A mão que bloqueia melhor: a que segura o que mais ajuda. Sem nada nas mãos, nenhuma."""
        if not any(stock.hand for stock in target.bag):
            return None
        return max(
            HANDS[::-1], key=lambda h: self._sum(target, "block", (), replace(moment, hand=h))
        )

    def _best_reaction(
        self,
        target: Fighter,
        attacker: Fighter,
        threat: int,
        physical: bool,
        ignore: bool,
        penalty: int = 0,
        pierce: int = 0,
        bare: bool = False,
    ) -> ReactionKind:
        options = self.defense_odds(target, attacker, physical, ignore, penalty, pierce, bare)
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
        moment: "_Moment | None" = None,
        *,
        aspects: bool = True,
        flaws: bool = True,
    ) -> tuple[Term, ...]:
        """Aspectos, Condições, o que ajuda dos itens, Backgrounds e Defeitos (docs/06 §2).

        `moment`: quem está do outro lado, se é um ataque, a ação. Sem ele, os filtros
        e os Defeitos que pedem um alvo não valem.
        """
        moment = moment or _Moment()
        context = self._context(fighter, tags, moment)
        terms: list[Term] = []
        picked: list[Aspect] = []
        if aspects:
            picked = self._picked(fighter, situation, tags, chosen, moment)
            cap = self.book.bosses.aspect_cap if fighter.boss is not None else PAIR_CAP
            terms += aspect_terms(picked, cap)
            terms += self._powerful(fighter, picked, moment.other)
        for condition in fighter.conditions:
            if situation in self._situations(condition):
                positive = self.book.conditions[condition.definition].positive
                terms.append(
                    Term(
                        "condition", condition.definition, (1 if positive else -1) * condition.level
                    )
                )
        if situation == "block" and fighter.shield and not moment.bare:
            terms.append(Term("item", "shield", fighter.shield))
        in_hand = self._in_hand(fighter, moment.hand) if moment.hand and not moment.bare else None
        if in_hand is not None:
            terms += [
                Term("item", help_.name_key, help_.level)
                for help_ in self.book.items[in_hand.item].helps()
                if situation in help_.situations
            ]
        terms += [
            Term("item", help_.key, help_.level)
            for help_ in fighter.helps
            if situation in help_.situations and not moment.bare
        ]
        bonus = self.book.background_bonus
        for background_id in fighter.backgrounds:
            background = self.book.backgrounds[background_id]
            if any(support.fits(situation, context) for support in background.supports):
                terms.append(Term("background", background.name_key, bonus))
        if flaws:
            for flaw_id, level in fighter.flaws:
                flaw = self.book.flaws[flaw_id]
                if flaw.waiting_key is None and all(
                    self._holds(check, fighter, moment, picked) for check in flaw.when
                ):
                    terms.append(Term("flaw", flaw.name_key, -level))
        other = moment.other
        if moment.attacking and other is not None and other.boss is not None:
            terms += [
                Term("weakness", flaw.name_key, flaw.level)
                for flaw in self._weaknesses(fighter, other, tags)
                if flaw.id in other.boss.known
            ]
        return tuple(terms)

    def _powerful(
        self, fighter: Fighter, picked: Sequence[Aspect], other: Fighter | None
    ) -> list[Term]:
        """O Poderoso (docs/06 §4): o Aspecto do par conta Níveis acima, fora do teto de 12,
        e ganha +2 por Nível acima do melhor Aspecto do outro lado, até +6."""
        best = None
        for aspect in picked:
            talent = self._talent(fighter, "raise_level", frozenset({aspect.id}))
            if talent is not None and (best is None or talent.value > best[0].value):
                best = (talent, aspect.level)
        if best is None:
            return []
        talent, level = best
        value = talent.value + self._gap_bonus(talent, level + talent.value, other)
        return [Term("ability", talent.ability.name_key, value)]

    def _powerful_gap(
        self, fighter: Fighter, involved: frozenset[str], other: Fighter | None
    ) -> int:
        """Na magia, o Poderoso já subiu o Poder máximo: aqui, só o +2 por Nível de
        diferença, pelo Nível da Escola ou do Aspecto que ajuda."""
        talent = self._talent(fighter, "raise_level", involved)
        if talent is None:
            return 0
        return self._gap_bonus(talent, talent.level + talent.value, other)

    def _gap_bonus(self, talent: Talent, level: int, other: Fighter | None) -> int:
        if other is None:
            return 0
        theirs = max((*(a.level for a in other.aspects), *other.schools.values()), default=0)
        return min(max(level - theirs, 0) * talent.bonus, talent.ability.cap)

    def _sum(
        self,
        fighter: Fighter,
        situation: Situation,
        tags: frozenset[str] | tuple[str, ...],
        moment: "_Moment | None" = None,
        *,
        aspects: bool = True,
    ) -> int:
        terms = self._terms(fighter, situation, tags, None, moment, aspects=aspects)
        return sum(term.value for term in terms)

    def _resist(self, target: Fighter, armor: int) -> int:
        """Resistir não rola: a armadura e as Condições que pesam ao resistir."""
        terms = self._terms(target, "resist", (), aspects=False, flaws=False)
        return max(armor + sum(term.value for term in terms), 0)

    def _picked(
        self,
        fighter: Fighter,
        situation: Situation,
        tags: frozenset[str] | tuple[str, ...],
        chosen: Sequence[str] | None,
        moment: "_Moment",
    ) -> list[Aspect]:
        """O par que entra; o chefe rola com um só (docs/09, "Chefes")."""
        context = self._context(fighter, tags, moment)
        if fighter.boss is not None:
            return pick_aspects(fighter.aspects, situation, context, count=1)
        return pick_aspects(fighter.aspects, situation, context, chosen=chosen)

    def _context(
        self, fighter: Fighter, tags: frozenset[str] | tuple[str, ...], moment: "_Moment"
    ) -> Context:
        worn = set(fighter.worn)
        if fighter.shield or "shield" in self._held_slots(fighter):
            worn.add("shield")
        if fighter.armor:
            worn.add("armor")
        other = moment.other
        return Context(
            tags=frozenset(tags),
            weapon=self._weapon(fighter, moment.hand).id,
            worn=frozenset(worn),
            target=other.tags if other is not None else frozenset(),
            place=self._zone_tags(fighter.spot),
            method=moment.method,
            school=moment.school,
        )

    def _holds(
        self, check: Check, fighter: Fighter, moment: "_Moment", picked: Sequence[Aspect]
    ) -> bool:
        """Uma conferência de Defeito, no momento da rolagem (docs/06 §3, "Defeitos")."""
        rules = self.book.rules
        other = moment.other

        def gap(a: Fighter, b: Fighter) -> int:
            return distance(a.square, a.side_len, b.square, b.side_len, rules.floor_squares)

        def bar_left(f: Fighter, limit: LimitName) -> tuple[int, int]:
            bar = limit_bar(limit, f.limits[limit], f.conditions, self.book.conditions)
            return bar.remaining, bar.cap

        allies = [a for a in self._standing(fighter.side) if a is not fighter]
        match check.type:
            case "attacking":
                return moment.attacking
            case "target_has_tag":
                return other is not None and bool(other.tags & set(check.tags))
            case "target_larger":
                return other is not None and other.size > fighter.size
            case "target_smaller":
                return other is not None and other.size < fighter.size
            case "target_boss":
                return other is not None and other.boss is not None
            case "target_hurt":
                return other is not None and any(
                    2 * left < cap for left, cap in (bar_left(other, lim) for lim in LIMITS)
                )
            case "target_not_last_attacker":
                return other is not None and other.id != fighter.last_attacker
            case "target_beyond":
                return other is not None and gap(fighter, other) > check.squares
            case "target_adjacent":
                return other is not None and gap(fighter, other) <= 1
            case "ally_adjacent":
                return any(gap(fighter, ally) <= 1 for ally in allies)
            case "no_ally_within":
                return not any(gap(fighter, ally) <= check.squares for ally in allies)
            case "enemies_within":
                near = [e for e in self.enemies(fighter) if gap(fighter, e) <= check.squares]
                return len(near) >= check.count
            case "body_below_half":
                left, cap = bar_left(fighter, "body")
                return 2 * left < cap
            case "bars_full":
                return all(left >= cap for left, cap in (bar_left(fighter, lim) for lim in LIMITS))
            case "repeated_action":
                return bool(moment.action) and moment.action in fighter.done
            case "moved":
                return fighter.moved
            case "still":
                return not fighter.moved
            case "round_at_most":
                return self.round <= check.round
            case "round_at_least":
                return self.round >= check.round
            case "magic_used":
                return moment.school is not None or any(a.magic for a in picked)
            case "threat_to_mind":
                return moment.limit in ("mind", "spirit")
            case "wears_tag":
                weapon = self.book.weapons[self._weapon(fighter, moment.hand).id]
                in_hands = (self.book.items[s.item].tags for s in fighter.bag if s.hand)
                worn = fighter.gear_tags | frozenset(weapon.tags).union(*in_hands)
                return bool(worn & set(check.tags))
            case "unarmed":
                return self._weapon(fighter, moment.hand).id == "unarmed"
            case "has_condition":
                return any(c.definition in check.conditions for c in fighter.conditions)
            case "self_has_tag":
                return bool(self._present(fighter) & set(check.tags))
            case "fire_within":
                return self._fire_near(fighter, check.squares)
            case "near_ledge":
                return self._near_ledge(fighter)
            case "period":
                return False  # o relógio chega com a F3-01
        return False

    def _fire_near(self, fighter: Fighter, reach: int) -> bool:
        """Fogo a até `reach` quadrados: chão ou objeto em chamas, ou alguém pegando fogo."""
        rules = self.book.rules
        fire = rules.fire_spread.tag
        squares = [
            s
            for piece in self.pieces.values()
            if not piece.gone and fire in self._piece_tags(piece)
            for s in piece.squares
        ]
        squares += [s for zone in self.zones if fire in zone.tags for s in zone.squares]
        squares += [
            s
            for other in self.fighters.values()
            if other.standing and other is not fighter and fire in self._present(other)
            for s in other.spot
        ]
        return any(
            distance(fighter.square, fighter.side_len, s, 1, rules.floor_squares) <= reach
            for s in squares
        )

    def _near_ledge(self, fighter: Fighter) -> bool:
        """Colado a uma beira: um passo para o lado cairia (docs/09, "Posição")."""
        floor, column, row = fighter.square
        return any(
            self.grid.ledge((floor, column + dx, row + dy), fighter.side_len)
            for dx in (-1, 0, 1)
            for dy in (-1, 0, 1)
            if dx or dy
        )

    def _fatigue(
        self, target: Fighter, situation: Situation | None = None, moment: "_Moment | None" = None
    ) -> int:
        """O cansaço da próxima Reação (docs/09). Com o Defensor no par da Reação, as
        primeiras não cansam."""
        table = self.book.rules.reaction_fatigue
        free = 1
        if situation is not None:
            picked = self._picked(target, situation, (), None, moment or _Moment())
            defender = self._talent(target, "later_fatigue", frozenset(a.id for a in picked))
            free = defender.value if defender is not None else 1
        return table[min(fatigue_index(target.reactions, free), len(table) - 1)]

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
        """`clear`, `cover` (parte do alvo fora da linha, atrás de mureta ou num chão que
        cobre, como a neblina) ou `blocked`."""
        seen = [
            self.grid.sight(actor.middle, actor.square[0], center(s, 1), s[0]) for s in target.spot
        ]
        if all(s == "blocked" for s in seen):
            return "blocked"
        if any(s != "clear" for s in seen):
            return "cover"
        cover = self.book.rules.cover_tags
        return "cover" if cover and self._zone_tags(target.spot) & set(cover) else "clear"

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
        self._check_out(target, frozenset(definition.tags) | extra_tags)

    def _check_out(self, fighter: Fighter, blow: frozenset[str] = frozenset()) -> None:
        """Chegar a 0 num Limite tira da luta e leva à Rolagem de Morte (docs/06 §15). O
        chefe só sai pelas Fases."""
        if fighter.boss is not None or not fighter.standing:
            return
        for limit in LIMITS:
            bar = limit_bar(limit, fighter.limits[limit], fighter.conditions, self.book.conditions)
            if bar.reached:
                fighter.out_limit, fighter.blow = limit, blow
                self._death_roll(fighter)
                return

    def _death_roll(self, fighter: Fighter) -> None:
        """Do grupo, todo resultado tira da luta, e o que ele quer dizer se resolve depois
        dela. O inimigo morre, fica fora de ação até o fim da luta ou foge."""
        rules = self.book.death
        if rules is None:
            fighter.out = "down"
            self.log.append(Event("down", fighter.id, 0, fighter.out_limit or ""))
            return
        roll = death_roll(self.rng, rules, self.mortality)
        fighter.death = roll
        fled = not fighter.player and roll.fate == "near"
        fighter.out = "fled" if fled else "down"
        if not fled:
            self.log.append(Event("down", fighter.id, 0, fighter.out_limit or ""))
        self.log.append(Event("death", fighter.id, roll.points, roll.fate, roll.dice))
        if fled:
            self.log.append(Event("fled", fighter.id))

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
            fighter.guarded = 0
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
                fighter.boss.lair_used = False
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
        if definition.kind == "throw":
            _, item = self._stock(actor, order)
            squares, tags, level = self._throw_parts(actor, definition, order, item)
        else:
            wielded = self._weapon(actor, order.hand)
            weapon = self.book.weapons[wielded.id]
            ranged = definition.attack == "shoot"
            squares = self._area(actor, order, weapon.area, weapon.range, ranged)
            if definition.attack not in weapon.attacks:
                raise CombatError(f"a arma '{weapon.id}' não permite '{definition.attack}'")
            tags = self._attack_tags(actor, definition, weapon)
            level = wielded.level
        situation = definition.situation or "strike"
        moment = _Moment(definition.id, attacking=True, hand=order.hand)
        picked = self._picked(actor, situation, tags, order.aspects, moment)
        tags = tags | frozenset().union(*(aspect.adds for aspect in picked))
        boosts = level + self._imbued(actor)
        pierce, bare = self._piercing(
            self._talent(actor, "pierce", frozenset(a.id for a in picked))
        )
        found: list[TargetPreview] = []
        for target in self._targets_in(squares, actor):
            base = self._terms(actor, situation, tags, order.aspects, replace(moment, other=target))
            reaction = self._peek(target, tags)
            advantage = self._advantage(actor, target, definition)
            advantage += self._steps_bonus(reaction.advantage_steps)
            power = sum(t.value for t in base) + advantage
            boost = boosts - 2 * level if reaction.item_inverted else boosts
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
            defense = self.defense_odds(
                target, actor, True, reaction.ignore_armor, pierce=pierce, bare=bare
            )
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
        condition = self.book.conditions[definition.condition or ""]
        moment = _Moment(
            definition.id, other=target, attacking=True, limit=condition.limit or "mind"
        )
        situation = definition.situation or "talk"
        base = self._terms(actor, situation, definition.tags, order.aspects, moment)
        advantage = self._advantage(actor, target, definition)
        power = sum(t.value for t in base) + advantage
        odds = outcome_odds(power, self._dice(actor))
        threat = tuple((power_result(o, power), p) for o, p in odds)
        picked = self._picked(actor, situation, definition.tags, order.aspects, moment)
        pierce, bare = self._piercing(
            self._talent(actor, "pierce", frozenset(a.id for a in picked))
        )
        defense = self.defense_odds(target, actor, False, pierce=pierce, bare=bare)
        return [TargetPreview(target.id, base, advantage, odds, _expected(threat, defense), ())]

    def _preview_simple(
        self, actor: Fighter, definition: ActionDef, order: Order
    ) -> list[TargetPreview]:
        """A conta de uma rolagem que não reage por ela: empurrar, furtar, tratar com Kit,
        armar armadilha, preparar defesa e mirar. `expected`: a média do Poder final. A
        ordem que não vale levanta `CombatError`, como na hora de agir; a poção, que não
        rola, devolve vazio."""
        match definition.kind:
            case "use_item":
                self._patient(actor, definition, order)
            case "steal":
                self._victim(actor, definition, order)
            case "trap":
                self._trap_squares(actor, definition, order)
        roll = self._roll_of(actor, order)
        if roll is None:
            return []
        situation, tags, moment = roll
        other = moment.other or actor
        base = self._terms(actor, situation, tags, order.aspects, moment)
        advantage = self._advantage(actor, other, definition) if other is not actor else 0
        power = sum(t.value for t in base) + advantage
        odds = outcome_odds(power, self._dice(actor))
        expected = sum(max(power_result(o, power), 0) * p for o, p in odds)
        return [TargetPreview(other.id, base, advantage, odds, expected, ())]

    def _roll_of(
        self, actor: Fighter, order: Order
    ) -> "tuple[Situation, frozenset[str], _Moment] | None":
        """A situação, as tags e o momento da rolagem de uma ordem, sem rolar. None: a
        ordem não rola com Aspectos (andar, magia, poção)."""
        definition = self._action(order.action)
        situation = definition.situation
        if situation is None:
            return None
        tags = frozenset(definition.tags)
        other = None
        if isinstance(order.target, str) and order.target in self.fighters:
            other = self.fighters[order.target]
        attacking = definition.kind in ("attack", "push", "talk", "throw")
        match definition.kind:
            case "attack":
                weapon = self.book.weapons[self._weapon(actor, order.hand).id]
                tags = self._attack_tags(actor, definition, weapon)
            case "throw":
                _, item = self._stock(actor, order)
                tags = tags | self._throw_tags(definition, item)
            case "use_item":
                _, item = self._stock(actor, order)
                if item.treats is None or item.treats.power is not None:
                    return None
                tags = tags | frozenset(item.tags)
                patient = other or actor
                index = self._worst(patient, item.treats.tags)
                if index is not None:
                    limit = self.book.conditions[patient.conditions[index].definition].limit
                    if limit == "mind":
                        tags = tags | {"mind"}
            case "trap":
                _, item = self._stock(actor, order)
                tags = tags | frozenset(item.tags)
            case "defend":
                other = None
        moment = _Moment(definition.id, other=other, attacking=attacking, hand=order.hand)
        return situation, tags, moment

    def _preview_cast(self, actor: Fighter, order: Order) -> list[TargetPreview]:
        form, method = self._form(actor, order)
        targets, _ = self._cast_targets(actor, form, method, order)
        tags = action_tags(form, method)
        modifier = self._sum(actor, "magic", tags, aspects=False)
        base = self._terms(actor, "magic", tags, aspects=False)
        involved = self._magic_ids(actor, form, method)
        pierce, bare = self._piercing(self._talent(actor, "pierce", involved))
        found: list[TargetPreview] = []
        for target in targets:
            reaction = self._peek(target, tags) if target is not actor else None
            advantage = self._advantage(actor, target, None) if target is not actor else 0
            if target is not actor:
                advantage += self._powerful_gap(actor, involved, target)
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
                defense = self.defense_odds(
                    target, actor, limit == "body", ignore, pierce=pierce, bare=bare
                )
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

    def _spend(self, actor: Fighter, order: Order | None = None) -> None:
        """Gasta uma ação. A da Rapidez vai primeiro, se o Aspecto dela entra na ação: assim
        as do turno ficam para o resto."""
        if order is not None and any(actor.quick.values()):
            for aspect in sorted(self._involved(actor, order)):
                if actor.quick.get(aspect, 0) > 0:
                    actor.quick[aspect] -= 1
                    return
        if actor.actions <= 0:
            raise CombatError(f"'{actor.id}' não tem mais ações")
        actor.actions -= 1

    def _involved(self, actor: Fighter, order: Order) -> frozenset[str]:
        """Os ids dos Aspectos que entram na ação: o par da rolagem; no andar, os que
        somam ao andar; na magia, a Escola e o Aspecto que ajuda."""
        definition = self._action(order.action)
        if definition.kind == "cast":
            form, method = self._form(actor, order)
            return self._magic_ids(actor, form, method)
        roll = self._roll_of(actor, order)
        if roll is None and definition.kind != "move":
            return frozenset()
        situation, tags, moment = roll or ("walk", frozenset(definition.tags), _Moment())
        picked = self._picked(actor, situation, tags, order.aspects, moment)
        return frozenset(a.id for a in picked if a.id)

    def _magic_ids(self, actor: Fighter, form: FormDef, method: Method | None) -> frozenset[str]:
        """Na magia, os Aspectos que entram: a Escola e o mágico que ajuda."""
        helper = self._helper_aspect(actor, form, method)
        return frozenset({form.school, *([helper.id] if helper and helper.id else [])})

    def _talent(
        self, fighter: Fighter, effect: Effect, involved: frozenset[str] | None = None
    ) -> Talent | None:
        """A melhor Habilidade com o efeito; com `involved`, só a de um Aspecto que entra
        na rolagem (docs/06 §4, "Habilidades")."""
        found = [
            t
            for t in fighter.talents
            if t.effect == effect and (involved is None or t.aspect in involved)
        ]
        return max(found, key=lambda t: (t.rank, t.level), default=None)

    def _standing(self, side: Side) -> list[Fighter]:
        return [f for f in self.fighters.values() if f.side == side and f.standing and f.joined]

    def _kinds(self, fighter: Fighter) -> list[Kind]:
        return [kind_of(self.book.items[stock.item], self.book.weapons) for stock in fighter.bag]

    def _in_hand(self, fighter: Fighter, hand: Hand) -> Stock | None:
        index = held([s.place for s in fighter.bag], self._kinds(fighter), hand)
        return None if index is None else fighter.bag[index]

    def _held_slots(self, fighter: Fighter) -> set[str]:
        return {str(self.book.items[s.item].slot) for s in fighter.bag if s.hand}

    def _weapon(self, fighter: Fighter, hand: Hand | None) -> Weapon:
        """A arma com que a mão golpeia: a que ela segura; com escudo ou vazia, a do corpo
        (as mãos, nos personagens; a mordida, nas criaturas). Sem mão, a principal: a da
        direita, depois a da esquerda."""
        for each in (hand,) if hand else HANDS[::-1]:
            stock = self._in_hand(fighter, each)
            item = self.book.items[stock.item] if stock is not None else None
            if item is not None and item.weapon is not None:
                return Weapon(item.weapon, item.boost(), item.id)
        return fighter.weapon

    def held(self, fighter_id: str) -> bool:
        """Preso: não anda até gastar uma ação para se soltar."""
        return self._held(self.fighters[fighter_id])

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
        *,
        tags: frozenset[str] | None = None,
        moment: "_Moment | None" = None,
    ) -> Final:
        """Uma rolagem sem alvo que reage por ela: o Poder final, ou negativo na Falha Crítica."""
        situation = definition.situation or "strike"
        tags = frozenset(definition.tags) if tags is None else tags
        moment = moment or _Moment(definition.id, other=target)
        # A Condição que a ação aplica não soma na rolagem dela: sem laço.
        terms = self._terms(actor, situation, tags, chosen, moment)
        power = sum(t.value for t in terms if t.key != definition.condition)
        if target is not None:
            power += self._advantage(actor, target, definition)
        dice, bonus, lift = yield from self._roll(actor, power)
        total = kept_sum(dice) + power + bonus
        outcome = outcome_of(total)
        final = final_power(outcome, power_result(outcome, power), lift)
        self.log.append(Event("roll", actor.id, final, f"{definition.id}:{total}:{outcome}", dice))
        picked = self._picked(actor, situation, tags, chosen, moment)
        self._practice(actor, picked, outcome, situation, tags, moment)
        if final < 0:
            self._afflict(actor, self.book.rules.fumble, -final)
        return final

    def _roll(self, fighter: Fighter, modifier: int) -> Roll:
        """Os dados de uma rolagem, o que se soma só nela e o que se soma no Poder final, se
        der certo. Se a rolagem com `modifier` dá Falha, a luta pergunta ao jogador: a
        Segunda Chance (docs/06 §4) troca o menor dado e soma o bônus dela na rolagem; 1 PE
        (docs/06 §5) rola tudo de novo, e o Poder final ganha `story.reroll_bonus`."""
        dice = self.rng.roll(self._dice(fighter), SIDES)
        talent = self._talent(fighter, "reroll")
        total = kept_sum(dice) + modifier
        failed = outcome_of(total) in (Outcome.FAILURE, Outcome.CRITICAL_FAILURE)
        if not fighter.player or not failed:
            return dice, 0, 0
        options: list[ReplyKind] = []
        if talent is not None and self.uses_left(fighter.id, "reroll"):
            options.append("reroll")
        if self.story_left(fighter.id, "reroll"):
            options.append("story")
        if not options:
            return dice, 0, 0
        reply = yield Pending(
            fighter.id,
            fighter.id,
            0,
            "body",
            (*options, "keep"),
            kind="reroll",
            dice=dice,
            total=total,
        )
        if reply.kind == "story":
            self._spend_story(fighter, "reroll")
            again = self.rng.roll(self._dice(fighter), SIDES)
            self.log.append(Event("story_reroll", fighter.id, kept_sum(again), "", again))
            return again, 0, self.book.rules.story.reroll_bonus
        if reply.kind != "reroll" or talent is None:
            return dice, 0, 0
        fighter.used[talent.ability.id] = fighter.used.get(talent.ability.id, 0) + 1
        low = dice.index(min(dice))
        (face,) = self.rng.roll(1, SIDES)
        self.log.append(Event("reroll", fighter.id, face, str(dice[low])))
        return (*dice[:low], face, *dice[low + 1 :]), talent.bonus, 0

    def _story_place(
        self,
        actor: Fighter,
        label: StoryLabelDef,
        target: Square | str | None,
        reach: int | None = None,
    ) -> Fighter | list[Square] | None:
        """Onde o Rótulo fica, conferido antes de gastar o PE: o lutador à vista, ou os
        quadrados da área, no chão e ao alcance (`reach`; sem ele, o do PE)."""
        if reach is None:
            reach = self.book.rules.story.range
        if label.effect == "condition":
            chosen = self._fighter_target(actor, Order("story", target), reach)
            if not chosen.joined:
                raise CombatError(f"'{chosen.id}' está fora da luta")
            return chosen
        if label.effect not in ("zone", "trap"):
            return None
        if not isinstance(target, tuple):
            raise CombatError("o Rótulo pede um quadrado")
        squares = footprint(target, label.area)
        floor_squares = self.book.rules.floor_squares
        if any(
            not self.grid.fits(s, 1)
            or distance(actor.square, actor.side_len, s, 1, floor_squares) > reach
            for s in squares
        ):
            raise CombatError("o Rótulo fica no chão e ao alcance")
        return squares

    def _story(
        self, actor: Fighter, label: StoryLabelDef, place: Fighter | list[Square] | None
    ) -> Job:
        """A rolagem do Rótulo e o que ele vira na luta. Falhou: o PE se foi."""
        self._spend_story(actor, "label")
        power = self.story_power(actor.id)
        dice, bonus, lift = yield from self._roll(actor, power)
        total = kept_sum(dice) + power + bonus
        outcome = outcome_of(total)
        level = final_power(outcome, power_result(outcome, power), lift)
        self.log.append(Event("roll", actor.id, level, f"story:{total}:{outcome}", dice))
        if level < 0:
            self._afflict(actor, self.book.rules.fumble, -level)
        if level <= 0:
            return
        self.log.append(Event("story", actor.id, level, label.id))
        self._make_label(actor, label, place, level)

    def _lair(
        self, boss: Fighter, label: StoryLabelDef, place: Fighter | list[Square] | None
    ) -> Job:
        """A rolagem do Covil, com o melhor Aspecto até o teto do chefe, e o Rótulo."""
        cap = self.book.bosses.aspect_cap
        power = max((min(a.level, cap) for a in boss.aspects), default=0)
        dice, bonus, lift = yield from self._roll(boss, power)
        total = kept_sum(dice) + power + bonus
        outcome = outcome_of(total)
        level = final_power(outcome, power_result(outcome, power), lift)
        self.log.append(Event("roll", boss.id, level, f"lair:{total}:{outcome}", dice))
        if level <= 0:
            return
        self.log.append(Event("lair", boss.id, level, label.id))
        self._make_label(boss, label, place, level)
        if label.effect == "trap" and isinstance(place, list):
            under = set(place)
            for fighter in list(self.fighters.values()):
                if fighter.side != boss.side and fighter.joined and set(fighter.spot) & under:
                    yield from self._spring(fighter)

    def _weaknesses(
        self, actor: Fighter, target: Fighter, tags: frozenset[str] | tuple[str, ...]
    ) -> list[HiddenFlaw]:
        """Os Defeitos escondidos do chefe que este ataque explora: com a tag, pelo flanco."""
        state = target.boss
        if state is None or actor.side == target.side:
            return []
        found = set(tags)
        return [
            flaw
            for flaw in state.flaws
            if (not flaw.tags or found & set(flaw.tags))
            and (not flaw.flank or self._flanked(actor, target))
        ]

    def _discover(
        self, actor: Fighter, target: Fighter, tags: frozenset[str] | tuple[str, ...]
    ) -> None:
        """O golpe que explora um Defeito escondido o revela; daí em diante, ele soma."""
        state = target.boss
        if state is None:
            return
        for flaw in self._weaknesses(actor, target, tags):
            if flaw.id not in state.known:
                state.known.add(flaw.id)
                self.log.append(Event("weakness", target.id, flaw.level, flaw.id))

    def _wear(self, boss: Fighter, trait_id: str, level: int) -> None:
        """A Característica Lendária mirada recebe o que sobrou; cheia, quebra, e o
        reforço dela some da arma e da armadura."""
        state = boss.boss
        trait = state.trait(trait_id) if state is not None else None
        if state is None or trait is None or level <= 0:
            return
        state.wear[trait.id] = state.wear.get(trait.id, 0) + level
        self.log.append(Event("wear", boss.id, level, trait.id))
        if state.wear[trait.id] < trait.durability:
            return
        state.broken.add(trait.id)
        boss.armor = max(boss.armor - trait.armor, 0)
        boss.weapons = tuple(replace(w, level=max(w.level - trait.weapon, 0)) for w in boss.weapons)
        self.log.append(Event("broken", boss.id, 0, trait.id))

    def _make_label(
        self,
        actor: Fighter,
        label: StoryLabelDef,
        place: Fighter | list[Square] | None,
        level: int,
    ) -> None:
        """O que o Rótulo vira na luta, com o Nível: do PE ou do Covil."""
        condition = label.condition or ""
        match label.effect:
            case "condition" if isinstance(place, Fighter):
                self._afflict(place, condition, level)
            case "everyone":
                for fighter in self.fighters.values():
                    if fighter.standing and fighter.joined:
                        self._afflict(fighter, condition, level)
            case "zone" if isinstance(place, list):
                self.zones.append(TempZone(frozenset(place), frozenset(label.tags), level))
            case "trap" if isinstance(place, list):
                self.traps.append(Trap(frozenset(place), level, condition, actor.side, actor.id))
            case "exit":
                self.exits |= set(actor.spot)

    def _spend_story(self, fighter: Fighter, use: StoryUse) -> None:
        if not self.story_left(fighter.id, use):
            raise CombatError(f"'{fighter.id}' não pode gastar PE agora")
        fighter.story_points -= 1
        fighter.used[f"story.{use}"] = 1

    def _wound_place(self) -> frozenset[str]:
        """O lugar do ferimento, sorteado pela tabela de `rules/combat.json`."""
        parts = self.book.rules.body_parts
        (face,) = self.rng.roll(1, sum(part.weight for part in parts))
        for part in parts:
            face -= part.weight
            if face <= 0:
                return frozenset({part.tag}) if part.tag else frozenset()
        return frozenset()

    def _area(
        self, actor: Fighter, order: Order, side: int, reach: int, ranged: bool
    ) -> list[Square]:
        """A área do golpe ou do arremesso, com o canto em `order.target`, cortada pelas
        paredes que a linha não atravessa."""
        if not isinstance(order.target, tuple):
            raise CombatError("o ataque pede o canto da área")
        squares = footprint(order.target, side)
        if order.target[0] != actor.square[0] and not ranged:
            raise CombatError("entre andares, só à distância")
        rules = self.book.rules
        if any(
            distance(actor.square, actor.side_len, s, 1, rules.floor_squares) > reach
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

    def _helper(self, actor: Fighter, form: FormDef, method: Method | None = None) -> int:
        """O Nível do melhor outro Aspecto mágico que combina com a Forma (docs/06 §14)."""
        helper = self._helper_aspect(actor, form, method)
        return helper.level if helper is not None else 0

    def _helper_aspect(
        self, actor: Fighter, form: FormDef, method: Method | None = None
    ) -> Aspect | None:
        context = Context(tags=frozenset(form.tags), method=method, school=form.school)
        return max(
            (
                a
                for a in actor.aspects
                if a.magic and a.key not in SCHOOLS and a.fits("magic", context)
            ),
            key=lambda a: a.level,
            default=None,
        )

    def _helper_ids(self, actor: Fighter, form: FormDef, method: Method) -> frozenset[str]:
        """O Aspecto mágico que ajudou, para o Treino (docs/06 §5)."""
        helper = self._helper_aspect(actor, form, method)
        return frozenset({helper.id}) if helper is not None and helper.id else frozenset()

    def _practice(
        self,
        fighter: Fighter,
        picked: Sequence[Aspect],
        outcome: Outcome,
        situation: Situation,
        tags: frozenset[str] | tuple[str, ...],
        moment: "_Moment",
    ) -> None:
        """Anota uma rolagem do jogador para o Treino: os Aspectos do par e os que ele
        aprende, se apoiariam aqui (docs/06 §5). Na luta, há sempre risco."""
        if not fighter.player:
            return
        context = self._context(fighter, tags, moment)
        learning = [a for a in fighter.learning if a.fits(situation, context)]
        ids = frozenset(a.id for a in (*picked, *learning) if a.id)
        if ids:
            self.practices.append(Practice(fighter.id, ids, outcome))

    def _cast_targets(
        self, actor: Fighter, form: FormDef, method: Method, order: Order
    ) -> tuple[list[Fighter], list[Square]]:
        """Os alvos pelo Método: En em si, In ao toque, Po numa área à distância."""
        definition = form.methods[method]
        if order.enlarge and definition.reach != "ranged":
            raise CombatError("Engrandecer pede uma magia com área")
        if definition.reach == "self":
            return [actor], []
        if definition.reach == "touch":
            return [self._fighter_target(actor, order, self.book.rules.touch_squares)], []
        if not isinstance(order.target, tuple):
            raise CombatError("o Po pede o canto da área")
        squares = footprint(order.target, self.cast_area(actor.id, form.id, method, order.enlarge))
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
class _Moment:
    """O que a rolagem sabe além da situação: a ação, quem está do outro lado (o alvo, ou
    quem ataca na Reação), se é um ataque, o Limite que a Ameaça busca e a magia. `bare`:
    os itens não somam (a Precisão Nv. 2 de quem ataca)."""

    action: str = ""
    other: Fighter | None = None
    attacking: bool = False
    limit: LimitName = "body"
    method: Method | None = None
    school: School | None = None
    hand: Hand | None = None
    bare: bool = False


@dataclass(frozen=True)
class _Combined:
    power_bonus: int
    advantage_steps: int
    ignore_armor: bool
    item_inverted: bool
    fired: tuple[str, ...]
    jump: JumpTo | None = None


def _best(outcomes: Sequence[Outcome]) -> Outcome:
    """O melhor grau de um lançamento numa área: ele treina uma vez só."""
    order = list(Outcome)
    return max(outcomes, key=order.index)


def _odds(power: int, dice: int, boost: int) -> Odds:
    """O Poder final de uma rolagem e a chance de cada um. Falha Crítica conta como 0."""
    values: dict[int, float] = {}
    for outcome, chance in outcome_odds(power, dice):
        final = max(final_power(outcome, power_result(outcome, power), boost), 0)
        values[final] = values.get(final, 0.0) + chance
    return tuple(sorted(values.items()))


def _pierced(odds: Odds, pierce: int) -> Odds:
    """O Poder final de cada Reação menos o que a Precisão ignora."""
    if not pierce:
        return odds
    values: dict[int, float] = {}
    for value, chance in odds:
        values[max(value - pierce, 0)] = values.get(max(value - pierce, 0), 0.0) + chance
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
