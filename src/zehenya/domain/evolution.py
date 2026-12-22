"""Evolução (docs/06 §5): Treino, Forma por Treino, XP, Nível e Pontos de Estória.

**Treino**: cada rolagem com risco dá Sucessos aos Aspectos que entraram nela (`Practice`),
pela tabela de `rules/evolution.json`, até `scene_cap` por Aspecto em cada Cena. Os
Sucessos vão para os espaços de Treino da ficha (`Training`), dois por Tema. Ao juntar
os necessários, o Aspecto sobe 1 Nível, ou entra no Tema no Nível 1, se é novo; com a
Escola no Nível máximo, um espaço pode treinar uma Forma da Escola.

**XP**: completar um Treino dá o Nível alcançado. Cada Nível de personagem pede `Nível *
xp_per_level`, dá 1 PE e pontos de barra; o que sobra do XP passa adiante.

Tudo aqui é imutável: cada função recebe a ficha e devolve outra, com o que cresceu
(`Growth`) para a tela contar ao jogador.
"""

from collections import Counter
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass
from typing import Annotated, Literal, Self

from pydantic import Field, model_validator

from zehenya.domain import abilities
from zehenya.domain.abilities import AbilityDef, AbilityError, owed_by, slots
from zehenya.domain.characters import AspectDef, Character, Training, Trait
from zehenya.domain.labels import Definition, LimitName
from zehenya.domain.magic import FormDef, Grimoire, School, options, pending_picks
from zehenya.domain.rolls import Outcome

FORM = "form:"
"""O prefixo das Formas na lista do que se pode treinar (`trainable`)."""

Count = Annotated[int, Field(ge=0)]


class EvolutionRules(Definition):
    """`data/rules/evolution.json` (docs/06 §5).

    `successes`: os Sucessos de cada grau. `new_aspect`: os necessários para um Aspecto
    novo; depois, `per_level` vezes o Nível atual, até `max_level`. `scene_cap`: o teto de
    Sucessos por Aspecto em cada Cena. `story_point_successes`: o que 1 PE dá no Treino;
    `flaw_reduction`: quantos Níveis tira de um Defeito. `xp_per_level`: o XP de cada Nível
    é ele vezes o Nível; `bar_points`: os pontos de barra que cada Nível dá.
    """

    successes: dict[Outcome, int]
    new_aspect: Annotated[int, Field(ge=1)]
    per_level: Annotated[int, Field(ge=1)]
    max_level: Annotated[int, Field(ge=1, le=12)]
    slots_per_theme: Annotated[int, Field(ge=0)]
    scene_cap: Annotated[int, Field(ge=1)]
    story_point_successes: Count
    max_story_points: Count
    starting_story_points: Count
    flaw_reduction: Count
    xp_per_level: Annotated[int, Field(ge=1)]
    bar_points: Count

    @model_validator(mode="after")
    def _every_outcome(self) -> Self:
        missing = set(Outcome) - set(self.successes)
        if missing:
            raise ValueError(f"successes: faltam {sorted(missing)}")
        return self


@dataclass(frozen=True)
class EvolutionBook:
    """Tudo o que a evolução lê de `data/`."""

    rules: EvolutionRules
    aspects: Mapping[str, AspectDef]
    forms: Mapping[str, FormDef]
    abilities: Mapping[str, AbilityDef]
    ability_levels: tuple[int, ...]


class EvolutionError(ValueError):
    """A escolha não vale: espaço ocupado, sem PE, Aspecto no máximo."""


@dataclass(frozen=True)
class Practice:
    """Uma rolagem com risco: quem rolou, os ids dos Aspectos que entraram (ou que apoiariam,
    nos que se quer aprender) e o grau."""

    fighter: str
    aspects: frozenset[str]
    outcome: Outcome


GrowthKind = Literal["progress", "aspect", "learned", "form", "level", "lost_point", "ability"]


@dataclass(frozen=True)
class Growth:
    """O que cresceu, para o resumo. `progress`: Sucessos do espaço (`value` de `needed`);
    `aspect`: subiu ao Nível `value`; `learned`: Aspecto novo; `form`: Forma aprendida, do
    Grau `value`; `level`: o personagem chegou ao Nível `value`; `lost_point`: o PE do Nível
    se perdeu, porque já havia o máximo; `ability`: o Aspecto chegou a um Nível que dá uma
    Habilidade, a escolher na aba Evolução."""

    kind: GrowthKind
    id: str = ""
    value: int = 0
    needed: int = 0


def scene_gains(practices: Iterable[Practice], rules: EvolutionRules) -> dict[str, dict[str, int]]:
    """Os Sucessos de cada Aspecto de cada um numa Cena, com o teto (`scene_cap`)."""
    found: dict[str, Counter[str]] = {}
    for practice in practices:
        gain = rules.successes[practice.outcome]
        counter = found.setdefault(practice.fighter, Counter())
        for aspect in practice.aspects:
            counter[aspect] += gain
    return {
        fighter: {aspect: min(total, rules.scene_cap) for aspect, total in counter.items()}
        for fighter, counter in found.items()
    }


def needed(level: int, rules: EvolutionRules) -> int:
    """Os Sucessos para passar do Nível `level` ao seguinte; do 0, aprender o Aspecto."""
    return rules.new_aspect if level == 0 else level * rules.per_level


def xp_to_next(level: int, rules: EvolutionRules) -> int:
    """O XP que o Nível `level` pede para passar ao seguinte."""
    return level * rules.xp_per_level


def progress(
    character: Character, theme: int, slot: int, book: EvolutionBook
) -> tuple[int, int] | None:
    """Os Sucessos do espaço e os necessários; `None` no espaço livre."""
    training = character.themes[theme].training
    if not 0 <= slot < len(training) or training[slot].empty:
        return None
    current = training[slot]
    if current.form is not None:
        return current.successes, needed(book.forms[current.form].grade - 1, book.rules)
    level = next((a.level for a in character.aspects() if a.id == current.aspect), 0)
    return current.successes, needed(level, book.rules)


# --- Treino ------------------------------------------------------------------------------


def train(
    character: Character, gains: Mapping[str, int], book: EvolutionBook
) -> tuple[Character, tuple[Growth, ...]]:
    """Os Sucessos de uma Cena nos espaços de Treino. Uma Forma junta os da Escola dela."""
    growth: list[Growth] = []
    for theme_index, theme in enumerate(character.themes):
        for slot_index, slot in enumerate(theme.training):
            key = _practiced(slot, book)
            if key is None or key not in gains:
                continue
            successes = max(slot.successes + gains[key], 0)
            character = _with_slot(character, theme_index, slot_index, successes)
            character, grown = _settle(character, theme_index, slot_index, book)
            growth += grown
    return character, tuple(growth)


def after_scene(
    party: Sequence[Character], practices: Iterable[Practice], book: EvolutionBook
) -> tuple[tuple[Character, ...], dict[str, tuple[Growth, ...]]]:
    """O Treino de uma Cena para o grupo todo: as fichas novas e o que cresceu em quem."""
    gains = scene_gains(practices, book.rules)
    evolved: list[Character] = []
    growth: dict[str, tuple[Growth, ...]] = {}
    for character in party:
        trained, grown = train(character, gains.get(character.id, {}), book)
        evolved.append(trained)
        if grown:
            growth[character.id] = grown
    return tuple(evolved), growth


def set_training(
    character: Character,
    theme: int,
    slot: int,
    book: EvolutionBook,
    *,
    aspect: str | None = None,
    form: str | None = None,
    party: Sequence[Character] = (),
) -> Character:
    """Põe um Aspecto ou uma Forma no espaço, que começa do zero; sem nenhum, esvazia.

    O Aspecto é do próprio Tema ou um novo; uma Forma, só com a Escola no máximo. `party`:
    quem pode ensinar um Aspecto que pede professor."""
    if not 0 <= slot < book.rules.slots_per_theme:
        raise EvolutionError(f"o Tema tem {book.rules.slots_per_theme} espaços de Treino")
    wanted = f"{FORM}{form}" if form is not None else aspect
    if wanted is not None and wanted not in trainable(character, theme, book, party, slot):
        raise EvolutionError(f"'{wanted}' não se treina neste espaço")
    current = list(character.themes[theme].training)
    current += [Training()] * (slot + 1 - len(current))
    current[slot] = Training(aspect=aspect, form=form)
    while current and current[-1].empty:
        current.pop()
    return _with_theme(character, theme, training=tuple(current))


def trainable(
    character: Character,
    theme: int,
    book: EvolutionBook,
    party: Sequence[Character] = (),
    slot: int | None = None,
) -> list[str]:
    """O que se pode pôr num espaço do Tema: os Aspectos dele abaixo do máximo, os novos que
    se pode aprender e, com a Escola no máximo, as Formas dela (`form:<id>`). Fica de fora o
    que outro espaço já treina; `slot` é o espaço que vai mudar."""
    top = book.rules.max_level
    busy = {
        _target(s)
        for t_index, t in enumerate(character.themes)
        for s_index, s in enumerate(t.training)
        if (t_index, s_index) != (theme, slot) and not s.empty
    }
    own = [a.id for a in character.themes[theme].aspects if a.level < top]
    known = {a.id for a in character.aspects()}
    new = [
        aspect_id
        for aspect_id, definition in book.aspects.items()
        if aspect_id not in known
        and (not definition.needs_teacher or _taught(character, aspect_id, party))
    ]
    forms = [
        f"{FORM}{form.id}"
        for school, level in _schools(character, book).items()
        if level >= top
        for form in options(Grimoire(frozenset(character.forms)), school, top, book.forms)
    ]
    return [target for target in (*own, *sorted(new), *forms) if target not in busy]


def _taught(character: Character, aspect_id: str, party: Sequence[Character]) -> bool:
    """Alguém do grupo, com quem há Laço, tem o Aspecto (docs/06 §5, "Pré-requisito")."""
    bonded = {bond.id for bond in character.bonds if bond.level > 0}
    return any(
        other.id in bonded and any(a.id == aspect_id for a in other.aspects()) for other in party
    )


def _target(slot: Training) -> str:
    return f"{FORM}{slot.form}" if slot.form is not None else slot.aspect or ""


def _practiced(slot: Training, book: EvolutionBook) -> str | None:
    """O id de Aspecto cujas rolagens contam: o próprio, ou a Escola da Forma."""
    if slot.form is not None:
        return book.forms[slot.form].school
    return slot.aspect


def _settle(
    character: Character, theme: int, slot: int, book: EvolutionBook
) -> tuple[Character, list[Growth]]:
    """Completa o Treino quantas vezes os Sucessos derem; senão, conta o progresso."""
    growth: list[Growth] = []
    rules = book.rules
    while True:
        training = character.themes[theme].training[slot]
        if training.form is not None:
            form = book.forms[training.form]
            cost = needed(form.grade - 1, rules)
            if training.successes < cost:
                growth.append(Growth("progress", form.id, training.successes, cost))
                return character, growth
            character = character.model_copy(update={"forms": (*character.forms, form.id)})
            character = _with_slot(character, theme, slot, None)
            growth.append(Growth("form", form.id, form.grade))
            character, grown = gain_xp(character, form.grade, rules)
            return character, growth + grown
        aspect = training.aspect or ""
        level = next((a.level for a in character.aspects() if a.id == aspect), 0)
        cost = needed(level, rules)
        if level >= rules.max_level or training.successes < cost:
            if level < rules.max_level:
                growth.append(Growth("progress", aspect, training.successes, cost))
            return character, growth
        character = _with_slot(character, theme, slot, training.successes - cost)
        character = _raise(character, theme, aspect)
        growth.append(Growth("learned" if level == 0 else "aspect", aspect, level + 1))
        if slots(level + 1, book.ability_levels) > slots(level, book.ability_levels):
            growth.append(Growth("ability", aspect, level + 1))
        character, grown = gain_xp(character, level + 1, rules)
        growth += grown


def _raise(character: Character, theme: int, aspect: str) -> Character:
    """O Aspecto sobe 1 Nível onde está; o novo entra no Tema do espaço, no Nível 1."""
    themes = []
    found = False
    for t in character.themes:
        aspects = tuple(
            Trait(id=a.id, level=a.level + 1) if a.id == aspect else a for a in t.aspects
        )
        found = found or aspects != t.aspects
        themes.append(t.model_copy(update={"aspects": aspects}))
    if not found:
        mine = themes[theme]
        themes[theme] = mine.model_copy(
            update={"aspects": (*mine.aspects, Trait(id=aspect, level=1))}
        )
    return character.model_copy(update={"themes": tuple(themes)})


def _with_slot(character: Character, theme: int, slot: int, successes: int | None) -> Character:
    """Muda os Sucessos do espaço; `None` o esvazia (a Forma aprendida)."""
    training = list(character.themes[theme].training)
    training[slot] = (
        Training()
        if successes is None
        else training[slot].model_copy(update={"successes": successes})
    )
    while training and training[-1].empty:
        training.pop()
    return _with_theme(character, theme, training=tuple(training))


def _with_theme(character: Character, index: int, **update: object) -> Character:
    themes = list(character.themes)
    themes[index] = themes[index].model_copy(update=update)
    return character.model_copy(update={"themes": tuple(themes)})


# --- Grimório ----------------------------------------------------------------------------


def _schools(character: Character, book: EvolutionBook) -> dict[School, int]:
    found: dict[School, int] = {}
    for trait in character.aspects():
        school = book.aspects[trait.id].school
        if school is not None:
            found[school] = trait.level
    return found


def pending_forms(character: Character, book: EvolutionBook) -> dict[School, int]:
    """As escolhas de Forma que os Níveis das Escolas deram e ainda faltam (docs/06 §14).

    Conta todas as Formas conhecidas como escolhas: os grimórios do mundo (F3) vão precisar
    de uma lista à parte."""
    grimoire = Grimoire(frozenset(character.forms), frozenset(character.forms))
    found = {
        school: pending_picks(grimoire, school, level, book.forms)
        for school, level in _schools(character, book).items()
    }
    return {school: count for school, count in found.items() if count}


def pick_form(character: Character, form_id: str, book: EvolutionBook) -> Character:
    """Aprende a Forma com uma escolha de Nível que falta."""
    form = book.forms[form_id]
    level = _schools(character, book).get(form.school, 0)
    if not pending_forms(character, book).get(form.school):
        raise EvolutionError(f"nenhuma escolha de Forma sobrando em {form.school}")
    if form not in options(Grimoire(frozenset(character.forms)), form.school, level, book.forms):
        raise EvolutionError(f"a Forma '{form_id}' não pode ser escolhida no Nível {level}")
    return character.model_copy(update={"forms": (*character.forms, form_id)})


# --- Habilidades --------------------------------------------------------------------------


def pending_abilities(character: Character, book: EvolutionBook) -> dict[str, int]:
    """As Habilidades que os Níveis dos Aspectos deram e ainda faltam escolher (docs/06 §4)."""
    return owed_by(character, book.ability_levels)


def pick_ability(character: Character, aspect: str, ability: str, book: EvolutionBook) -> Character:
    """Escolhe uma Habilidade no Aspecto; a mesma de novo vira Nv. 2."""
    try:
        return abilities.pick(
            character, aspect, ability, book.aspects, book.abilities, book.ability_levels
        )
    except AbilityError as error:
        raise EvolutionError(str(error)) from error


# --- XP e Nível --------------------------------------------------------------------------


def gain_xp(
    character: Character, amount: int, rules: EvolutionRules
) -> tuple[Character, list[Growth]]:
    """Soma XP. Cada Nível dá 1 PE, até o máximo (o de cima se perde), e pontos de barra."""
    growth: list[Growth] = []
    xp, level = character.xp + amount, character.level
    points, bars = character.story_points, character.bar_points
    while xp >= level * rules.xp_per_level:
        xp -= level * rules.xp_per_level
        level += 1
        growth.append(Growth("level", "", level))
        bars += rules.bar_points
        if points >= rules.max_story_points:
            growth.append(Growth("lost_point"))
        else:
            points += 1
    update = {"xp": xp, "level": level, "story_points": points, "bar_points": bars}
    return character.model_copy(update=update), growth


def raise_limit(character: Character, limit: LimitName, book: EvolutionBook) -> Character:
    """Põe um ponto de barra num Limite: +2 numa barra são dois pontos nela."""
    if character.bar_points <= 0:
        raise EvolutionError("nenhum ponto de barra para pôr")
    limits = {**character.limits, limit: character.limits[limit] + 1}
    return character.model_copy(update={"limits": limits, "bar_points": character.bar_points - 1})


# --- Pontos de Estória -------------------------------------------------------------------


def spend_on_training(
    character: Character, theme: int, slot: int, book: EvolutionBook
) -> tuple[Character, tuple[Growth, ...]]:
    """1 PE dá `story_point_successes` ao espaço, fora do teto da Cena. Num Aspecto novo,
    eles bastam para aprendê-lo na hora, no Nível 1 (docs/06 §5, "Pontos de Estória")."""
    training = character.themes[theme].training
    if not 0 <= slot < len(training) or training[slot].empty:
        raise EvolutionError("o espaço de Treino está livre")
    spent = _spend(character)
    successes = training[slot].successes + book.rules.story_point_successes
    spent = _with_slot(spent, theme, slot, successes)
    settled, growth = _settle(spent, theme, slot, book)
    return settled, tuple(growth)


def reducible_flaws(character: Character) -> tuple[Trait, ...]:
    """Os Defeitos que o PE baixa: os dos Temas, os da Idade e as marcas (Cicatrizes e
    Herança), não o voluntário."""
    return (*(theme.flaw for theme in character.themes), *character.age_flaws, *character.marks)


def spend_on_flaw(character: Character, index: int, book: EvolutionBook) -> Character:
    """1 PE tira `flaw_reduction` Níveis de um Defeito de `reducible_flaws`, no mínimo 1."""
    flaws = reducible_flaws(character)
    if not 0 <= index < len(flaws):
        raise EvolutionError("esse Defeito não existe")
    spent = _spend(character)
    flaw = flaws[index]
    lower = Trait(id=flaw.id, level=max(flaw.level - book.rules.flaw_reduction, 1))
    themes, ages = len(character.themes), len(character.age_flaws)
    if index < themes:
        return _with_theme(spent, index, flaw=lower)
    if index < themes + ages:
        age = list(spent.age_flaws)
        age[index - themes] = lower
        return spent.model_copy(update={"age_flaws": tuple(age)})
    marks = list(spent.marks)
    marks[index - themes - ages] = lower
    return spent.model_copy(update={"marks": tuple(marks)})


def _spend(character: Character) -> Character:
    if character.story_points <= 0:
        raise EvolutionError("nenhum Ponto de Estória")
    return character.model_copy(update={"story_points": character.story_points - 1})
