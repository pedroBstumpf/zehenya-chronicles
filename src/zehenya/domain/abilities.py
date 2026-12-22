"""Habilidades (docs/06 §4, "Habilidades"): o que cabe em cada Aspecto, as escolhas nos
Níveis 3 e 6 e o que cada uma vale na luta.

As definições vêm de `data/abilities/`. Cada uma diz o efeito (`effect`), que o combate
lê, e os números do Nv. 1 e do Nv. 2. **Onde cabe** sai das situações do Aspecto: Defensor
cabe em quem bloqueia, esquiva ou resiste; Maestria, só em Aspecto mágico ou Escola.

**Quando vale**: as que mudam a rolagem valem quando o Aspecto dela entra no par (`ROLLED`);
as outras, sempre. A ficha guarda as escolhas como pares (Aspecto, Habilidade); a mesma
duas vezes no mesmo Aspecto é o Nv. 2.
"""

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from typing import Annotated, Literal, Self

from pydantic import Field, model_validator

from zehenya.domain.characters import AbilityPick, AspectDef, Character
from zehenya.domain.combat_rules import Gain
from zehenya.domain.labels import Entry, LimitName, Situation

Effect = Literal[
    "extra_action",
    "raise_level",
    "out_of_turn",
    "cheaper_magic",
    "pierce",
    "later_fatigue",
    "guard",
    "counter",
    "raise_limit",
    "healer",
    "hidden_bonus",
    "bigger_area",
    "reroll",
]
# As que só valem quando o Aspecto delas entra na rolagem.
ROLLED: frozenset[Effect] = frozenset(
    {
        "extra_action",
        "raise_level",
        "cheaper_magic",
        "pierce",
        "later_fatigue",
        "counter",
        "healer",
        "hidden_bonus",
        "bigger_area",
    }
)
RANKS = 2
Pair = tuple[int, int]


class AbilityDef(Entry):
    """Uma Habilidade de `data/abilities/`.

    `values`, do Nv. 1 e do Nv. 2, conforme o efeito: ações a mais (`extra_action`), Níveis
    a mais (`raise_level`), usos por Cena (`out_of_turn`, `reroll`), Mana a menos
    (`cheaper_magic`), usos por rodada (`guard`), Reações sem cansaço (`later_fatigue`),
    passos de área (`bigger_area`) ou **meios Níveis do Aspecto** (`pierce`, `counter`,
    `raise_limit`, `healer`, `hidden_bonus`: 2 é o Nível inteiro).

    `bonus`: o +2 por Nível de diferença do Poderoso, o +4 na rolagem da Segunda Chance.
    `cap`: o teto do `bonus` do Poderoso. `bare`: no Nv. 2 a Precisão ignora os itens da
    Reação. `failure`: a Condição de quem falha com ela (Engrandecer).

    Onde cabe: `situations`, se o Aspecto soma em uma delas (as Escolas somam na magia);
    vazia, em todos. `magic`: só em Aspecto mágico. `waiting_key`: a chave do motivo de ficar
    apagada até o sistema dela chegar.
    """

    name_key: str
    text_key: str
    effect: Effect
    values: Pair
    bonus: Pair = (0, 0)
    cap: Annotated[int, Field(ge=0)] = 0
    bare: bool = False
    failure: Gain | None = None
    limit: LimitName | None = None
    situations: tuple[Situation, ...] = ()
    magic: bool = False
    waiting_key: str | None = None

    @model_validator(mode="after")
    def _check(self) -> Self:
        if (self.effect == "raise_limit") != (self.limit is not None):
            raise ValueError("limit: só, e sempre, no efeito raise_limit")
        return self


class AbilityError(ValueError):
    """A escolha não vale: o Aspecto não pede Habilidade, ou ela não cabe nele."""


def situations_of(aspect: AspectDef) -> frozenset[Situation]:
    """Onde o Aspecto soma; a Escola soma na magia."""
    found: set[Situation] = {support.situation for support in aspect.supports}
    if aspect.school is not None:
        found.add("magic")
    return frozenset(found)


def fits(ability: AbilityDef, aspect: AspectDef) -> bool:
    """A Habilidade faz sentido para o Aspecto (docs/06 §4: o papel do Narrador)."""
    if ability.magic and not aspect.magic:
        return False
    return not ability.situations or bool(situations_of(aspect) & set(ability.situations))


def slots(level: int, levels: Sequence[int]) -> int:
    """Quantas Habilidades o Aspecto nesse Nível já deu: uma no 3, outra no 6."""
    return sum(1 for needed in levels if level >= needed)


def chosen(picks: Sequence[AbilityPick], aspect: str) -> tuple[str, ...]:
    """As Habilidades escolhidas no Aspecto, em ordem; a repetida conta duas vezes."""
    return tuple(pick.ability for pick in picks if pick.aspect == aspect)


def owed(
    levels: Mapping[str, int], picks: Sequence[AbilityPick], thresholds: Sequence[int]
) -> dict[str, int]:
    """As escolhas que faltam em cada Aspecto, pelo Nível dele (`levels`)."""
    found = {
        aspect: slots(level, thresholds) - len(chosen(picks, aspect))
        for aspect, level in levels.items()
    }
    return {aspect: left for aspect, left in found.items() if left > 0}


def options(
    aspect: AspectDef, picks: Sequence[AbilityPick], abilities: Mapping[str, AbilityDef]
) -> tuple[AbilityDef, ...]:
    """O que se pode escolher no Aspecto: as que cabem e não esperam um sistema. A que já
    está nele vale de novo, e vira Nv. 2."""
    return tuple(a for a in abilities.values() if fits(a, aspect) and a.waiting_key is None)


def waiting(aspect: AspectDef, abilities: Mapping[str, AbilityDef]) -> tuple[AbilityDef, ...]:
    """As que caberiam no Aspecto, mas esperam um sistema: a tela as mostra apagadas."""
    return tuple(a for a in abilities.values() if fits(a, aspect) and a.waiting_key is not None)


def add_pick(
    picks: Sequence[AbilityPick],
    aspect: AspectDef,
    level: int,
    ability: str,
    abilities: Mapping[str, AbilityDef],
    thresholds: Sequence[int],
) -> tuple[AbilityPick, ...]:
    """As escolhas com mais uma, se o Aspecto ainda deve uma e ela cabe nele."""
    if len(chosen(picks, aspect.id)) >= slots(level, thresholds):
        raise AbilityError(f"'{aspect.id}' não tem Habilidade a escolher")
    definition = abilities.get(ability)
    if definition is None or definition not in options(aspect, picks, abilities):
        raise AbilityError(f"'{ability}' não cabe em '{aspect.id}'")
    return (*picks, AbilityPick(aspect=aspect.id, ability=ability))


def pick(
    character: Character,
    aspect: str,
    ability: str,
    aspects: Mapping[str, AspectDef],
    abilities: Mapping[str, AbilityDef],
    thresholds: Sequence[int],
) -> Character:
    """A ficha com a Habilidade escolhida no Aspecto."""
    level = next((t.level for t in character.aspects() if t.id == aspect), 0)
    if not level:
        raise AbilityError(f"'{aspect}' não está na ficha")
    found = add_pick(character.abilities, aspects[aspect], level, ability, abilities, thresholds)
    return character.model_copy(update={"abilities": found})


def owed_by(character: Character, thresholds: Sequence[int]) -> dict[str, int]:
    """As escolhas que faltam na ficha, por Aspecto."""
    levels = {trait.id: trait.level for trait in character.aspects()}
    return owed(levels, character.abilities, thresholds)


def problems(
    character: Character,
    aspects: Mapping[str, AspectDef],
    abilities: Mapping[str, AbilityDef],
    thresholds: Sequence[int],
) -> list[str]:
    """O que as Habilidades da ficha ferem: refaz as escolhas uma a uma e diz as que faltam."""
    found: list[str] = []
    levels = {trait.id: trait.level for trait in character.aspects()}
    picks: tuple[AbilityPick, ...] = ()
    for chosen_pick in character.abilities:
        if chosen_pick.aspect not in levels:
            found.append(f"a Habilidade '{chosen_pick.ability}' cita '{chosen_pick.aspect}'")
            continue
        try:
            picks = add_pick(
                picks,
                aspects[chosen_pick.aspect],
                levels[chosen_pick.aspect],
                chosen_pick.ability,
                abilities,
                thresholds,
            )
        except AbilityError as error:
            found.append(str(error))
    found += [
        f"'{a}' ainda pede {n} Habilidade(s)" for a, n in owed_by(character, thresholds).items()
    ]
    return found


# --- Na luta -----------------------------------------------------------------------------


@dataclass(frozen=True)
class Talent:
    """Uma Habilidade na luta: a definição, o Aspecto dela, o Nível dele e o Nv. (1 ou 2)."""

    ability: AbilityDef
    aspect: str
    level: int
    rank: int

    @property
    def effect(self) -> Effect:
        return self.ability.effect

    @property
    def value(self) -> int:
        return self.ability.values[self.rank - 1]

    @property
    def bonus(self) -> int:
        return self.ability.bonus[self.rank - 1]

    @property
    def scaled(self) -> int:
        """O `value` em meios Níveis do Aspecto: metade, o Nível inteiro, o dobro."""
        return self.level * self.value // 2


def talents(
    picks: Sequence[AbilityPick], levels: Mapping[str, int], abilities: Mapping[str, AbilityDef]
) -> tuple[Talent, ...]:
    """As Habilidades da ficha, prontas para a luta. As que esperam um sistema ficam fora."""
    found: list[Talent] = []
    for aspect, level in levels.items():
        mine = chosen(picks, aspect)
        for ability_id in dict.fromkeys(mine):
            definition = abilities[ability_id]
            if definition.waiting_key is None:
                rank = min(mine.count(ability_id), RANKS)
                found.append(Talent(definition, aspect, level, rank))
    return tuple(found)


def limits_of(character: Character, abilities: Mapping[str, AbilityDef]) -> dict[LimitName, int]:
    """Os Limites da ficha com as Habilidades de Limite: o que a ficha e a luta mostram."""
    levels = {trait.id: trait.level for trait in character.aspects()}
    return raised_limits(character.limits, talents(character.abilities, levels, abilities))


def raised_limits(limits: Mapping[LimitName, int], found: Sequence[Talent]) -> dict[LimitName, int]:
    """Os Limites com Auto Defesa, Fortitude e Guarnecido: o Nível do Aspecto (Nv. 2: o
    dobro)."""
    raised = dict(limits)
    for talent in found:
        if talent.effect == "raise_limit" and talent.ability.limit is not None:
            raised[talent.ability.limit] += talent.scaled
    return raised


def grown_area(side: int, steps: int) -> int:
    """O lado da área depois de Engrandecer: 1 → 2 → 4 → 6, um passo por vez."""
    for _ in range(steps):
        side = 2 if side < 2 else side + 2
    return side


def fatigue_index(reactions: int, free: int) -> int:
    """A linha da tabela do cansaço: as `free` primeiras Reações não cansam (Defensor)."""
    return max(reactions - max(free - 1, 0), 0)
