"""Criação de personagem (docs/06 §12): o rascunho que a tela monta e o botão Sortear.

O `Draft` guarda as escolhas como a tela as pede: ids, os pontos a mais de cada Aspecto
e os itens escolhidos, sem os que vêm do Background. Cada escolha é uma função que
devolve um rascunho novo e recusa, sem erro, o que a regra não deixa: assim a tela só
mostra o resultado. `missing` diz o que ainda falta; `build` faz a ficha (`Character`)
quando nada falta, e `finish` monta o grupo, com os Laços e as Pratas.
"""

from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field, replace

from zehenya.domain.abilities import AbilityDef, AbilityError, add_pick, options, owed
from zehenya.domain.aspects import Support
from zehenya.domain.characters import (
    AbilityPick,
    Age,
    AspectDef,
    BackgroundDef,
    BackgroundPick,
    Bond,
    Carried,
    Character,
    CharacterRules,
    FlawDef,
    Theme,
    Trait,
)
from zehenya.domain.hands import BAR_SLOTS, HANDS, HELD, Hand, Kind, Place, held, to_bar, to_hand
from zehenya.domain.items import ItemDef, Slot
from zehenya.domain.magic import FormDef, School
from zehenya.domain.rng import Rng

# O que falta: a chave de texto e os números que ela mostra.
Missing = tuple[str, Mapping[str, int]]


@dataclass(frozen=True)
class CreationBook:
    """O conteúdo que a criação lê. `story_points`: os PE com que se começa (docs/06 §5).
    `theme_names`: o nome de cada arquétipo, que o Tema ganha sozinho."""

    rules: CharacterRules
    aspects: Mapping[str, AspectDef]
    flaws: Mapping[str, FlawDef]
    backgrounds: Mapping[str, BackgroundDef]
    items: Mapping[str, ItemDef]
    forms: Mapping[str, FormDef]
    kinds: Mapping[str, Kind]
    story_points: int = 0
    abilities: Mapping[str, AbilityDef] = field(default_factory=dict)
    theme_names: Mapping[str, str] = field(default_factory=dict)

    def kits(self) -> tuple[str, ...]:
        return tuple(item.id for item in self.items.values() if item.kit)

    def choosable_flaws(self) -> tuple[str, ...]:
        """Os Defeitos que se escolhem agora: os que esperam um sistema ficam de fora."""
        return tuple(f.id for f in self.flaws.values() if f.waiting_key is None)


@dataclass(frozen=True)
class ThemeDraft:
    name: str = ""
    aspects: tuple[str, ...] = ()
    flaw: str | None = None


@dataclass(frozen=True)
class Draft:
    """Uma ficha em criação. `points`: os Níveis acima do 1 de cada Aspecto escolhido.
    `abilities`: as Habilidades dos Aspectos no Nível 3 ou acima (docs/06 §4)."""

    id: str
    portrait: str
    themes: tuple[ThemeDraft, ...]
    name: str = ""
    age: Age = "adult"
    backgrounds: tuple[BackgroundPick, ...] = ()
    points: Mapping[str, int] = field(default_factory=dict)
    age_flaws: tuple[str, ...] = ()
    voluntary: Trait | None = None
    forms: tuple[str, ...] = ()
    items: tuple[str, ...] = ()
    kit: str | None = None
    abilities: tuple[AbilityPick, ...] = ()

    def aspects(self) -> tuple[str, ...]:
        return tuple(aspect for theme in self.themes for aspect in theme.aspects)

    def level(self, aspect: str) -> int:
        return 1 + self.points.get(aspect, 0)

    def flaws(self) -> tuple[str, ...]:
        """Os Defeitos já escolhidos: dos Temas, da Idade e o voluntário."""
        themes = tuple(theme.flaw for theme in self.themes if theme.flaw is not None)
        voluntary = (self.voluntary.id,) if self.voluntary else ()
        return (*themes, *self.age_flaws, *voluntary)


def new_draft(character_id: str, portrait: str, rules: CharacterRules) -> Draft:
    return Draft(character_id, portrait, (ThemeDraft(),) * rules.themes)


# --- Cartão e Histórico ---------------------------------------------------------------


def set_age(draft: Draft, age: Age, book: CreationBook) -> Draft:
    """Troca a Idade. Os Defeitos que ela traz se ajustam; se os pontos já gastos passam
    dos da Idade nova, eles voltam todos, para o jogador distribuir de novo."""
    rules = book.rules.ages[age]
    if not rules.playable:
        return draft
    changed = replace(draft, age=age, age_flaws=draft.age_flaws[: rules.flaws])
    if points_left(changed, book) < 0:
        changed = _prune(replace(changed, points={}), book)
    return changed


def toggle_background(draft: Draft, background: str, book: CreationBook) -> Draft:
    picks = draft.backgrounds
    if any(pick.id == background for pick in picks):
        return replace(draft, backgrounds=tuple(p for p in picks if p.id != background))
    if background not in book.backgrounds or len(picks) >= book.rules.backgrounds:
        return draft
    return replace(draft, backgrounds=(*picks, BackgroundPick(id=background)))


def set_note(draft: Draft, background: str, note: str) -> Draft:
    picks = tuple(
        pick.model_copy(update={"note": note}) if pick.id == background else pick
        for pick in draft.backgrounds
    )
    return replace(draft, backgrounds=picks)


# --- Temas, Aspectos e pontos ---------------------------------------------------------


def rename_theme(draft: Draft, index: int, name: str) -> Draft:
    return _with_theme(draft, index, replace(draft.themes[index], name=name))


def toggle_aspect(draft: Draft, index: int, aspect: str, book: CreationBook) -> Draft:
    """Põe o Aspecto no Tema `index`, ou tira, se já está. Recusa o repetido e o quarto.
    O Tema sem nome do jogador fica com o nome do arquétipo (`theme_name`)."""
    theme = draft.themes[index]
    if aspect in theme.aspects:
        points = {k: v for k, v in draft.points.items() if k != aspect}
        aspects = tuple(a for a in theme.aspects if a != aspect)
        changed = _with_theme(
            replace(draft, points=points), index, _named(replace(theme, aspects=aspects), book)
        )
        return _prune(changed, book)
    full = len(theme.aspects) >= book.rules.aspects_per_theme
    if aspect not in book.aspects or aspect in draft.aspects() or full:
        return draft
    return _with_theme(draft, index, _named(replace(theme, aspects=(*theme.aspects, aspect)), book))


def theme_name(aspects: Sequence[str], book: CreationBook) -> str:
    """O nome do arquétipo com mais Aspectos no Tema; no empate, o do primeiro."""
    archetypes = [book.aspects[a].archetype for a in aspects]
    if not archetypes:
        return ""
    top = max(archetypes, key=archetypes.count)  # `max` fica com o primeiro do empate
    return book.theme_names.get(top, top)


def _named(theme: ThemeDraft, book: CreationBook) -> ThemeDraft:
    """O nome automático segue os Aspectos; o que o jogador escreveu fica."""
    automatic = {"", *book.theme_names.values(), *(a.archetype for a in book.aspects.values())}
    if theme.name not in automatic:
        return theme
    return replace(theme, name=theme_name(theme.aspects, book))


def points_left(draft: Draft, book: CreationBook) -> int:
    """Os Pontos de Aspecto da Idade, mais o Nível do Defeito voluntário, menos o gasto."""
    total = book.rules.ages[draft.age].points
    if draft.voluntary is not None:
        total += draft.voluntary.level
    return total - sum(draft.points.values())


def raise_level(draft: Draft, aspect: str, book: CreationBook) -> Draft:
    """Um ponto no Aspecto, até o Nível máximo da criação (4)."""
    top = book.rules.creation_max_level
    if aspect not in draft.aspects() or draft.level(aspect) >= top:
        return draft
    if points_left(draft, book) <= 0:
        return draft
    return replace(draft, points={**draft.points, aspect: draft.points.get(aspect, 0) + 1})


def lower_level(draft: Draft, aspect: str, book: CreationBook) -> Draft:
    spent = draft.points.get(aspect, 0)
    if spent == 0:
        return draft
    points = {k: v for k, v in draft.points.items() if k != aspect}
    if spent > 1:
        points[aspect] = spent - 1
    return _prune(replace(draft, points=points), book)


def supports_each_other(a: AspectDef, b: AspectDef) -> bool:
    """Os dois somam juntos numa mesma situação (docs/06 §12, "sugere pares"): a mesma
    rolagem, sem armas que se excluam. A Escola soma na magia da própria Escola."""
    return any(
        x.situation == y.situation
        and (not x.weapons or not y.weapons or bool(set(x.weapons) & set(y.weapons)))
        and (x.school is None or y.school is None or x.school == y.school)
        for x in _supports(a)
        for y in _supports(b)
    )


def partners(draft: Draft, aspect: str, book: CreationBook) -> tuple[str, ...]:
    """Os Aspectos já escolhidos com que este forma um par."""
    this = book.aspects[aspect]
    return tuple(
        other
        for other in draft.aspects()
        if other != aspect and supports_each_other(this, book.aspects[other])
    )


# --- Defeitos -------------------------------------------------------------------------


def set_flaw(draft: Draft, index: int, flaw: str, book: CreationBook) -> Draft:
    """O Defeito do Tema `index`; o mesmo de novo tira. Recusa o repetido e o que espera
    um sistema."""
    theme = draft.themes[index]
    if theme.flaw == flaw:
        return _with_theme(draft, index, replace(theme, flaw=None))
    if flaw not in book.choosable_flaws() or flaw in draft.flaws():
        return draft
    return _with_theme(draft, index, replace(theme, flaw=flaw))


def toggle_age_flaw(draft: Draft, flaw: str, book: CreationBook) -> Draft:
    if flaw in draft.age_flaws:
        return replace(draft, age_flaws=tuple(f for f in draft.age_flaws if f != flaw))
    room = book.rules.ages[draft.age].flaws - len(draft.age_flaws)
    if room <= 0 or flaw not in book.choosable_flaws() or flaw in draft.flaws():
        return draft
    return replace(draft, age_flaws=(*draft.age_flaws, flaw))


def set_voluntary(draft: Draft, flaw: str | None, level: int, book: CreationBook) -> Draft:
    """O Defeito voluntário, ou nenhum (`None`). Baixá-lo devolve os pontos já gastos que
    passam do novo total."""
    if flaw is None:
        changed = replace(draft, voluntary=None)
    else:
        definition = book.flaws.get(flaw)
        own = draft.voluntary is not None and draft.voluntary.id == flaw
        if (
            definition is None
            or not definition.voluntary
            or definition.waiting_key is not None
            or (flaw in draft.flaws() and not own)
            or not 1 <= level <= book.rules.voluntary_max_level
        ):
            return draft
        changed = replace(draft, voluntary=Trait(id=flaw, level=level))
    if points_left(changed, book) < 0:
        changed = _prune(replace(changed, points={}), book)
    return changed


# --- Grimório -------------------------------------------------------------------------


def school_levels(draft: Draft, book: CreationBook) -> dict[School, int]:
    """O Nível de cada Escola escolhida: o do Aspecto da Escola."""
    found: dict[School, int] = {}
    for aspect in draft.aspects():
        school = book.aspects[aspect].school
        if school is not None:
            found[school] = draft.level(aspect)
    return found


def form_options(draft: Draft, school: School, book: CreationBook) -> tuple[FormDef, ...]:
    """As Formas prontas da Escola, até o Nível dela, conhecidas ou não."""
    level = school_levels(draft, book).get(school, 0)
    found = (
        form
        for form in book.forms.values()
        if form.school == school and form.available and form.grade <= level
    )
    return tuple(sorted(found, key=lambda form: (form.grade, form.id)))


def forms_left(draft: Draft, school: School, book: CreationBook) -> int:
    """Escolhas de Forma que sobram: uma por Nível da Escola (docs/06 §14), até as que
    estão prontas."""
    level = school_levels(draft, book).get(school, 0)
    known = sum(1 for f in draft.forms if book.forms[f].school == school)
    return max(min(level, len(form_options(draft, school, book))) - known, 0)


def toggle_form(draft: Draft, form: str, book: CreationBook) -> Draft:
    if form in draft.forms:
        return replace(draft, forms=tuple(f for f in draft.forms if f != form))
    definition = book.forms.get(form)
    if definition is None or definition not in form_options(draft, definition.school, book):
        return draft
    if forms_left(draft, definition.school, book) == 0:
        return draft
    return replace(draft, forms=(*draft.forms, form))


# --- Habilidades -----------------------------------------------------------------------


def abilities_owed(draft: Draft, book: CreationBook) -> dict[str, int]:
    """As Habilidades que faltam escolher, por Aspecto: uma em cada um no Nível 3 ou 4."""
    levels = {aspect: draft.level(aspect) for aspect in draft.aspects()}
    return owed(levels, draft.abilities, book.rules.ability_levels)


def ability_options(draft: Draft, aspect: str, book: CreationBook) -> tuple[AbilityDef, ...]:
    """As Habilidades que cabem no Aspecto (`abilities.options`)."""
    return options(book.aspects[aspect], draft.abilities, book.abilities)


def toggle_ability(draft: Draft, aspect: str, ability: str, book: CreationBook) -> Draft:
    """Escolhe a Habilidade no Aspecto, ou tira, se já está. Recusa a que não cabe."""
    wanted = AbilityPick(aspect=aspect, ability=ability)
    picks = draft.abilities
    if wanted in picks:
        index = picks.index(wanted)
        return replace(draft, abilities=picks[:index] + picks[index + 1 :])
    if aspect not in draft.aspects():
        return draft
    try:
        found = add_pick(
            picks,
            book.aspects[aspect],
            draft.level(aspect),
            ability,
            book.abilities,
            book.rules.ability_levels,
        )
    except AbilityError:
        return draft
    return replace(draft, abilities=found)


# --- Mochila --------------------------------------------------------------------------


def toggle_item(draft: Draft, item: str, book: CreationBook) -> Draft:
    """Um dos itens comuns da criação, sem repetir, até `item_picks`."""
    if item in draft.items:
        return replace(draft, items=tuple(i for i in draft.items if i != item))
    if item not in book.rules.starting_items or len(draft.items) >= book.rules.item_picks:
        return draft
    return replace(draft, items=(*draft.items, item))


def set_kit(draft: Draft, kit: str, book: CreationBook) -> Draft:
    if draft.kit == kit:
        return replace(draft, kit=None)
    if kit not in book.kits():
        return draft
    return replace(draft, kit=kit)


def suggested(draft: Draft, book: CreationBook) -> frozenset[str]:
    """Itens e Kits que os Aspectos escolhidos usam: a arma deles, o escudo ou a
    armadura que pedem, o Kit que serve de ferramenta nas situações deles."""
    supports = [s for a in draft.aspects() for s in _supports(book.aspects[a])]
    found: set[str] = set()
    for item_id in (*book.rules.starting_items, *book.kits()):
        item = book.items[item_id]
        for support in supports:
            if (
                (item.weapon is not None and item.weapon in support.weapons)
                or (item.slot in ("shield", "armor") and item.slot in support.worn)
                or support.situation in item.tool_for
            ):
                found.add(item_id)
    return frozenset(found)


def backpack(draft: Draft, book: CreationBook) -> tuple[Carried, ...]:
    """A mochila inicial: os itens escolhidos, o Kit e os do Background. A primeira arma
    vai para a mão direita e o escudo para a esquerda; a primeira armadura e o primeiro
    amuleto, para o corpo; o resto que se usa na luta, para a barra rápida (docs/06 §7)."""
    kit = (draft.kit,) if draft.kit else ()
    extra = tuple(i for pick in draft.backgrounds for i in book.backgrounds[pick.id].items)
    worn: set[Slot] = set()
    carried: list[Carried] = []
    places: list[Place] = []
    kinds: list[Kind] = []
    for item_id in (*draft.items, *kit, *extra):
        item, kind = book.items[item_id], book.kinds[item_id]
        index = len(carried)
        carried.append(Carried(item=item_id, uses=item.uses))
        places.append(Place())
        kinds.append(kind)
        if kind in HELD:
            hand: Hand = "left" if kind == "shield" else "right"
            wanted = HANDS if kind == "two" else (hand,)
            if all(held(places, kinds, h) is None for h in wanted):
                places = list(to_hand(places, kinds, index, hand))
                continue
        if kind != "none":
            taken = {p.bar for p in places}
            free = next((s for s in range(BAR_SLOTS) if s not in taken), None)
            if free is not None:
                places = list(to_bar(places, kinds, index, free))
            continue
        if item.slot is not None and item.slot not in worn:
            worn.add(item.slot)
            carried[index] = carried[index].model_copy(update={"equipped": True})
    return tuple(
        c.model_copy(update={"hand": p.hand, "bar": p.bar})
        for c, p in zip(carried, places, strict=True)
    )


# --- Fim ------------------------------------------------------------------------------


def missing(draft: Draft, book: CreationBook) -> list[Missing]:
    """O que ainda falta, na ordem dos passos. Vazia: a ficha está pronta."""
    rules = book.rules
    found: list[Missing] = []
    if not draft.name.strip():
        found.append(("creation.missing.name", {}))
    picks = len(draft.backgrounds)
    if picks < rules.backgrounds:
        found.append(("creation.missing.backgrounds", {"left": rules.backgrounds - picks}))
    for number, theme in enumerate(draft.themes, start=1):
        if not theme.name.strip():
            found.append(("creation.missing.theme_name", {"theme": number}))
        left = rules.aspects_per_theme - len(theme.aspects)
        if left:
            found.append(("creation.missing.aspects", {"theme": number, "left": left}))
        if theme.flaw is None:
            found.append(("creation.missing.flaw", {"theme": number}))
    left = points_left(draft, book)
    if left > 0:
        found.append(("creation.missing.points", {"left": left}))
    elif left < 0:
        found.append(("creation.missing.overspent", {"over": -left}))
    left = rules.ages[draft.age].flaws - len(draft.age_flaws)
    if left:
        found.append(("creation.missing.age_flaws", {"left": left}))
    left = sum(forms_left(draft, school, book) for school in school_levels(draft, book))
    if left:
        found.append(("creation.missing.forms", {"left": left}))
    left = sum(abilities_owed(draft, book).values())
    if left:
        found.append(("creation.missing.abilities", {"left": left}))
    left = rules.item_picks - len(draft.items)
    if left:
        found.append(("creation.missing.items", {"left": left}))
    if rules.kit_picks and draft.kit is None:
        found.append(("creation.missing.kit", {}))
    return found


def build(draft: Draft, book: CreationBook) -> Character:
    """A ficha do rascunho completo (confira com `missing` antes)."""
    rules = book.rules
    themes = tuple(
        Theme(
            name=theme.name.strip(),
            aspects=tuple(Trait(id=a, level=draft.level(a)) for a in theme.aspects),
            flaw=Trait(id=theme.flaw or "", level=rules.theme_flaw_level),
        )
        for theme in draft.themes
    )
    return Character(
        id=draft.id,
        name=draft.name.strip(),
        portrait=draft.portrait,
        age=draft.age,
        backgrounds=draft.backgrounds,
        themes=themes,
        age_flaws=tuple(Trait(id=f, level=rules.age_flaw_level) for f in draft.age_flaws),
        voluntary=draft.voluntary,
        limits=dict(rules.limits),
        items=backpack(draft, book),
        forms=draft.forms,
        story_points=book.story_points,
        abilities=draft.abilities,
    )


def roll_silver(rng: Rng, draft: Draft, book: CreationBook) -> int:
    """3d6, o segundo menor vezes `silver_per_die`, mais as Pratas dos Backgrounds."""
    middle = sorted(rng.roll(3, 6))[1]
    extra = sum(book.backgrounds[pick.id].silver for pick in draft.backgrounds)
    return middle * book.rules.silver_per_die + extra


def finish(
    drafts: Sequence[Draft], rng: Rng, book: CreationBook
) -> tuple[tuple[Character, ...], int]:
    """O grupo do novo jogo e as Pratas dele. Cada um rola as suas, que vão para o grupo;
    os criados juntos começam com Laço `bond_level` entre si (docs/06 §12)."""
    level = book.rules.bond_level
    party = tuple(
        build(draft, book).model_copy(
            update={"bonds": tuple(Bond(id=o.id, level=level) for o in drafts if o.id != draft.id)}
        )
        for draft in drafts
    )
    return party, sum(roll_silver(rng, draft, book) for draft in drafts)


def random_draft(
    rng: Rng,
    book: CreationBook,
    character_id: str,
    names: Sequence[str],
) -> Draft:
    """O botão Sortear: uma ficha completa e válida, Adulta. Cada Tema sai de um arquétipo
    só e ganha o nome dele."""
    rules = book.rules
    draft = new_draft(character_id, _choice(rng, rules.portraits), rules)
    draft = replace(draft, name=_choice(rng, names))
    for background in _sample(rng, sorted(book.backgrounds), rules.backgrounds):
        draft = toggle_background(draft, background, book)
    for index in range(rules.themes):
        draft = _random_theme(rng, draft, index, book)
    for _ in range(points_left(draft, book)):
        room = [a for a in draft.aspects() if draft.level(a) < rules.creation_max_level]
        draft = raise_level(draft, _choice(rng, room), book)
    for index, flaw in enumerate(_sample(rng, book.choosable_flaws(), rules.themes)):
        draft = set_flaw(draft, index, flaw, book)
    for school in school_levels(draft, book):
        while forms_left(draft, school, book):
            unknown = [f.id for f in form_options(draft, school, book) if f.id not in draft.forms]
            draft = toggle_form(draft, _choice(rng, unknown), book)
    for aspect, left in abilities_owed(draft, book).items():
        for _ in range(left):
            offered = ability_options(draft, aspect, book)
            draft = toggle_ability(draft, aspect, _choice(rng, offered).id, book)
    liked = suggested(draft, book)
    items = sorted(rules.starting_items)
    ordered = _shuffled(rng, [i for i in items if i in liked])
    ordered += _shuffled(rng, [i for i in items if i not in liked])
    for item in ordered[: rules.item_picks]:
        draft = toggle_item(draft, item, book)
    if rules.kit_picks:
        kits = sorted(book.kits())
        draft = set_kit(draft, _choice(rng, [k for k in kits if k in liked] or kits), book)
    return draft


def _random_theme(rng: Rng, draft: Draft, index: int, book: CreationBook) -> Draft:
    count = book.rules.aspects_per_theme
    free: dict[str, list[str]] = {}
    for aspect in sorted(book.aspects):
        if aspect not in draft.aspects():
            free.setdefault(book.aspects[aspect].archetype, []).append(aspect)
    archetype = _choice(rng, sorted(a for a, ids in free.items() if len(ids) >= count))
    for aspect in _sample(rng, free[archetype], count):
        draft = toggle_aspect(draft, index, aspect, book)
    return draft


def _supports(aspect: AspectDef) -> tuple[Support, ...]:
    if aspect.school is not None:
        return (*aspect.supports, Support(situation="magic", school=aspect.school))
    return aspect.supports


def _with_theme(draft: Draft, index: int, theme: ThemeDraft) -> Draft:
    themes = (*draft.themes[:index], theme, *draft.themes[index + 1 :])
    return replace(draft, themes=themes)


def _prune(draft: Draft, book: CreationBook) -> Draft:
    """Tira as Formas que a Escola, mais baixa ou fora da ficha, já não sustenta, e as
    Habilidades de Aspecto que saiu ou baixou do Nível que as dá."""
    levels = school_levels(draft, book)
    kept: list[str] = []
    for form_id in draft.forms:
        form = book.forms[form_id]
        level = levels.get(form.school, 0)
        same = sum(1 for k in kept if book.forms[k].school == form.school)
        if form.grade <= level and same < level:
            kept.append(form_id)
    picks: tuple[AbilityPick, ...] = ()
    for chosen in draft.abilities:
        if chosen.aspect in draft.aspects():
            try:
                picks = add_pick(
                    picks,
                    book.aspects[chosen.aspect],
                    draft.level(chosen.aspect),
                    chosen.ability,
                    book.abilities,
                    book.rules.ability_levels,
                )
            except AbilityError:
                continue
    return replace(draft, forms=tuple(kept), abilities=picks)


def _choice[T](rng: Rng, options: Sequence[T]) -> T:
    return options[rng.roll(1, len(options))[0] - 1]


def _sample[T](rng: Rng, options: Sequence[T], count: int) -> list[T]:
    return _shuffled(rng, list(options))[:count]


def _shuffled[T](rng: Rng, options: list[T]) -> list[T]:
    """Fisher-Yates com os dados do `Rng`."""
    result = list(options)
    for i in range(len(result) - 1, 0, -1):
        j = rng.roll(1, i + 1)[0] - 1
        result[i], result[j] = result[j], result[i]
    return result
