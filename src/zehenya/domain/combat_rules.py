"""As definições do combate, lidas de `data/` (docs/07; docs/09; docs/06 §4).

Ações fixas, armas, criaturas, comportamentos da IA e as regras com números
(`rules/combat.json` e `rules/bosses.json`). O `Battle` só as lê.
"""

from itertools import pairwise
from typing import Annotated, Literal, Self

from pydantic import Field, model_validator

from zehenya.domain.labels import Definition, Entry, LimitName, Situation
from zehenya.domain.story import StoryLabelDef

# Os jeitos de atacar que uma arma permite (docs/06 §4, "Os ataques vêm da arma").
AttackKind = Literal["slash", "pierce", "crush", "shoot"]
# Os cinco grupos de ações (docs/06 §4).
Group = Literal["items", "combat", "magic", "movement", "interaction"]
# O que a ação faz: o código de cada uma está no `Battle`; os números, aqui.
ActionKind = Literal[
    "attack",
    "push",
    "defend",
    "aim",
    "talk",
    "inspire",
    "swap_weapon",
    "move",
    "break_free",
    "cast",
    "use_item",
    "throw",
    "trap",
    "steal",
]
# Como o Poder se divide entre a Condição da ação e as dos Aspectos (docs/06 §2): tudo
# na primeira, metade e metade, tudo nas dos Aspectos.
Split = Literal["first", "half", "second"]
BossCategory = Literal["minor", "boss", "legendary"]
Timing = Literal["center", "band", "miss", "off"]
Squares = Annotated[int, Field(ge=0)]

# Tipos que não rolam: não precisam de situação.
_NO_ROLL: frozenset[str] = frozenset({"swap_weapon", "move", "cast"})
# Tipos que aplicam uma Condição.
_APPLIES: frozenset[str] = frozenset({"attack", "defend", "aim", "talk", "inspire"})


class ActionDef(Entry):
    """Uma ação fixa, igual para todos (docs/06 §4).

    `attack`: o jeito que a arma equipada precisa permitir; o alcance e a área vêm dela.
    `range`: quantos quadrados (no `move`, quanto anda). `condition`: o que a ação aplica
    com o Poder final, como o ferimento do corte ou o `Protegido` de Preparar defesa.
    """

    group: Group
    name_key: str
    kind: ActionKind
    situation: Situation | None = None
    attack: AttackKind | None = None
    tags: tuple[str, ...] = ()
    range: Squares = 0
    condition: str | None = None

    @model_validator(mode="after")
    def _check(self) -> Self:
        if (self.situation is None) != (self.kind in _NO_ROLL):
            raise ValueError("situation: só, e sempre, nas ações que rolam")
        if (self.attack is not None) != (self.kind == "attack"):
            raise ValueError("attack: só, e sempre, no tipo attack")
        if (self.condition is not None) != (self.kind in _APPLIES):
            raise ValueError(f"condition: só, e sempre, nos tipos {sorted(_APPLIES)}")
        return self


class WeaponDef(Entry):
    """Um tipo de arma: que ataques permite, alcance e área, em quadrados.

    O Nível fica no item de cada um (a Carta de Item, na F2-03) e reforça o Poder final.
    `hands`: 2 ocupa as duas mãos, como o arco e a lança (docs/06 §7).
    """

    name_key: str
    attacks: tuple[AttackKind, ...] = Field(min_length=1)
    range: Annotated[int, Field(ge=1)]
    area: Annotated[int, Field(ge=1)]
    tags: tuple[str, ...] = ()
    hands: Literal[1, 2] = 1


class CreatureAspect(Definition):
    """Um Aspecto de criatura. Numa criatura comum, pode valer o par inteiro, até 12,
    como o Ataque e a Reação da tabela do docs/09."""

    name_key: str
    level: Annotated[int, Field(ge=1, le=12)]
    supports: tuple[Situation, ...] = Field(min_length=1)


class Equipped(Definition):
    """A arma que a criatura usa, com o Nível do item."""

    id: str
    level: Annotated[int, Field(ge=0, le=6)] = 0


class Gain(Definition):
    """Uma Condição que alguém recebe, com o Nível."""

    condition: str
    level: Annotated[int, Field(ge=1, le=12)]


class Phase(Definition):
    """Uma Fase de chefe (docs/09, "Chefes").

    `counts`: só o que chega com esta tag enche o Limite da Fase; sem ela, tudo conta.
    `limit_scale`: a parte do Limite de Fase cheio que esta usa. `gains`: o que o chefe
    recebe ao entrar nela.
    """

    text_key: str
    counts: str | None = None
    limit_scale: Annotated[float, Field(gt=0, le=1)] = 1
    gains: tuple[Gain, ...] = ()


class Trait(Definition):
    """Uma Característica Lendária (docs/09, "Chefes"): um item do chefe, que reforça a
    arma (`weapon`) ou a armadura (`armor`). Quem a mira gasta o que sobra da Reação nela,
    e não na Fase; com `durability` Níveis, quebra e o reforço some. Inteira no fim da
    luta, vira o item `loot` do grupo."""

    id: str
    name_key: str
    weapon: Annotated[int, Field(ge=0)] = 0
    armor: Annotated[int, Field(ge=0)] = 0
    durability: Annotated[int, Field(ge=1)]
    loot: str | None = None


class HiddenFlaw(Definition):
    """Um Defeito escondido do chefe (docs/09): quem o explora soma o `level` à rolagem
    do ataque. Explora quem ataca com uma das `tags` ou, com `flank`, pelo flanco.
    Conhecido pela conversa (a flag de `flaw_flag`) ou no primeiro golpe que o explora."""

    id: str
    name_key: str
    text_key: str
    level: Annotated[int, Field(ge=1, le=12)]
    tags: tuple[str, ...] = ()
    flank: bool = False

    @model_validator(mode="after")
    def _explored_somehow(self) -> Self:
        if not self.tags and not self.flank:
            raise ValueError("tags ou flank: o Defeito precisa de um jeito de ser explorado")
        return self


class BossDef(Definition):
    """`lair`: os Rótulos que o Covil cria, um por rodada, na ordem (docs/09)."""

    category: BossCategory
    phases: tuple[Phase, ...] = Field(min_length=1)
    traits: tuple[Trait, ...] = ()
    flaws: tuple[HiddenFlaw, ...] = ()
    lair: tuple[StoryLabelDef, ...] = ()

    @model_validator(mode="after")
    def _limits_never_grow(self) -> Self:
        scales = [phase.limit_scale for phase in self.phases]
        if any(later > earlier for earlier, later in pairwise(scales)):
            raise ValueError("phases: o Limite seguinte é igual ou menor (docs/09)")
        if any(label.effect in (None, "exit") for label in self.lair):
            raise ValueError("lair: só Rótulos de condition, everyone, zone ou trap")
        return self


def flaw_flag(creature_id: str, flaw_id: str) -> str:
    """A flag de quem já sabe do Defeito escondido: a conversa marca, a luta também."""
    return f"{creature_id}.flaw.{flaw_id}"


class CreatureDef(Entry):
    """Uma criatura de `data/creatures/`. `level` é o Nível de referência do docs/09;
    `portrait`, o id do retrato do token."""

    name_key: str
    portrait: str
    size: Annotated[int, Field(ge=1, le=7)]
    level: Annotated[int, Field(ge=1)]
    tags: tuple[str, ...] = ()
    limits: dict[LimitName, Annotated[int, Field(ge=1)]]
    aspects: tuple[CreatureAspect, ...] = ()
    weapon: Equipped
    armor: Annotated[int, Field(ge=0)] = 0
    shield: Annotated[int, Field(ge=0)] = 0
    behavior: str
    boss: BossDef | None = None

    @model_validator(mode="after")
    def _all_limits(self) -> Self:
        if set(self.limits) != {"body", "mind", "spirit"}:
            raise ValueError("limits: precisa de body, mind e spirit")
        return self


class BehaviorDef(Entry):
    """Um comportamento da IA (docs/09, "IA dos inimigos").

    `target`: `nearest` vai no mais perto; `best`, onde a prévia promete mais, o que já
    cerca e cansa a Reação. `flee_below`: foge quando o Corpo que resta cai abaixo desta
    parte do Limite.
    """

    target: Literal["nearest", "best"]
    flee_below: Annotated[float, Field(gt=0, lt=1)] | None = None


class Hazard(Definition):
    """Quem termina o turno numa zona com `tag` recebe a Condição, se não tem `unless`."""

    tag: str
    condition: str
    level: Annotated[int, Field(ge=1)]
    unless: str | None = None


class FireSpread(Definition):
    """O fogo no cenário (docs/06 §1): o que tem a Condição `condition` está em chamas,
    tem a tag `tag` e a passa às zonas que toca, uma vez por rodada. Depois de `rounds`
    rodadas, apaga e perde a tag `fuel`."""

    condition: str
    tag: str
    fuel: str
    rounds: Annotated[int, Field(ge=1)]


class BodyPart(Definition):
    """Uma linha da tabela de lugar do ferimento. Sem `tag`, o ferimento não tem lugar."""

    tag: str | None = None
    weight: Annotated[int, Field(ge=1)]


class StealRules(Definition):
    """Furtar (docs/06 §4): só de quem tem a `tag`; cada ponto de Poder final vale
    `silver` Pratas."""

    tag: str
    silver: Annotated[int, Field(ge=1)]


class StoryRules(Definition):
    """O PE na luta (docs/06 §5, "Pontos de Estória"): refazer soma `reroll_bonus` no Poder
    final, se der certo; o Rótulo fica a até `range` quadrados de quem o cria."""

    reroll_bonus: Annotated[int, Field(ge=0)]
    range: Squares


class CombatRules(Definition):
    """`data/rules/combat.json`: os números do combate, em quadrados quando são distância.
    `cover_tags`: o chão com uma delas dá cobertura a quem está nele, como a neblina."""

    actions_per_turn: Annotated[int, Field(ge=1)]
    advantage_cap: Annotated[int, Field(ge=0)]
    reaction_fatigue: tuple[int, ...] = Field(min_length=1)
    timing: dict[Timing, int]
    dodge_squares: Squares
    push_squares: Squares
    push_down_power: Annotated[int, Field(ge=1)]
    floor_squares: Squares
    neighbor_squares: Squares
    low_wall_squares: Squares
    touch_squares: Annotated[int, Field(ge=1)]
    difficult_tags: tuple[str, ...] = ()
    cover_tags: tuple[str, ...] = ()
    zone_hazards: tuple[Hazard, ...] = ()
    fire_spread: FireSpread
    body_parts: tuple[BodyPart, ...] = Field(min_length=1)
    fumble: str
    imbue: str
    mana: str
    fall_condition: str
    surprise: Gain
    consumed_on_attack: tuple[str, ...] = ()
    consumed_on_reaction: tuple[str, ...] = ()
    hold_tags: tuple[str, ...] = ()
    lose_action_tags: tuple[str, ...] = ()
    allies_squares: Squares
    trap_reaction: int
    steal: StealRules
    story: StoryRules

    @model_validator(mode="after")
    def _every_timing(self) -> Self:
        if set(self.timing) != {"center", "band", "miss", "off"}:
            raise ValueError("timing: precisa de center, band, miss e off")
        return self


class BossRules(Definition):
    """Uma categoria de chefe: dados rolados, Fases, Limite de Fase por personagem, turno
    e quantas Características Lendárias pode ter (`traits`)."""

    dice: Annotated[int, Field(ge=2)]
    phases: Annotated[int, Field(ge=1)]
    phase_limit_per_character: Annotated[int, Field(ge=1)]
    actions: Annotated[int, Field(ge=1)]
    free_move: bool
    legendary_actions: Annotated[int, Field(ge=0)] = 0
    traits: Annotated[int, Field(ge=0)]


class BossesRules(Definition):
    """`data/rules/bosses.json`: as categorias e os tetos dos chefes (docs/09, "Chefes")."""

    categories: dict[BossCategory, BossRules]
    aspect_cap: Annotated[int, Field(ge=1)]
    phase_limit_cap: Annotated[int, Field(ge=1)]
    characters_per_turn: Annotated[int, Field(ge=1)]
    phase_clear: Annotated[float, Field(ge=0, le=1)]

    @model_validator(mode="after")
    def _every_category(self) -> Self:
        if set(self.categories) != {"minor", "boss", "legendary"}:
            raise ValueError("categories: precisa de minor, boss e legendary")
        return self
