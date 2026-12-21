"""Magia: Formas, Métodos, o lançamento e o Grimório (docs/06 §14).

O Poder se escolhe antes de rolar, até a Escola + outro Aspecto mágico, e se paga
sempre (ADR-0021). O que cada Forma faz por Método vem de `data/magic/`.
"""

from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from typing import Annotated, Literal, Self

from pydantic import Field, model_validator

from zehenya.domain.conditions import split_power
from zehenya.domain.labels import Definition, Entry
from zehenya.domain.rng import Rng
from zehenya.domain.rolls import KEPT_DICE, SIDES, Outcome, kept_sum, outcome_of, power_result

School = Literal["elementalism", "illusion", "arcanism", "conjuration", "thaumaturgy"]
# En: em si ou na arma; Po: à distância; In: ao toque (o jogo usa três, ADR-0021).
Method = Literal["en", "po", "in"]
Reach = Literal["self", "touch", "ranged"]

# Uma Escola ensina uma Forma por Nível, até o 6 (docs/06 §14, "Grimório").
MAX_SCHOOL_LEVEL = 6

# A soma das partes da divisão aceita esta folga, por causa dos decimais.
_SPLIT_TOLERANCE = 1e-6


class Share(Definition):
    """Uma parte da divisão padrão. `carries_tags`: a Condição leva as tags da Forma."""

    condition: str
    share: Annotated[float, Field(gt=0, le=1)]
    carries_tags: bool = False


class MethodDef(Definition):
    """O que a Forma faz por um Método. `range` e `area` em quadrados de 75 cm.

    `push`: o Poder final também empurra, 1 quadrado por ponto, até o teto do combate.
    `reaction`: serve de Reação, com Z ou X, como a Barreira por En (F3-09).
    """

    text_key: str
    reach: Reach
    range: int = 0
    area: Annotated[int, Field(ge=1)] = 1
    tags: tuple[str, ...] = ()
    split: tuple[Share, ...] = ()
    extra_action: bool = False
    push: bool = False
    reaction: bool = False

    @model_validator(mode="after")
    def _check(self) -> Self:
        if (self.reach == "ranged") != (self.range > 0):
            raise ValueError("range: maior que 0 só, e sempre, no alcance ranged")
        if not self.split and not self.push:
            raise ValueError("split: vazio só quando o Método empurra (push)")
        total = sum(share.share for share in self.split)
        if self.split and abs(total - 1) > _SPLIT_TOLERANCE:
            raise ValueError(f"split: as partes somam {total}, e precisam somar 1")
        return self


class FormDef(Entry):
    """Uma Forma de Magia. Sem Métodos, ainda não está pronta no jogo."""

    school: School
    grade: Annotated[int, Field(ge=1, le=6)]
    name_key: str
    tags: tuple[str, ...] = ()
    methods: dict[Method, MethodDef] = Field(default_factory=dict)

    @property
    def available(self) -> bool:
        return bool(self.methods)


class MagicRules(Definition):
    """`data/rules/magic.json`: o bônus da magia na rolagem e quanto dura a zona que ela deixa."""

    roll_bonus: int
    zone_rounds: int


def max_power(school_level: int, helper_level: int = 0) -> int:
    """O Poder máximo de uma magia: o Nível da Escola + o de outro Aspecto mágico que combine."""
    return school_level + helper_level


@dataclass(frozen=True)
class Cast:
    """Um lançamento. `power` negativo: a magia volta em quem a fez, com esse Nível."""

    dice: tuple[int, ...]
    total: int
    outcome: Outcome
    chosen: int
    cost: int
    power: int


def cast(
    chosen: int, cap: int, modifiers: int, rng: Rng, rules: MagicRules, boosts: int = 0
) -> Cast:
    """Rola 2d12 + o Poder escolhido + `modifiers` (Condições, Vantagens, Defeitos) + o bônus.

    O custo é o escolhido, mesmo na Falha. O grau diz quanto dele vira efeito, sem o piso
    de 2. Os itens que reforçam somam no efeito até o mesmo tanto do escolhido.
    """
    if not 1 <= chosen <= cap:
        raise ValueError(f"Poder escolhido {chosen} fora de 1 a {cap}")
    return resolve_cast(rng.roll(KEPT_DICE, SIDES), chosen, modifiers, rules, boosts)


def resolve_cast(
    dice: Sequence[int], chosen: int, modifiers: int, rules: MagicRules, boosts: int = 0
) -> Cast:
    """A conta do `cast` com dados já rolados: numa área, um lançamento serve a todos os alvos,
    cada um com as próprias Vantagens em `modifiers` (docs/06 §1, "Ordem de resolução")."""
    total = kept_sum(dice) + chosen + modifiers + rules.roll_bonus
    outcome = outcome_of(total)
    return Cast(tuple(dice), total, outcome, chosen, chosen, cast_power(outcome, chosen, boosts))


def cast_power(outcome: Outcome, chosen: int, boosts: int = 0) -> int:
    """Quanto do Poder escolhido vira efeito nesse grau, sem o piso de 2."""
    power = power_result(outcome, chosen, minimum=0)
    if power > 0:
        # Um item que atrapalha (invert_item) tira efeito, mas nunca faz a magia voltar.
        power = max(power + min(boosts, chosen), 0)
    return power


@dataclass(frozen=True)
class Infliction:
    """Uma Condição a aplicar, com as tags que ela leva."""

    condition: str
    level: int
    extra_tags: frozenset[str]


def inflictions(form: FormDef, method: Method, power: int) -> tuple[Infliction, ...]:
    """Divide o Poder final pela divisão padrão do Método. Partes com Nível 0 ficam de fora."""
    shares = form.methods[method].split
    levels = split_power(power, [share.share for share in shares]) if shares else []
    carried = frozenset(form.tags)
    return tuple(
        Infliction(share.condition, level, carried if share.carries_tags else frozenset())
        for share, level in zip(shares, levels, strict=True)
        if level > 0
    )


def action_tags(form: FormDef, method: Method) -> frozenset[str]:
    """As tags que a magia leva ao alvo: as da Forma e as do Método."""
    return frozenset(form.tags) | frozenset(form.methods[method].tags)


@dataclass(frozen=True)
class Grimoire:
    """As Formas que o personagem conhece. `picks`: as que vieram de uma escolha de Nível."""

    forms: frozenset[str] = field(default_factory=frozenset)
    picks: frozenset[str] = field(default_factory=frozenset)


class LearnError(ValueError):
    """A Forma não pode ser aprendida agora."""


def pending_picks(
    grimoire: Grimoire, school: School, level: int, forms: Mapping[str, FormDef]
) -> int:
    """Quantas escolhas de Nível faltam nessa Escola: uma por Nível, até o 6."""
    used = sum(1 for form_id in grimoire.picks if forms[form_id].school == school)
    return max(min(level, MAX_SCHOOL_LEVEL) - used, 0)


def options(
    grimoire: Grimoire, school: School, level: int, forms: Mapping[str, FormDef]
) -> tuple[FormDef, ...]:
    """As Formas que se pode escolher: da Escola, até o Nível, prontas e ainda não conhecidas."""
    found = (
        form
        for form in forms.values()
        if form.school == school and _learnable(grimoire, form, level)
    )
    return tuple(sorted(found, key=lambda form: (form.grade, form.id)))


def pick(grimoire: Grimoire, form: FormDef, level: int, forms: Mapping[str, FormDef]) -> Grimoire:
    """Aprende uma Forma com a escolha de um Nível da Escola."""
    if pending_picks(grimoire, form.school, level, forms) == 0:
        raise LearnError(f"nenhuma escolha de Nível sobrando em {form.school}")
    if not _learnable(grimoire, form, level):
        raise LearnError(f"a Forma '{form.id}' não pode ser escolhida no Nível {level}")
    return Grimoire(grimoire.forms | {form.id}, grimoire.picks | {form.id})


def read_book(grimoire: Grimoire, form: FormDef, level: int) -> Grimoire:
    """Aprende uma Forma lendo um grimório, sem gastar a escolha do Nível."""
    if not _learnable(grimoire, form, level):
        raise LearnError(f"o grimório de '{form.id}' não ensina no Nível {level}")
    return Grimoire(grimoire.forms | {form.id}, grimoire.picks)


def _learnable(grimoire: Grimoire, form: FormDef, level: int) -> bool:
    return form.available and form.grade <= level and form.id not in grimoire.forms
