"""Personagens: Aspectos, Defeitos e Backgrounds em dados, a ficha e a criação
(docs/06 §3, §12).

As definições vêm de `data/aspects/` e `data/backgrounds/`; a ficha (`Character`) vai
para o save e guarda só ids e o que muda. `problems` confere uma ficha nova pelas regras
da criação de `rules/characters.json`: três Temas de três Aspectos, os pontos da Idade,
nada acima do Nível 4, um Defeito por Tema e três Backgrounds.
"""

from collections.abc import Mapping, Sequence
from typing import Annotated, Literal, Self, get_args

from pydantic import BaseModel, ConfigDict, Field, model_validator

from zehenya.domain.aspects import Applies, Support
from zehenya.domain.hands import BAR_SLOTS, HELD, Hand, Kind, Place, held, to_bar, to_hand
from zehenya.domain.items import ItemDef
from zehenya.domain.labels import Condition, Definition, Entry, LimitName
from zehenya.domain.magic import School

Archetype = Literal[
    "warrior",
    "thief",
    "hunter",
    "druid",
    "cleric",
    "mage",
    "sorcerer",
    "monk",
    "adventurer",
    "schools",
]
Age = Literal["child", "young", "adult", "old", "venerable", "ancestral"]
Level = Annotated[int, Field(ge=1, le=12)]


class AspectDef(Entry):
    """Um Aspecto de `data/aspects/` (docs/07, "Aspecto").

    `supports`: onde soma. `applies` e `adds`: o que acrescenta quando o Poder se divide
    (docs/06 §2). `school`: é uma Escola de Magia, e o Nível dela é o da Escola.
    `teacher`: é de veneno ou de saber, e só se aprende com quem ensine, como os de magia
    (docs/06 §5, "Treino").
    """

    archetype: Archetype
    name_key: str
    text_key: str
    magic: bool = False
    teacher: bool = False
    school: School | None = None
    supports: tuple[Support, ...] = ()
    applies: tuple[Applies, ...] = ()
    adds: tuple[str, ...] = ()

    @model_validator(mode="after")
    def _check(self) -> Self:
        if not self.supports and self.school is None:
            raise ValueError("supports: ao menos uma situação, fora as Escolas")
        if self.school is not None and not self.magic:
            raise ValueError("school: Escola é sempre mágica")
        return self

    @property
    def needs_teacher(self) -> bool:
        return self.magic or self.teacher


# O que cada tipo de conferência precisa ter, além do `type`.
CheckType = Literal[
    "attacking",
    "target_has_tag",
    "target_larger",
    "target_smaller",
    "target_boss",
    "target_hurt",
    "target_not_last_attacker",
    "target_beyond",
    "target_adjacent",
    "ally_adjacent",
    "no_ally_within",
    "enemies_within",
    "body_below_half",
    "bars_full",
    "repeated_action",
    "moved",
    "still",
    "round_at_most",
    "round_at_least",
    "magic_used",
    "threat_to_mind",
    "wears_tag",
    "unarmed",
    "has_condition",
    "self_has_tag",
    "fire_within",
    "near_ledge",
    "period",
]
_NEEDS: dict[str, str] = {
    "target_has_tag": "tags",
    "target_beyond": "squares",
    "no_ally_within": "squares",
    "enemies_within": "squares",
    "round_at_most": "round",
    "round_at_least": "round",
    "wears_tag": "tags",
    "has_condition": "conditions",
    "self_has_tag": "tags",
    "fire_within": "squares",
    "period": "period",
}
# Conferências de sistemas que ainda não existem, com o texto do motivo. O Defeito que
# usa uma delas fica apagado na criação até o sistema chegar.
WAITING: dict[str, str] = {"period": "character.waits_clock"}


class Check(Definition):
    """Uma conferência do momento da rolagem, lida pelo combate (`Battle`).

    "Atrapalha contra feras" é `target_has_tag` com `beast`; "atacando a mais de 8
    quadrados", `attacking` e `target_beyond` com 8. O alvo é quem está do outro lado:
    na Reação, quem ataca.
    """

    type: CheckType
    tags: tuple[str, ...] = ()
    squares: Annotated[int, Field(ge=0)] = 0
    count: Annotated[int, Field(ge=0)] = 0
    round: Annotated[int, Field(ge=0)] = 0
    conditions: tuple[str, ...] = ()
    period: str | None = None

    @model_validator(mode="after")
    def _has_what_it_needs(self) -> Self:
        needed = _NEEDS.get(self.type)
        if needed is not None and not getattr(self, needed):
            raise ValueError(f"{needed}: o tipo {self.type} precisa dele")
        if self.type == "enemies_within" and not self.count:
            raise ValueError("count: o tipo enemies_within precisa dele")
        return self


class FlawDef(Entry):
    """Um Defeito de `data/aspects/flaws.json`: subtrai o Nível quando todas as
    conferências de `when` valem (docs/06 §3). `voluntary` falso: não serve de Defeito
    voluntário, porque depende demais de quem o escolhe (docs/12)."""

    name_key: str
    text_key: str
    when: tuple[Check, ...] = Field(min_length=1)
    voluntary: bool = True

    @property
    def waiting_key(self) -> str | None:
        """O motivo de estar apagado, se espera um sistema que ainda não existe."""
        return next((WAITING[c.type] for c in self.when if c.type in WAITING), None)


class BackgroundDef(Entry):
    """Um Rótulo de Background de `data/backgrounds/` (docs/06 §12): +2 quando combina,
    os itens e as Pratas com que começa. O resto do que ele dá está no texto."""

    name_key: str
    text_key: str
    supports: tuple[Support, ...] = Field(min_length=1)
    items: tuple[str, ...] = ()
    silver: Annotated[int, Field(ge=0)] = 0


class AgeRules(Definition):
    points: Annotated[int, Field(ge=0)]
    flaws: Annotated[int, Field(ge=0)]
    playable: bool


class CharacterRules(Definition):
    """`data/rules/characters.json`: os números da criação e da ficha (docs/06 §3, §12).

    `starting_items`: os itens comuns que a criação oferece, `item_picks` deles e
    `kit_picks` Kits. `silver_per_die`: as Pratas são o segundo menor de 3d6 vezes isto.
    `companions`: quantos se criam junto com o protagonista, com Laço `bond_level`.
    `portraits`: os retratos que o Cartão oferece. `ability_levels`: os Níveis de Aspecto
    que dão uma Habilidade (docs/06 §4).
    """

    themes: Annotated[int, Field(ge=1)]
    aspects_per_theme: Annotated[int, Field(ge=1)]
    creation_max_level: Annotated[int, Field(ge=1, le=6)]
    ability_levels: tuple[Level, ...] = Field(min_length=1)
    theme_flaw_level: Level
    age_flaw_level: Level
    voluntary_max_level: Level
    backgrounds: Annotated[int, Field(ge=0)]
    background_bonus: Annotated[int, Field(ge=0)]
    limits: dict[LimitName, Annotated[int, Field(ge=1)]]
    ages: dict[Age, AgeRules]
    species: dict[str, tuple[str, ...]]
    starting_items: tuple[str, ...] = Field(min_length=1)
    item_picks: Annotated[int, Field(ge=0)]
    kit_picks: Annotated[int, Field(ge=0)]
    silver_per_die: Annotated[int, Field(ge=0)]
    companions: Annotated[int, Field(ge=0)]
    bond_level: Annotated[int, Field(ge=-6, le=6)]
    portraits: tuple[str, ...] = Field(min_length=1)

    @model_validator(mode="after")
    def _complete(self) -> Self:
        if set(self.limits) != {"body", "mind", "spirit"}:
            raise ValueError("limits: precisa de body, mind e spirit")
        if set(self.ages) != set(get_args(Age)):
            raise ValueError("ages: precisa de todas as Idades")
        return self


class _State(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")


class Trait(_State):
    """Um Aspecto ou Defeito na ficha: o id e o Nível."""

    id: str
    level: Level


class Training(_State):
    """Um espaço de Treino (docs/06 §5): um Aspecto, que se tem ou que se quer aprender, ou
    uma Forma de Magia, e os Sucessos juntados. Sem nenhum dos dois, o espaço está livre."""

    aspect: str | None = None
    form: str | None = None
    successes: Annotated[int, Field(ge=0)] = 0

    @model_validator(mode="after")
    def _one_target(self) -> Self:
        if self.aspect is not None and self.form is not None:
            raise ValueError("um espaço treina um Aspecto ou uma Forma, não os dois")
        return self

    @property
    def empty(self) -> bool:
        return self.aspect is None and self.form is None


class Goal(_State):
    """O Objetivo de um Tema (docs/06 §5): o modelo de `data/goals/`, o alvo (o id de um
    Aspecto, em Dominar Aspecto), o nome que o jogador deu e a trilha: cada Avanço soma 1,
    cada Abandono tira 1, e nos extremos (`goal_marks`) vem a Realização."""

    model: str
    target: str
    name: str
    track: int = 0


class Theme(_State):
    """Um Tema: nome livre, os Aspectos, o Defeito, os espaços de Treino e o Objetivo
    (docs/06 §3, §5). Sem Defeito, a Realização o tirou; sem Objetivo, falta escolher."""

    name: str
    aspects: tuple[Trait, ...]
    flaw: Trait | None
    training: tuple[Training, ...] = ()
    goal: Goal | None = None


class BackgroundPick(_State):
    """Um Background escolhido, com a frase livre do jogador."""

    id: str
    note: str = ""


class Carried(_State):
    """Um item na mochila. `uses`: o que resta, nos Kits. `equipped`: a armadura ou o
    amuleto em uso. `hand`: a arma ou o escudo numa mão; `bar`: o espaço da barra rápida
    (docs/06 §7). Um item fica num lugar só."""

    item: str
    uses: int | None = None
    equipped: bool = False
    hand: Hand | None = None
    bar: Annotated[int, Field(ge=0, lt=BAR_SLOTS)] | None = None

    @model_validator(mode="after")
    def _one_place(self) -> Self:
        if sum((self.equipped, self.hand is not None, self.bar is not None)) > 1:
            raise ValueError("um item fica num lugar só: em uso, numa mão ou na barra")
        return self

    @property
    def place(self) -> Place:
        return Place(self.hand, self.bar)


class Lasting(_State):
    """Uma Condição que fica depois da luta, como um ferimento."""

    definition: str
    level: Level
    extra_tags: tuple[str, ...] = ()

    @classmethod
    def of(cls, condition: Condition) -> "Lasting":
        return cls(
            definition=condition.definition,
            level=condition.level,
            extra_tags=tuple(sorted(condition.extra_tags)),
        )

    def condition(self) -> Condition:
        return Condition(self.definition, self.level, frozenset(self.extra_tags))


class Bond(_State):
    """Um Laço com outro personagem, pelo id dele (docs/06 §8). Cada lado tem o seu."""

    id: str
    level: Annotated[int, Field(ge=-6, le=6)]


class AbilityPick(_State):
    """Uma Habilidade escolhida num Aspecto, no Nível 3 ou no 6 (docs/06 §4)."""

    aspect: str
    ability: str


class Character(_State):
    """A ficha de um personagem do grupo, no `GameState`.

    `age_flaws`: os Defeitos que a Idade traz; `voluntary`: o Defeito escolhido em troca
    de pontos. `forms`: o Grimório. `conditions`: o que ficou das lutas. `bonds`: os Laços.
    `level` e `xp`: o Nível e o XP juntado nele; `story_points`: os PE; `bar_points`: os
    pontos de barra que o Nível deu e ainda não foram postos (docs/06 §5). `abilities`: as
    Habilidades de cada Aspecto (`domain/abilities.py`). `marks`: os Defeitos que a vida
    trouxe, as Cicatrizes e o da Herança (`domain/death.py`).
    """

    id: str
    name: str
    portrait: str
    age: Age = "adult"
    species: str = "human"
    size: Annotated[int, Field(ge=1, le=7)] = 3
    backgrounds: tuple[BackgroundPick, ...] = ()
    themes: tuple[Theme, ...] = ()
    age_flaws: tuple[Trait, ...] = ()
    voluntary: Trait | None = None
    limits: dict[LimitName, Annotated[int, Field(ge=1)]]
    items: tuple[Carried, ...] = ()
    forms: tuple[str, ...] = ()
    conditions: tuple[Lasting, ...] = ()
    bonds: tuple[Bond, ...] = ()
    level: Annotated[int, Field(ge=1)] = 1
    xp: Annotated[int, Field(ge=0)] = 0
    story_points: Annotated[int, Field(ge=0)] = 0
    bar_points: Annotated[int, Field(ge=0)] = 0
    abilities: tuple[AbilityPick, ...] = ()
    marks: tuple[Trait, ...] = ()

    def aspects(self) -> tuple[Trait, ...]:
        return tuple(aspect for theme in self.themes for aspect in theme.aspects)

    def flaws(self) -> tuple[Trait, ...]:
        """Todos os Defeitos: dos Temas, da Idade, o voluntário e as marcas."""
        voluntary = (self.voluntary,) if self.voluntary else ()
        themes = (theme.flaw for theme in self.themes if theme.flaw is not None)
        return (*themes, *self.age_flaws, *voluntary, *self.marks)


def equip(
    character: Character, index: int, items: Mapping[str, ItemDef], kinds: Mapping[str, Kind]
) -> Character:
    """Põe ou tira o item `index` do lugar de costume (docs/06 §7): a arma na mão direita,
    o escudo na esquerda, a armadura e o amuleto no espaço deles, um por espaço. Item sem
    lugar, como a poção, fica como está."""
    chosen = character.items[index]
    kind = kinds[chosen.item]
    if kind in HELD:
        return hold(character, index, "left" if kind == "shield" else "right", kinds)
    slot = items[chosen.item].slot
    if slot is None:
        return character
    wear = not chosen.equipped
    carried = tuple(
        c.model_copy(update={"equipped": wear})
        if i == index
        else c.model_copy(update={"equipped": False})
        if wear and c.equipped and items[c.item].slot == slot
        else c
        for i, c in enumerate(character.items)
    )
    return character.model_copy(update={"items": carried})


def hold(character: Character, index: int, hand: Hand, kinds: Mapping[str, Kind]) -> Character:
    """Põe a arma ou o escudo na mão, ou tira, se já está nela (`hands.to_hand`)."""
    found = to_hand(_places(character), _kinds(character, kinds), index, hand)
    return _placed(character, found)


def put_in_bar(character: Character, index: int, slot: int, kinds: Mapping[str, Kind]) -> Character:
    """Põe o item no espaço da barra rápida, ou tira, se já está nele (`hands.to_bar`)."""
    found = to_bar(_places(character), _kinds(character, kinds), index, slot)
    return _placed(character, found)


def settle_hands(character: Character, kinds: Mapping[str, Kind]) -> Character:
    """A ficha de um save de antes das mãos (formato 3): a arma e o escudo equipados vão
    para a mão de costume, se ela estiver livre."""
    for index, carried in enumerate(character.items):
        if carried.equipped and kinds[carried.item] in HELD:
            items = list(character.items)
            items[index] = carried.model_copy(update={"equipped": False})
            unequipped = character.model_copy(update={"items": tuple(items)})
            hand: Hand = "left" if kinds[carried.item] == "shield" else "right"
            busy = held(_places(unequipped), _kinds(unequipped, kinds), hand) is not None
            character = unequipped if busy else hold(unequipped, index, hand, kinds)
    return character


def give(giver: Character, index: int, receiver: Character) -> tuple[Character, Character]:
    """ "Dar para" (docs/06 §7): o item sai da mochila de um, fora de uso, e entra na do outro."""
    moved = giver.items[index].model_copy(update={"equipped": False, "hand": None, "bar": None})
    kept = giver.items[:index] + giver.items[index + 1 :]
    return (
        giver.model_copy(update={"items": kept}),
        receiver.model_copy(update={"items": (*receiver.items, moved)}),
    )


def receive(
    party: Sequence[Character], item_ids: Sequence[str], items: Mapping[str, ItemDef]
) -> tuple[Character, ...]:
    """Itens achados (baú, saque, presente) entram na mochila do primeiro do grupo, o
    protagonista, fora de uso; os Kits, com os usos cheios. Ele pode dar depois."""
    if not party or not item_ids:
        return tuple(party)
    found = tuple(Carried(item=i, uses=items[i].uses) for i in item_ids)
    first = party[0].model_copy(update={"items": (*party[0].items, *found)})
    return (first, *party[1:])


def _places(character: Character) -> list[Place]:
    return [carried.place for carried in character.items]


def _kinds(character: Character, kinds: Mapping[str, Kind]) -> list[Kind]:
    return [kinds[carried.item] for carried in character.items]


def _placed(character: Character, places: Sequence[Place]) -> Character:
    items = tuple(
        carried
        if carried.place == place
        else carried.model_copy(update={"hand": place.hand, "bar": place.bar, "equipped": False})
        for carried, place in zip(character.items, places, strict=True)
    )
    return character.model_copy(update={"items": items})


def problems(
    character: Character,
    rules: CharacterRules,
    aspects: Mapping[str, AspectDef],
    flaws: Mapping[str, FlawDef],
    backgrounds: Mapping[str, BackgroundDef],
) -> list[str]:
    """O que a ficha nova fere nas regras da criação. Vazia: a ficha vale."""
    found: list[str] = []
    age = rules.ages[character.age]
    if not age.playable:
        found.append(f"a Idade '{character.age}' é só de NPCs")
    if len(character.themes) != rules.themes:
        found.append(f"precisa de {rules.themes} Temas")
    for theme in character.themes:
        if len(theme.aspects) != rules.aspects_per_theme:
            found.append(f"o Tema '{theme.name}' precisa de {rules.aspects_per_theme} Aspectos")
        if theme.flaw is None:
            found.append(f"o Tema '{theme.name}' precisa de um Defeito")
        elif theme.flaw.level != rules.theme_flaw_level:
            found.append(f"o Defeito de '{theme.name}' começa no Nível {rules.theme_flaw_level}")
    traits = character.aspects()
    ids = [trait.id for trait in traits]
    found += [f"o Aspecto '{i}' não existe" for i in ids if i not in aspects]
    if len(set(ids)) != len(ids):
        found.append("um Aspecto se repete")
    found += [
        f"'{t.id}' passa do Nível {rules.creation_max_level}"
        for t in traits
        if t.level > rules.creation_max_level
    ]
    flaw_ids = [trait.id for trait in character.flaws()]
    found += [f"o Defeito '{i}' não existe" for i in flaw_ids if i not in flaws]
    if len(set(flaw_ids)) != len(flaw_ids):
        found.append("um Defeito se repete")
    if len(character.age_flaws) != age.flaws:
        found.append(f"a Idade traz {age.flaws} Defeito(s)")
    found += [
        f"o Defeito da Idade '{t.id}' começa no Nível {rules.age_flaw_level}"
        for t in character.age_flaws
        if t.level != rules.age_flaw_level
    ]
    extra = 0
    voluntary = character.voluntary
    if voluntary is not None:
        extra = voluntary.level
        if voluntary.level > rules.voluntary_max_level:
            found.append(f"o Defeito voluntário vai até o Nível {rules.voluntary_max_level}")
        definition = flaws.get(voluntary.id)
        if definition is not None and not definition.voluntary:
            found.append(f"'{voluntary.id}' não serve de Defeito voluntário")
    spent = sum(trait.level - 1 for trait in traits)
    if spent != age.points + extra:
        found.append(f"usou {spent} pontos de {age.points + extra}")
    picks = [pick.id for pick in character.backgrounds]
    if len(picks) != rules.backgrounds or len(set(picks)) != len(picks):
        found.append(f"precisa de {rules.backgrounds} Backgrounds diferentes")
    found += [f"o Background '{i}' não existe" for i in picks if i not in backgrounds]
    return found
