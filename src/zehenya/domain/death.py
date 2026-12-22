"""Morte e Cicatrizes (docs/06 §15).

**Rolagem de Morte**: quem chega a 0 num Limite rola a Sorte (3d6, de -6 a +6). Do grupo:
até `death_max`, **Morte**; 0, **Por um fio** (Cicatriz grave ou aposentar); de
`near_min` para cima, **Quase Morte** (Cicatriz comum). O inimigo morre, fica fora de ação
ou foge. Na mortalidade Branda, a Morte vira Por um fio.

**Cicatriz**: o jogo sorteia `choices` de `data/scars/`, do Limite que chegou a 0 e, se
houver bastantes, das que combinam com as tags do golpe; o jogador escolhe uma. Ela traz
três coisas: a marca, um Defeito no Nível `scar_level` (`grave_level` na grave); +
`scar_limit` no Limite; e 1 PE.

**Quem fica**: recebe `Luto` do Nível do Laço com quem morreu. O protagonista é o primeiro
do grupo: morto ou aposentado, a história passa ao próximo, que pode receber a **Herança**,
um Aspecto do morto no Nível 1 e um Defeito dele no Nível 2, de dois pares sorteados.

Tudo aqui é imutável: cada função recebe as fichas e devolve outras.
"""

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from typing import Annotated, Literal

from pydantic import Field

from zehenya.domain.characters import AspectDef, Character, FlawDef, Lasting, Trait
from zehenya.domain.labels import Definition, LimitName
from zehenya.domain.rng import Rng
from zehenya.domain.rolls import roll_luck

Fate = Literal["death", "thread", "near"]
"""Morte, Por um fio e Quase Morte. No inimigo: morre, fora de ação e foge."""
Mortality = Literal["normal", "gentle", "merciless"]
"""Normal, Branda (ninguém morre) e Implacável (sem o save do começo da luta)."""

Level = Annotated[int, Field(ge=1, le=12)]
Count = Annotated[int, Field(ge=0)]


class DeathRules(Definition):
    """`data/rules/death.json` (docs/06 §15). `death_max` e `near_min`: as faixas da Sorte.
    `choices`: as Cicatrizes e as Heranças sorteadas para escolher. `mourning`: a Condição
    do Luto."""

    death_max: int
    near_min: int
    scar_level: Level
    grave_level: Level
    scar_limit: Count
    scar_story_points: Count
    choices: Annotated[int, Field(ge=1)]
    heritage_aspect_level: Level
    heritage_flaw_level: Level
    mourning: str


class ScarDef(FlawDef):
    """Uma Cicatriz de `data/scars/`: a marca é um Defeito, com `when`, que só vem de
    Cicatriz. `limit`: o Limite que chegou a 0. `tags`: as do golpe em que ela combina
    (a parte do corpo, o fogo, o medo); vazia, combina com qualquer golpe."""

    limit: LimitName
    tags: tuple[str, ...] = ()


@dataclass(frozen=True)
class DeathRoll:
    """Os dados, os Pontos de Sorte e o que eles deram."""

    dice: tuple[int, ...]
    points: int
    fate: Fate


@dataclass(frozen=True)
class Fall:
    """Quem do grupo chegou a 0 na luta: a Rolagem de Morte, o Limite e as tags do golpe,
    para a cena depois da luta resolver."""

    id: str
    roll: DeathRoll
    limit: LimitName
    blow: frozenset[str] = frozenset()


@dataclass(frozen=True)
class Heritage:
    """Um par da Herança: o Aspecto e o Defeito que o herdeiro recebe do morto."""

    aspect: str
    flaw: str


class DeathError(ValueError):
    """A escolha não vale: Cicatriz de outro Limite, herdeiro que já tem o Aspecto."""


def fate_of(points: int, rules: DeathRules, mortality: Mortality = "normal") -> Fate:
    """O que os Pontos de Sorte dão. Na Branda, a Morte vira Por um fio."""
    if points >= rules.near_min:
        return "near"
    if points <= rules.death_max and mortality != "gentle":
        return "death"
    return "thread"


def death_roll(rng: Rng, rules: DeathRules, mortality: Mortality = "normal") -> DeathRoll:
    """A Rolagem de Morte: uma Rolagem de Sorte, na frente do jogador (p. 48)."""
    luck = roll_luck(rng)
    return DeathRoll(luck.dice, luck.points, fate_of(luck.points, rules, mortality))


def scar_options(
    character: Character,
    limit: LimitName,
    blow: frozenset[str],
    scars: Mapping[str, ScarDef],
    rules: DeathRules,
    rng: Rng,
) -> tuple[ScarDef, ...]:
    """Sorteia as Cicatrizes a escolher: do Limite, que o personagem ainda não tem; das que
    combinam com o golpe, se houver bastantes."""
    had = {trait.id for trait in character.marks}
    candidates = [s for s in scars.values() if s.limit == limit and s.id not in had]
    fitting = [s for s in candidates if not s.tags or set(s.tags) & blow]
    pool = fitting if len(fitting) >= rules.choices else candidates
    return tuple(_pick(pool, rules.choices, rng))


def take_scar(
    character: Character,
    scar: ScarDef,
    rules: DeathRules,
    max_story_points: int,
    *,
    grave: bool = False,
) -> Character:
    """A Cicatriz escolhida: a marca, o Limite mais forte e 1 PE, que se perde se já há o
    máximo (docs/06 §5, "Pontos de Estória")."""
    if any(trait.id == scar.id for trait in character.marks):
        raise DeathError(f"'{character.id}' já tem a Cicatriz '{scar.id}'")
    level = rules.grave_level if grave else rules.scar_level
    limits = {**character.limits, scar.limit: character.limits[scar.limit] + rules.scar_limit}
    points = min(character.story_points + rules.scar_story_points, max_story_points)
    return character.model_copy(
        update={
            "marks": (*character.marks, Trait(id=scar.id, level=level)),
            "limits": limits,
            "story_points": max(points, character.story_points),
        }
    )


def mourn(party: Sequence[Character], gone: Character, rules: DeathRules) -> tuple[Character, ...]:
    """Quem fica recebe `Luto` do Nível do Laço positivo com quem morreu. Se já está de
    Luto, fica o maior."""
    found: list[Character] = []
    for member in party:
        level = next((b.level for b in member.bonds if b.id == gone.id), 0)
        if member.id == gone.id or level <= 0:
            found.append(member)
            continue
        kept = [c for c in member.conditions if c.definition != rules.mourning]
        before = next((c.level for c in member.conditions if c.definition == rules.mourning), 0)
        grief = Lasting(definition=rules.mourning, level=max(level, before))
        found.append(member.model_copy(update={"conditions": (*kept, grief)}))
    return tuple(found)


def leave(
    party: Sequence[Character], gone: Character, rules: DeathRules, *, dead: bool
) -> tuple[Character, ...]:
    """Tira do grupo quem morreu ou se aposentou. A morte deixa Luto; a ordem fica, e o
    primeiro que sobra é o protagonista."""
    kept = tuple(member for member in party if member.id != gone.id)
    return mourn(kept, gone, rules) if dead else kept


def heritages(
    dead: Character,
    heir: Character,
    aspects: Mapping[str, AspectDef],
    rules: DeathRules,
    rng: Rng,
) -> tuple[Heritage, ...]:
    """Sorteia os pares da Herança: Aspectos do morto que o herdeiro não tem (fora as
    Escolas, que pedem professor) e Defeitos dele que o herdeiro não tem."""
    known = {trait.id for trait in heir.aspects()}
    marked = {trait.id for trait in heir.flaws()}
    offered = [t.id for t in dead.aspects() if t.id not in known and aspects[t.id].school is None]
    flaws = list(dict.fromkeys(t.id for t in dead.flaws() if t.id not in marked))
    count = min(rules.choices, len(offered), len(flaws))
    chosen = _pick(offered, count, rng)
    burdens = _pick(flaws, count, rng)
    return tuple(Heritage(a, f) for a, f in zip(chosen, burdens, strict=True))


def inherit(heir: Character, heritage: Heritage, rules: DeathRules) -> Character:
    """O herdeiro recebe o par: o Aspecto no Tema com menos Aspectos, e o Defeito entre as
    marcas."""
    if any(t.id == heritage.aspect for t in heir.aspects()):
        raise DeathError(f"'{heir.id}' já tem o Aspecto '{heritage.aspect}'")
    if not heir.themes:
        raise DeathError(f"'{heir.id}' não tem Tema")
    index = min(range(len(heir.themes)), key=lambda i: len(heir.themes[i].aspects))
    theme = heir.themes[index]
    aspect = Trait(id=heritage.aspect, level=rules.heritage_aspect_level)
    themes = list(heir.themes)
    themes[index] = theme.model_copy(update={"aspects": (*theme.aspects, aspect)})
    flaw = Trait(id=heritage.flaw, level=rules.heritage_flaw_level)
    return heir.model_copy(update={"themes": tuple(themes), "marks": (*heir.marks, flaw)})


def _pick[T](pool: Sequence[T], count: int, rng: Rng) -> list[T]:
    """`count` itens diferentes de `pool`, sorteados, na ordem do sorteio."""
    left = list(pool)
    found: list[T] = []
    for _ in range(min(count, len(left))):
        (face,) = rng.roll(1, len(left))
        found.append(left.pop(face - 1))
    return found
