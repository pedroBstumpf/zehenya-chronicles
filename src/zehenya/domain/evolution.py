"""Evolução (docs/06 §5): Treino, Forma por Treino, XP, Nível e Pontos de Estória.

**Treino**: cada rolagem com risco dá Sucessos aos Aspectos que entraram nela (`Practice`),
pela tabela de `rules/evolution.json`, até `scene_cap` por Aspecto em cada Cena. Os
Sucessos vão para os espaços de Treino da ficha (`Training`), dois por Tema. Ao juntar
os necessários, o Aspecto sobe 1 Nível, ou entra no Tema no Nível 1, se é novo; com a
Escola no Nível máximo, um espaço pode treinar uma Forma da Escola.

**XP**: completar um Treino dá o Nível alcançado. Cada Nível de personagem pede `Nível *
xp_per_level`, dá 1 PE e pontos de barra; o que sobra do XP passa adiante.

**Objetivo**: um por Tema, de um modelo de `data/goals/` (`goals.py`). O Treino conta ao
Objetivo os Níveis ganhos e o Treino abandonado; o PE marca 1 Avanço, nunca o último. Num
extremo da trilha vem a **Realização**: mudar o Tema (`alter_theme`) ou criar outro
(`create_theme`), com 1 PE e, por Avanço, XP.

Tudo aqui é imutável: cada função recebe a ficha e devolve outra, com o que cresceu
(`Growth`) para a tela contar ao jogador.
"""

from collections import Counter
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass
from typing import Annotated, Literal, Self

from pydantic import Field, model_validator

from zehenya.domain import abilities, goals
from zehenya.domain.abilities import AbilityDef, AbilityError, owed_by, slots
from zehenya.domain.characters import (
    AspectDef,
    Character,
    CharacterRules,
    FlawDef,
    Goal,
    Theme,
    Training,
    Trait,
)
from zehenya.domain.goals import GoalBook, GoalDef, Side, completed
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

    Do Objetivo: `goal_marks`, os marcos de cada lado da trilha; da Realização,
    `realization_story_points` e, por Avanço, `realization_xp`; o Nível do Aspecto novo
    (`realization_aspect_level`) e o máximo de Temas (`max_themes`).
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
    goal_marks: Annotated[int, Field(ge=2)]
    realization_story_points: Count
    realization_xp: Count
    realization_aspect_level: Annotated[int, Field(ge=1, le=12)]
    max_themes: Annotated[int, Field(ge=1)]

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
    flaws: Mapping[str, FlawDef]
    goals: Mapping[str, GoalDef]
    characters: CharacterRules

    @property
    def goal_book(self) -> GoalBook:
        return GoalBook(self.goals, self.rules.goal_marks)


class EvolutionError(ValueError):
    """A escolha não vale: espaço ocupado, sem PE, Aspecto no máximo."""


@dataclass(frozen=True)
class Practice:
    """Uma rolagem com risco: quem rolou, os ids dos Aspectos que entraram (ou que apoiariam,
    nos que se quer aprender) e o grau."""

    fighter: str
    aspects: frozenset[str]
    outcome: Outcome


GrowthKind = Literal[
    "progress",
    "aspect",
    "learned",
    "form",
    "level",
    "lost_point",
    "ability",
    "goal",
    "goal_done",
    "theme",
]


@dataclass(frozen=True)
class Growth:
    """O que cresceu, para o resumo. `progress`: Sucessos do espaço (`value` de `needed`);
    `aspect`: subiu ao Nível `value`; `learned`: Aspecto novo; `form`: Forma aprendida, do
    Grau `value`; `level`: o personagem chegou ao Nível `value`; `lost_point`: o PE se
    perdeu, porque já havia o máximo; `ability`: o Aspecto chegou a um Nível que dá uma
    Habilidade, a escolher na aba Evolução. `goal`: o Objetivo `id` (o nome) andou na trilha,
    que está em `value` de `needed`; `goal_done`: chegou ao extremo e espera a Realização;
    `theme`: a Realização criou o Tema `id`."""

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
    """Os Sucessos de uma Cena nos espaços de Treino. Uma Forma junta os da Escola dela.
    Cada Nível ganho marca os Objetivos que esperam por ele."""
    before = character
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
    character = _levels_to_goals(character, growth, book)
    return character, (*growth, *goal_growth(before, character, book))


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
    quem pode ensinar um Aspecto que pede professor. Deixar de treinar um Aspecto marca
    Abandono nos Objetivos que o têm de alvo (`goal_growth` conta o que mudou)."""
    if not 0 <= slot < book.rules.slots_per_theme:
        raise EvolutionError(f"o Tema tem {book.rules.slots_per_theme} espaços de Treino")
    wanted = f"{FORM}{form}" if form is not None else aspect
    if wanted is not None and wanted not in trainable(character, theme, book, party, slot):
        raise EvolutionError(f"'{wanted}' não se treina neste espaço")
    current = list(character.themes[theme].training)
    current += [Training()] * (slot + 1 - len(current))
    dropped = current[slot].aspect
    current[slot] = Training(aspect=aspect, form=form)
    while current and current[-1].empty:
        current.pop()
    changed = _with_theme(character, theme, training=tuple(current))
    still = {s.aspect for t in changed.themes for s in t.training}
    if dropped is not None and dropped not in still:
        changed = goals.mark(changed, "training_dropped", dropped, book.goal_book)
    return changed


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


# --- Objetivos e Realização --------------------------------------------------------------


def goal_targets(character: Character, model: str, book: EvolutionBook) -> list[str]:
    """Os alvos que o modelo aceita. Vazia: o modelo espera um sistema e fica apagado.
    Em Dominar Aspecto, qualquer Aspecto abaixo do máximo, tenha-o ou não."""
    definition = book.goals[model]
    if definition.waits_key is not None:
        return []
    match definition.target:
        case "aspect":
            levels = {a.id: a.level for a in character.aspects()}
            return [a for a in book.aspects if levels.get(a, 0) < book.rules.max_level]
        case _:
            return []


def choose_goal(
    character: Character, theme: int, model: str, target: str, name: str, book: EvolutionBook
) -> Character:
    """Dá ao Tema sem Objetivo um Objetivo do modelo, com o alvo e o nome do jogador."""
    if character.themes[theme].goal is not None:
        raise EvolutionError("o Tema já tem Objetivo")
    if model not in book.goals or target not in goal_targets(character, model, book):
        raise EvolutionError(f"'{target}' não é alvo de '{model}'")
    if not name.strip():
        raise EvolutionError("o Objetivo precisa de nome")
    goal = Goal(model=model, target=target, name=name.strip())
    return _with_theme(character, theme, goal=goal)


def goal_growth(before: Character, after: Character, book: EvolutionBook) -> tuple[Growth, ...]:
    """Os Objetivos que andaram de uma ficha para a outra, para o aviso na tela."""
    marks = book.rules.goal_marks
    found = []
    for old, new in zip(before.themes, after.themes, strict=False):
        if old.goal is None or new.goal is None or old.goal.track == new.goal.track:
            continue
        kind: GrowthKind = "goal_done" if completed(new.goal, marks) else "goal"
        found.append(Growth(kind, new.goal.name, new.goal.track, marks))
    return tuple(found)


def _levels_to_goals(
    character: Character, growth: Iterable[Growth], book: EvolutionBook
) -> Character:
    """Cada Aspecto que subiu, ou foi aprendido, marca `aspect_level`."""
    for item in growth:
        if item.kind in ("aspect", "learned"):
            character = goals.mark(character, "aspect_level", item.id, book.goal_book)
    return character


def realizations(character: Character, book: EvolutionBook) -> dict[int, Side]:
    """Os Temas cujo Objetivo se completou e esperam a Realização, com o lado."""
    found = {}
    for index, theme in enumerate(character.themes):
        side = completed(theme.goal, book.rules.goal_marks)
        if side is not None:
            found[index] = side
    return found


def alter_theme(
    character: Character,
    theme: int,
    book: EvolutionBook,
    *,
    new_aspect: str | None = None,
    raise_aspect: str | None = None,
    new_flaw: str | None = None,
    remove_flaw: bool = False,
) -> tuple[Character, tuple[Growth, ...]]:
    """Realização que muda o Tema: um Aspecto novo, no Nível `realization_aspect_level`, ou
    +1 Nível num Aspecto dele. O Defeito pode ficar, ser trocado ou sair. O Objetivo se vai:
    o Tema espera outro."""
    side = _realizing(character, theme, book)
    if (new_aspect is None) == (raise_aspect is None):
        raise EvolutionError("um Aspecto novo ou 1 Nível, um dos dois")
    if new_flaw is not None and remove_flaw:
        raise EvolutionError("trocar ou tirar o Defeito, não os dois")
    mine = character.themes[theme]
    known = {a.id: a.level for a in character.aspects()}
    if new_aspect is not None:
        if new_aspect not in book.aspects or new_aspect in known:
            raise EvolutionError(f"'{new_aspect}' não é um Aspecto novo")
        level = book.rules.realization_aspect_level
        aspects = (*mine.aspects, Trait(id=new_aspect, level=level))
        grown = Growth("learned", new_aspect, level)
    else:
        found = next((a for a in mine.aspects if a.id == raise_aspect), None)
        if found is None or found.level >= book.rules.max_level:
            raise EvolutionError(f"'{raise_aspect}' não sobe neste Tema")
        level = found.level + 1
        aspects = tuple(
            Trait(id=a.id, level=level) if a.id == found.id else a for a in mine.aspects
        )
        grown = Growth("aspect", found.id, level)
    flaw = mine.flaw
    if remove_flaw:
        flaw = None
    elif new_flaw is not None:
        flaw = Trait(id=_free_flaw(character, new_flaw, book), level=_flaw_level(book))
    changed = _with_theme(character, theme, aspects=aspects, flaw=flaw, goal=None)
    growth = [grown]
    if slots(level, book.ability_levels) > slots(known.get(grown.id, 0), book.ability_levels):
        growth.append(Growth("ability", grown.id, level))
    return _realized(character, changed, side, growth, book)


def create_theme(
    character: Character,
    theme: int,
    book: EvolutionBook,
    *,
    name: str,
    aspects: Sequence[Trait],
    flaw: str,
) -> tuple[Character, tuple[Growth, ...]]:
    """Realização que cria um Tema, até `max_themes`: Aspectos novos que somam, acima do
    Nível 1, os `points` do modelo do Objetivo, e um Defeito no Nível dos Temas. O Tema do
    Objetivo completo espera outro Objetivo; o novo, o primeiro."""
    side = _realizing(character, theme, book)
    rules = book.characters
    if len(character.themes) >= book.rules.max_themes:
        raise EvolutionError(f"no máximo {book.rules.max_themes} Temas")
    if not name.strip():
        raise EvolutionError("o Tema precisa de nome")
    ids = [a.id for a in aspects]
    known = {a.id for a in character.aspects()}
    if (
        len(ids) != rules.aspects_per_theme
        or len(set(ids)) != len(ids)
        or any(i not in book.aspects or i in known for i in ids)
    ):
        raise EvolutionError(f"o Tema novo pede {rules.aspects_per_theme} Aspectos novos")
    if any(a.level > rules.creation_max_level for a in aspects):
        raise EvolutionError(f"um Aspecto do Tema novo vai até o Nível {rules.creation_max_level}")
    points = new_theme_points(character, theme, book)
    if sum(a.level - 1 for a in aspects) != points:
        raise EvolutionError(f"o Tema novo tem {points} pontos")
    new = Theme(
        name=name.strip(),
        aspects=tuple(aspects),
        flaw=Trait(id=_free_flaw(character, flaw, book), level=_flaw_level(book)),
    )
    changed = _with_theme(character, theme, goal=None)
    changed = changed.model_copy(update={"themes": (*changed.themes, new)})
    growth = [Growth("theme", new.name)]
    for aspect in aspects:
        growth.append(Growth("learned", aspect.id, aspect.level))
        if slots(aspect.level, book.ability_levels):
            growth.append(Growth("ability", aspect.id, aspect.level))
    return _realized(character, changed, side, growth, book)


def new_theme_points(character: Character, theme: int, book: EvolutionBook) -> int:
    """Os pontos do Tema que a Realização do Objetivo deste Tema cria."""
    goal = character.themes[theme].goal
    return book.goals[goal.model].points if goal is not None else 0


def _realizing(character: Character, theme: int, book: EvolutionBook) -> Side:
    side = completed(character.themes[theme].goal, book.rules.goal_marks)
    if side is None:
        raise EvolutionError("o Objetivo do Tema não se completou")
    return side


def _realized(
    before: Character, after: Character, side: Side, growth: list[Growth], book: EvolutionBook
) -> tuple[Character, tuple[Growth, ...]]:
    """O que toda Realização dá: PE e, por Avanço, XP; e os Níveis ganhos marcam os outros
    Objetivos."""
    rules = book.rules
    points = after.story_points + rules.realization_story_points
    if points > rules.max_story_points:
        growth.append(Growth("lost_point"))
    after = after.model_copy(update={"story_points": min(points, rules.max_story_points)})
    if side == "advance":
        after, grown = gain_xp(after, rules.realization_xp, rules)
        growth += grown
    after = _levels_to_goals(after, growth, book)
    return after, (*growth, *goal_growth(before, after, book))


def _free_flaw(character: Character, flaw: str, book: EvolutionBook) -> str:
    """O Defeito existe e o personagem ainda não o tem."""
    if flaw not in book.flaws or any(f.id == flaw for f in character.flaws()):
        raise EvolutionError(f"'{flaw}' não serve de Defeito novo")
    return flaw


def _flaw_level(book: EvolutionBook) -> int:
    return book.characters.theme_flaw_level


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
    settled = _levels_to_goals(settled, growth, book)
    return settled, (*growth, *goal_growth(character, settled, book))


def spend_on_goal(character: Character, theme: int, book: EvolutionBook) -> Character:
    """1 PE marca 1 Avanço no Objetivo do Tema; o último marco só vem com o fato."""
    goal = character.themes[theme].goal
    if goal is None or completed(goal, book.rules.goal_marks):
        raise EvolutionError("o Tema não tem Objetivo em andamento")
    if goal.track + 1 >= book.rules.goal_marks:
        raise EvolutionError("o último marco só vem com o fato, nunca com PE")
    spent = _spend(character)
    return _with_theme(spent, theme, goal=goal.model_copy(update={"track": goal.track + 1}))


FlawPlace = tuple[Literal["theme", "age", "mark"], int]


def _flaw_places(character: Character) -> list[FlawPlace]:
    """Onde está cada Defeito que o PE baixa, na ordem de `reducible_flaws`."""
    places: list[FlawPlace] = [
        ("theme", i) for i, theme in enumerate(character.themes) if theme.flaw is not None
    ]
    places += [("age", i) for i in range(len(character.age_flaws))]
    places += [("mark", i) for i in range(len(character.marks))]
    return places


def reducible_flaws(character: Character) -> tuple[Trait, ...]:
    """Os Defeitos que o PE baixa: os dos Temas, os da Idade e as marcas (Cicatrizes e
    Herança), não o voluntário."""
    return (
        *(theme.flaw for theme in character.themes if theme.flaw is not None),
        *character.age_flaws,
        *character.marks,
    )


def spend_on_flaw(character: Character, index: int, book: EvolutionBook) -> Character:
    """1 PE tira `flaw_reduction` Níveis de um Defeito de `reducible_flaws`, no mínimo 1."""
    flaws, places = reducible_flaws(character), _flaw_places(character)
    if not 0 <= index < len(flaws):
        raise EvolutionError("esse Defeito não existe")
    spent = _spend(character)
    flaw = flaws[index]
    lower = Trait(id=flaw.id, level=max(flaw.level - book.rules.flaw_reduction, 1))
    where, at = places[index]
    if where == "theme":
        return _with_theme(spent, at, flaw=lower)
    field = "age_flaws" if where == "age" else "marks"
    found = list(getattr(spent, field))
    found[at] = lower
    return spent.model_copy(update={field: tuple(found)})


def _spend(character: Character) -> Character:
    if character.story_points <= 0:
        raise EvolutionError("nenhum Ponto de Estória")
    return character.model_copy(update={"story_points": character.story_points - 1})
