"""Os passos da criação (docs/06 §12), um por aba: Cartão, Histórico, Temas, Defeitos,
Habilidades, Magia e Mochila. O Resumo fica na cena.

Cada passo lê o rascunho da cena (`Shell.draft`), monta o que mostra com `refresh` e
devolve as escolhas à cena por `Shell.change`, que chama as regras de `domain/creation`.
Um passo com duas partes (lista e espaços) troca o foco entre elas com Tab.
"""

from collections.abc import Callable, Sequence
from dataclasses import replace
from typing import Protocol

from zehenya.domain.abilities import waiting
from zehenya.domain.characters import AbilityPick, Age, AspectDef
from zehenya.domain.creation import (
    CreationBook,
    Draft,
    abilities_owed,
    ability_options,
    form_options,
    forms_left,
    lower_level,
    partners,
    points_left,
    raise_level,
    rename_theme,
    school_levels,
    set_age,
    set_flaw,
    set_kit,
    set_note,
    set_voluntary,
    suggested,
    toggle_ability,
    toggle_age_flaw,
    toggle_aspect,
    toggle_background,
    toggle_form,
    toggle_item,
)
from zehenya.engine.canvas import Image
from zehenya.engine.input import POINT, Action
from zehenya.presentation.context import GameContext
from zehenya.presentation.item_view import item_card
from zehenya.ui.aspect_list import ArchetypeView, AspectList, AspectRow
from zehenya.ui.grid_picker import Cell, GridPicker
from zehenya.ui.item_card import ItemCard
from zehenya.ui.label import Label
from zehenya.ui.level_diamond import LevelDiamond
from zehenya.ui.menu_list import MenuItem, MenuList
from zehenya.ui.panel import Panel
from zehenya.ui.text_field import TextField
from zehenya.ui.theme_card import NAME, ThemeCard, ThemeView, TraitView

# A área dos passos, entre as abas e a barra de baixo.
LEFT, TOP, RIGHT, BOTTOM = 80, 210, 1840, 940
GAP = 24
AGES: tuple[Age, ...] = ("young", "adult", "old", "venerable")


class Shell(Protocol):
    """O que a cena dá aos passos."""

    context: GameContext
    book: CreationBook
    panel: Panel
    diamond: LevelDiamond
    line: float

    @property
    def draft(self) -> Draft: ...

    def change(self, draft: Draft) -> None: ...

    def text(self, key: str, **values: object) -> str: ...

    def edit(self, field: TextField, done: Callable[[str], None]) -> None: ...


class Step(Protocol):
    def refresh(self) -> None: ...

    def handle(self, action: Action) -> None: ...

    def draw(self) -> None: ...


class CardStep:
    """Nome, retrato e Idade. Espécie e Tamanho são fixos na v1.0.0."""

    ROWS = ("name", "portrait", "age")

    def __init__(self, shell: Shell) -> None:
        self._shell = shell
        theme = shell.context.theme
        self._labels = [Label(theme, shell.text(f"creation.{row}")) for row in self.ROWS]
        self._value = [Label(theme, "", role="ui") for _ in self.ROWS]
        self._field = TextField(
            theme, (420, TOP + 40, 640, 64), hint=shell.text("creation.name_hint")
        )
        self._about = Label(theme, "", role="reading", color="parchment_200")
        self._help = Label(
            theme,
            shell.text("creation.card_help"),
            role="reading",
            color="parchment_400",
            wrap_width=960,
        )
        self.focus = 0

    def refresh(self) -> None:
        draft = self._shell.draft
        self._field.value = draft.name
        rules = self._shell.book.rules
        number = rules.portraits.index(draft.portrait) + 1
        self._value[1].set(f"‹ {number}/{len(rules.portraits)} ›")  # noqa: RUF001
        self._value[2].set(f"‹ {self._shell.text(f'age.{draft.age}')} ›")  # noqa: RUF001
        self._about.set(
            self._shell.text(
                "creation.about",
                species=self._shell.text("species.human"),
                size=self._shell.text("size.3"),
            )
        )

    def handle(self, action: Action) -> None:
        if action.pos is not None and action.name in (POINT, "confirm"):
            row = self._row_at(action.pos)
            if row is None:
                return
            self.focus = row
            if action.name == POINT:
                return
            if row > 0:
                middle = 420 + 320
                self._turn(-1 if action.pos[0] < middle else 1)
                return
        match action.name:
            case "move_up":
                self.focus = (self.focus - 1) % len(self.ROWS)
            case "move_down":
                self.focus = (self.focus + 1) % len(self.ROWS)
            case "move_left" | "move_right" if self.focus > 0:
                self._turn(-1 if action.name == "move_left" else 1)
            case "confirm" if self.focus == 0:
                shell = self._shell
                self._shell.edit(self._field, lambda v: shell.change(replace(shell.draft, name=v)))
            case "confirm":
                self._turn(1)

    def draw(self) -> None:
        theme = self._shell.context.theme
        for index, (label, value) in enumerate(zip(self._labels, self._value, strict=True)):
            y = TOP + 40 + index * 110
            color = "gold_300" if index == self.focus else "text"
            label.set(label.text, color)
            label.draw(LEFT + 40, y + 12)
            if index == 0:
                self._field.draw(focused=self.focus == 0)
            else:
                value.set(value.text, color)
                value.draw(420, y + 12)
        portrait = theme.assets.image(self._shell.draft.portrait)
        theme.canvas.draw(portrait, (1240, TOP + 20, 420, 420))
        self._about.draw(1240, TOP + 470)
        self._help.draw(LEFT + 40, TOP + 400)

    def _turn(self, step: int) -> None:
        shell = self._shell
        draft = shell.draft
        if self.focus == 1:
            portraits = shell.book.rules.portraits
            index = (portraits.index(draft.portrait) + step) % len(portraits)
            shell.change(replace(draft, portrait=portraits[index]))
        elif self.focus == 2:
            index = (AGES.index(draft.age) + step) % len(AGES)
            shell.change(set_age(draft, AGES[index], shell.book))

    def _row_at(self, pos: tuple[int, int]) -> int | None:
        for index in range(len(self.ROWS)):
            y = TOP + 40 + index * 110
            if LEFT <= pos[0] < 1100 and y <= pos[1] < y + 80:
                return index
        return None


class HistoryStep:
    """Os 3 Backgrounds, com a frase livre de cada um."""

    def __init__(self, shell: Shell) -> None:
        self._shell = shell
        theme = shell.context.theme
        self._list = MenuList(
            theme, [], x=LEFT, y=TOP, width=760, line_height=36, role="reading", reason=False
        )
        self._title = Label(theme, "", role="heading", color="gold_300", wrap_width=860)
        self._text = Label(theme, "", role="reading", color="parchment_200", wrap_width=860)
        self._chosen = Label(theme, shell.text("creation.chosen"), role="heading", color="gold_300")
        self._names = [
            Label(theme, "", role="reading") for _ in range(shell.book.rules.backgrounds)
        ]
        hint = shell.text("creation.note_hint")
        self._notes = [
            TextField(theme, (980, 600 + i * 110 + 40, 860, 56), hint=hint, limit=60)
            for i in range(shell.book.rules.backgrounds)
        ]
        self._help = Label(
            theme,
            shell.text("creation.history_help"),
            role="reading",
            color="parchment_400",
            wrap_width=860,
        )
        self.in_notes: int | None = None

    def refresh(self) -> None:
        draft, book, text = self._shell.draft, self._shell.book, self._shell.text
        picked = {pick.id for pick in draft.backgrounds}
        self._list.set_items(
            [
                MenuItem(b.id, text(b.name_key), chosen=b.id in picked)
                for b in sorted(book.backgrounds.values(), key=lambda b: text(b.name_key))
            ]
        )
        for index, field in enumerate(self._notes):
            pick = draft.backgrounds[index] if index < len(draft.backgrounds) else None
            field.value = pick.note if pick else ""
            self._names[index].set(text(book.backgrounds[pick.id].name_key) if pick else "")

    def handle(self, action: Action) -> None:
        shell = self._shell
        picks = shell.draft.backgrounds
        if action.name == "inspect":
            self.in_notes = None if self.in_notes is not None or not picks else 0
        elif action.pos is not None and action.name == "confirm":
            for index, field in enumerate(self._notes[: len(picks)]):
                if field.hit(action.pos):
                    self.in_notes = index
                    self._edit(index)
                    return
            self.in_notes = None
        if self.in_notes is not None:
            match action.name:
                case "move_up":
                    self.in_notes = max(self.in_notes - 1, 0)
                case "move_down":
                    self.in_notes = min(self.in_notes + 1, len(picks) - 1)
                case "confirm" if action.pos is None:
                    self._edit(self.in_notes)
            return
        chosen = self._list.handle(action)
        if chosen is not None:
            shell.change(toggle_background(shell.draft, chosen, shell.book))

    def draw(self) -> None:
        self._list.active = self.in_notes is None
        self._list.draw()
        book, text = self._shell.book, self._shell.text
        if self._list.items:
            focused = book.backgrounds[self._list.focused.key]
            self._title.set(text(focused.name_key))
            self._text.set(text(focused.text_key))
        self._title.draw(980, TOP)
        self._text.draw(980, TOP + self._title.size[1] + 12)
        self._help.draw(980, TOP + 240)
        self._chosen.draw(980, 520)
        for index, (name, field) in enumerate(zip(self._names, self._notes, strict=True)):
            if index >= len(self._shell.draft.backgrounds):
                break
            name.draw(980, field.area[1] - 40)
            field.draw(focused=self.in_notes == index)

    def _edit(self, index: int) -> None:
        shell = self._shell
        background = shell.draft.backgrounds[index].id
        shell.edit(self._notes[index], lambda v: shell.change(set_note(shell.draft, background, v)))


class ThemesStep:
    """Os 3 Temas: nome, Aspectos escolhidos na lista e os Pontos de Aspecto."""

    def __init__(self, shell: Shell) -> None:
        self._shell = shell
        theme, line = shell.context.theme, shell.line
        self._list = AspectList(theme, shell.diamond, (LEFT, TOP, 820, 620), line + 6)
        self._cards = [
            ThemeCard(theme, shell.panel, shell.diamond, 860, line) for _ in shell.draft.themes
        ]
        self._fields = [
            TextField(
                theme, (0, 0, 0, 0), hint=shell.text("creation.theme_hint"), limit=28, role="ui"
            )
            for _ in shell.draft.themes
        ]
        self._about = Label(theme, "", role="reading", color="parchment_200", wrap_width=820)
        self._help = Label(
            theme,
            shell.text("creation.themes_help"),
            role="reading",
            color="parchment_400",
            wrap_width=820,
        )
        self._types = Label(
            theme,
            shell.text("creation.theme_types"),
            role="reading",
            color="parchment_400",
            wrap_width=820,
        )
        self.active = 0
        self.in_cards: tuple[int, int] | None = None  # (Tema, linha): -1 é o nome

    def refresh(self) -> None:
        shell = self._shell
        draft, book, text = shell.draft, shell.book, shell.text
        mine = draft.themes[self.active].aspects
        full = len(mine) >= book.rules.aspects_per_theme
        archetypes: dict[str, list[AspectDef]] = {}
        for aspect in book.aspects.values():
            archetypes.setdefault(aspect.archetype, []).append(aspect)
        views = []
        for archetype, aspects in archetypes.items():
            rows = []
            for aspect in sorted(aspects, key=lambda a: text(a.name_key)):
                taken = aspect.id in draft.aspects()
                reason = None
                if taken and aspect.id not in mine:
                    reason = text("creation.in_other_theme")
                elif not taken and full:
                    reason = text("creation.theme_full")
                pair = not taken and bool(partners(draft, aspect.id, book))
                rows.append(
                    AspectRow(
                        aspect.id,
                        text(aspect.name_key),
                        draft.level(aspect.id) if taken else None,
                        chosen=taken,
                        note=text("creation.pair") if pair else "",
                        unavailable=reason,
                    )
                )
            views.append(ArchetypeView(text(f"archetype.{archetype}.name"), rows))
        self._list.set(views)
        for field, theme in zip(self._fields, draft.themes, strict=True):
            if not field.editing:
                field.value = theme.name

    def handle(self, action: Action) -> None:
        shell = self._shell
        if action.name.startswith("choose_"):
            self.active = int(action.name.removeprefix("choose_")) - 1
            self.refresh()
            return
        if action.name == "inspect":
            self.in_cards = None if self.in_cards is not None else (self.active, NAME)
            return
        if action.pos is not None and action.name == "confirm" and self._click_card(action.pos):
            return
        if action.pos is not None and self._list.contains(action.pos):
            self.in_cards = None
        if self.in_cards is not None:
            self._handle_card(action, *self.in_cards)
            return
        chosen = self._list.handle(action)
        if chosen is not None:
            index = self._theme_of(chosen)
            shell.change(
                toggle_aspect(
                    shell.draft, self.active if index is None else index, chosen, shell.book
                )
            )

    def draw(self) -> None:
        shell = self._shell
        draft, book, text = shell.draft, shell.book, shell.text
        self._list.focused_here = self.in_cards is None
        self._list.draw()
        focused = self._list.focused
        if focused is not None:
            aspect = book.aspects[focused.key]
            about = text(aspect.text_key)
            pairs = partners(draft, aspect.id, book)
            if pairs:
                names = ", ".join(text(book.aspects[p].name_key) for p in pairs)
                about += " " + text("creation.pairs", names=names)
            if focused.unavailable:
                about += " " + focused.unavailable
            self._about.set(about)
        if self.in_cards is not None and self.in_cards[1] == NAME:
            self._types.draw(LEFT, TOP + 500)  # no nome do Tema: a inspiração do livro
        else:
            self._about.draw(LEFT, TOP + 500)
        self._help.draw(LEFT, BOTTOM - self._help.size[1])
        y: float = TOP
        for index, (card, field) in enumerate(zip(self._cards, self._fields, strict=True)):
            focus = self.in_cards[1] if self.in_cards and self.in_cards[0] == index else None
            height = card.draw(
                980, y, self._view(index), focus=focus, active=index == self.active, show_name=False
            )
            field.area = card.name_rect()
            field.draw(focused=focus == NAME)
            y += height + 12

    def _view(self, index: int) -> ThemeView:
        shell = self._shell
        draft, book, text = shell.draft, shell.book, shell.text
        theme = draft.themes[index]
        traits = [
            TraitView(
                text(book.aspects[a].name_key),
                draft.level(a),
                "aspect",
                note="- +" if self.in_cards == (index, n) else "",
            )
            for n, a in enumerate(theme.aspects)
        ]
        empty = text("creation.empty_slot")
        traits += [TraitView(empty, None, "missing")] * (book.rules.aspects_per_theme - len(traits))
        return ThemeView(theme.name, traits)

    def _handle_card(self, action: Action, theme: int, row: int) -> None:
        shell = self._shell
        rows = shell.book.rules.aspects_per_theme
        aspects = shell.draft.themes[theme].aspects
        match action.name:
            case "move_up":
                self.in_cards = (
                    (theme, row - 1) if row > NAME else ((theme - 1) % len(self._cards), rows - 1)
                )
            case "move_down":
                self.in_cards = (
                    (theme, row + 1) if row < rows - 1 else ((theme + 1) % len(self._cards), NAME)
                )
            case "move_left" | "move_right" if 0 <= row < len(aspects):
                step = raise_level if action.name == "move_right" else lower_level
                shell.change(step(shell.draft, aspects[row], shell.book))
            case "confirm" if row == NAME:
                self._edit(theme)
            case "confirm" if 0 <= row < len(aspects):
                shell.change(toggle_aspect(shell.draft, theme, aspects[row], shell.book))
        if self.in_cards is not None:
            self.active = self.in_cards[0]

    def _click_card(self, pos: tuple[int, int]) -> bool:
        for index, card in enumerate(self._cards):
            row = card.row_at(pos)
            if row is None:
                continue
            self.active = index
            self.in_cards = (index, row)
            if row == NAME:
                self._edit(index)
            self.refresh()
            return True
        return False

    def _edit(self, index: int) -> None:
        shell = self._shell
        shell.edit(self._fields[index], lambda v: shell.change(rename_theme(shell.draft, index, v)))

    def _theme_of(self, aspect: str) -> int | None:
        for index, theme in enumerate(self._shell.draft.themes):
            if aspect in theme.aspects:
                return index
        return None


class FlawsStep:
    """Os Defeitos: um por Tema, os da Idade e o voluntário, que dá pontos."""

    def __init__(self, shell: Shell) -> None:
        self._shell = shell
        theme = shell.context.theme
        self._list = MenuList(
            theme,
            [],
            x=LEFT,
            y=TOP,
            width=440,
            line_height=44,
            role="reading",
            per_column=15,
            reason=False,
        )
        self._slots = MenuList(
            theme, [], x=1000, y=TOP, width=840, line_height=56, role="reading", reason=False
        )
        self._about = Label(theme, "", role="reading", color="parchment_200", wrap_width=840)
        self._help = Label(
            theme,
            shell.text("creation.flaws_help"),
            role="reading",
            color="parchment_400",
            wrap_width=840,
        )
        self.in_slots = False
        self._slot_keys: list[str] = []

    def refresh(self) -> None:
        shell = self._shell
        draft, book, text = shell.draft, shell.book, shell.text
        slot = self._slot()
        voluntary_slot = slot == "voluntary"
        own = self._own(slot)
        items = []
        for flaw in sorted(book.flaws.values(), key=lambda f: text(f.name_key)):
            reason = None
            if flaw.waiting_key is not None:
                reason = text(flaw.waiting_key)
            elif flaw.id in draft.flaws() and flaw.id != own:
                reason = text("creation.flaw_used")
            elif voluntary_slot and not flaw.voluntary:
                reason = text("creation.not_voluntary")
            items.append(
                MenuItem(flaw.id, text(flaw.name_key), reason, chosen=flaw.id in draft.flaws())
            )
        self._list.set_items(items)
        empty = text("creation.empty_slot")
        slots: list[MenuItem] = []
        self._slot_keys = []
        for number, theme in enumerate(draft.themes, start=1):
            name = text(book.flaws[theme.flaw].name_key) if theme.flaw else empty
            slots.append(
                MenuItem(
                    f"theme_{number - 1}", f"{text('creation.flaw_slot', theme=number)}: {name}"
                )
            )
        for index in range(book.rules.ages[draft.age].flaws):
            age_flaw = draft.age_flaws[index] if index < len(draft.age_flaws) else None
            name = text(book.flaws[age_flaw].name_key) if age_flaw else empty
            slots.append(MenuItem(f"age_{index}", f"{text('creation.age_slot')}: {name}"))
        voluntary = draft.voluntary
        name = text(book.flaws[voluntary.id].name_key) if voluntary else empty
        level = text("creation.voluntary_level", level=voluntary.level) if voluntary else ""
        slots.append(MenuItem("voluntary", f"{text('creation.voluntary')}: {name}", note=level))
        self._slots.set_items(slots)
        self._slot_keys = [item.key for item in slots]

    def handle(self, action: Action) -> None:
        if action.name == "inspect":
            self.in_slots = not self.in_slots
            self.refresh()
            return
        if action.pos is not None and action.name in (POINT, "confirm"):
            x, _ = action.pos
            self.in_slots = x >= 1000
        if self.in_slots:
            before = self._slots.focus
            chosen = self._slots.handle(action)
            slot = self._slot()
            if action.name in ("move_left", "move_right") and slot == "voluntary":
                self._step_voluntary(1 if action.name == "move_right" else -1)
            elif chosen is not None and self._own(chosen) is not None:
                self._clear(chosen)
            if self._slots.focus != before or chosen is not None:
                self.refresh()
            return
        chosen = self._list.handle(action)
        if chosen is not None:
            self._assign(chosen)

    def draw(self) -> None:
        shell = self._shell
        self._list.active = not self.in_slots
        self._slots.active = self.in_slots
        self._list.draw()
        self._slots.draw()
        if self._list.items:
            item = self._list.focused
            flaw = shell.book.flaws[item.key]
            about = shell.text(flaw.text_key)
            if item.unavailable:
                about += " " + item.unavailable
            self._about.set(about)
        self._about.draw(1000, TOP + 380)
        self._help.draw(1000, BOTTOM - self._help.size[1])

    def _slot(self) -> str:
        return self._slot_keys[self._slots.focus] if self._slot_keys else "theme_0"

    def _own(self, slot: str) -> str | None:
        draft = self._shell.draft
        kind, _, number = slot.partition("_")
        if kind == "theme":
            return draft.themes[int(number)].flaw
        if kind == "age":
            index = int(number)
            return draft.age_flaws[index] if index < len(draft.age_flaws) else None
        return draft.voluntary.id if draft.voluntary else None

    def _assign(self, flaw: str) -> None:
        shell = self._shell
        draft, book = shell.draft, shell.book
        slot = self._slot()
        kind, _, number = slot.partition("_")
        if kind == "theme":
            changed = set_flaw(draft, int(number), flaw, book)
        elif kind == "age":
            own = self._own(slot)
            base = toggle_age_flaw(draft, own, book) if own and own != flaw else draft
            changed = toggle_age_flaw(base, flaw, book)
        else:
            if draft.voluntary is not None and draft.voluntary.id == flaw:
                changed = set_voluntary(draft, None, 0, book)
            else:
                level = draft.voluntary.level if draft.voluntary else 1
                changed = set_voluntary(draft, flaw, level, book)
        shell.change(changed)
        if changed != draft and self._own(slot) is not None:
            self._next_empty()

    def _clear(self, slot: str) -> None:
        shell = self._shell
        own = self._own(slot)
        if own is None:
            return
        kind, _, number = slot.partition("_")
        if kind == "theme":
            shell.change(set_flaw(shell.draft, int(number), own, shell.book))
        elif kind == "age":
            shell.change(toggle_age_flaw(shell.draft, own, shell.book))
        else:
            shell.change(set_voluntary(shell.draft, None, 0, shell.book))

    def _step_voluntary(self, step: int) -> None:
        shell = self._shell
        voluntary = shell.draft.voluntary
        if voluntary is not None:
            shell.change(
                set_voluntary(shell.draft, voluntary.id, voluntary.level + step, shell.book)
            )

    def _next_empty(self) -> None:
        for index, slot in enumerate(self._slot_keys):
            if slot != "voluntary" and self._own(slot) is None:
                self._slots.focus = index
                break
        self.refresh()


class AbilitiesStep:
    """Uma Habilidade para cada Aspecto no Nível 3 ou 4 (docs/06 §4). A lista tem as que
    cabem em cada um; as que esperam um sistema aparecem apagadas, com o motivo."""

    def __init__(self, shell: Shell) -> None:
        self._shell = shell
        theme = shell.context.theme
        self._list = MenuList(
            theme, [], x=LEFT, y=TOP + 60, width=760, line_height=44, role="reading", reason=False
        )
        self._header = Label(theme, "", role="heading", color="gold_300", wrap_width=860)
        self._empty = Label(
            theme,
            shell.text("creation.no_ability"),
            role="reading",
            color="parchment_400",
            wrap_width=1200,
        )
        self._about = Label(theme, "", role="reading", color="parchment_200", wrap_width=760)
        self._help = Label(
            theme,
            shell.text("creation.abilities_help"),
            role="reading",
            color="parchment_400",
            wrap_width=760,
        )

    def _aspects(self) -> list[str]:
        """Os Aspectos que dão Habilidade, já escolhida ou não."""
        draft, book = self._shell.draft, self._shell.book
        first = book.rules.ability_levels[0]
        return [a for a in draft.aspects() if draft.level(a) >= first]

    def refresh(self) -> None:
        shell = self._shell
        draft, book, text = shell.draft, shell.book, shell.text
        owed = abilities_owed(draft, book)
        items: list[MenuItem] = []
        for aspect in self._aspects():
            name = text(book.aspects[aspect].name_key)
            left = owed.get(aspect, 0)
            for ability in ability_options(draft, aspect, book):
                known = AbilityPick(aspect=aspect, ability=ability.id) in draft.abilities
                reason = None if known or left else text("creation.abilities_full")
                label = f"{name}: {text(ability.name_key)}"
                items.append(MenuItem(f"{aspect}:{ability.id}", label, reason, chosen=known))
            for ability in waiting(book.aspects[aspect], book.abilities):
                label = f"{name}: {text(ability.name_key)}"
                reason = text(ability.waiting_key or "")
                items.append(MenuItem(f"{aspect}:{ability.id}", label, reason))
        self._header.set(text("creation.abilities_left", left=sum(owed.values())))
        self._list.set_items(items)

    def handle(self, action: Action) -> None:
        chosen = self._list.handle(action)
        if chosen is not None:
            aspect, _, ability = chosen.partition(":")
            self._shell.change(toggle_ability(self._shell.draft, aspect, ability, self._shell.book))

    def draw(self) -> None:
        shell = self._shell
        if not self._aspects():
            self._empty.draw(LEFT, TOP)
            return
        self._header.draw(LEFT, TOP)
        self._list.draw()
        if self._list.items:
            ability = shell.book.abilities[self._list.focused.key.partition(":")[2]]
            self._about.set(shell.text(ability.text_key))
            self._about.draw(980, TOP + 60)
        self._help.draw(980, BOTTOM - self._help.size[1])


class MagicStep:
    """O Grimório: uma Forma pronta por Nível de cada Escola escolhida."""

    def __init__(self, shell: Shell) -> None:
        self._shell = shell
        theme = shell.context.theme
        self._list = MenuList(
            theme, [], x=LEFT, y=TOP + 60, width=760, line_height=48, role="reading", reason=False
        )
        self._header = Label(theme, "", role="heading", color="gold_300", wrap_width=860)
        self._empty = Label(
            theme,
            shell.text("creation.no_school"),
            role="reading",
            color="parchment_400",
            wrap_width=1200,
        )
        self._about = Label(theme, "", role="reading", color="parchment_200", wrap_width=860)
        self._help = Label(
            theme,
            shell.text("creation.magic_help"),
            role="reading",
            color="parchment_400",
            wrap_width=860,
        )

    def refresh(self) -> None:
        shell = self._shell
        draft, book, text = shell.draft, shell.book, shell.text
        items: list[MenuItem] = []
        headers: list[str] = []
        for school in school_levels(draft, book):
            name = text(book.aspects[_school_aspect(book, school)].name_key)
            left = forms_left(draft, school, book)
            headers.append(text("creation.forms_left", school=name, left=left))
            options = form_options(draft, school, book)
            if not options:
                headers[-1] += " " + text("creation.no_forms")
            for form in options:
                known = form.id in draft.forms
                reason = None if known or left else text("creation.forms_full")
                items.append(MenuItem(form.id, text(form.name_key), reason, chosen=known))
        self._header.set(" · ".join(headers))
        self._list.set_items(items)

    def handle(self, action: Action) -> None:
        chosen = self._list.handle(action)
        if chosen is not None:
            self._shell.change(toggle_form(self._shell.draft, chosen, self._shell.book))

    def draw(self) -> None:
        shell = self._shell
        if not school_levels(shell.draft, shell.book):
            self._empty.draw(LEFT, TOP)
            return
        self._header.draw(LEFT, TOP)
        self._list.draw()
        if self._list.items:
            form = shell.book.forms[self._list.focused.key]
            lines = [
                f"{shell.text(f'creation.method.{method}')}: {shell.text(definition.text_key)}"
                for method, definition in form.methods.items()
            ]
            self._about.set("\n".join(lines))
            self._about.draw(980, TOP + 60)
        self._help.draw(980, BOTTOM - self._help.size[1])


def _school_aspect(book: CreationBook, school: str) -> str:
    return next(a.id for a in book.aspects.values() if a.school == school)


class BackpackStep:
    """3 itens comuns e 1 Kit, com os sugeridos pelos Aspectos marcados."""

    def __init__(self, shell: Shell) -> None:
        self._shell = shell
        theme = shell.context.theme
        cell = shell.context.content.document("ui/sheet")["cell"]
        self._grid = GridPicker(theme, LEFT + 40, TOP + 70, cell, columns=5)
        self._count = Label(theme, "", role="ui", color="gold_300")
        self._extra = Label(theme, "", role="reading", color="parchment_200", wrap_width=760)
        self._help = Label(
            theme,
            shell.text("creation.backpack_help"),
            role="reading",
            color="parchment_400",
            wrap_width=760,
        )
        width = shell.context.content.document("ui/sheet")["card_width"]
        self._card = ItemCard(theme, shell.panel, width)

    def refresh(self) -> None:
        shell = self._shell
        draft, book, text = shell.draft, shell.book, shell.text
        liked = suggested(draft, book)
        rules = book.rules
        full = len(draft.items) >= rules.item_picks
        cells: list[Cell] = []
        for item_id in (*rules.starting_items, *book.kits()):
            item = book.items[item_id]
            chosen = item_id in draft.items or item_id == draft.kit
            reason = text("creation.items_full") if full and not chosen and not item.kit else None
            icon = shell.context.theme.assets.image(item.icon)
            cells.append(Cell(item_id, icon, text(item.name_key), chosen, item_id in liked, reason))
        self._grid.set(cells)
        self._count.set(
            text(
                "creation.items_count",
                count=len(draft.items),
                total=rules.item_picks,
                kits=int(draft.kit is not None),
                kit_total=rules.kit_picks,
            )
        )
        extra = [book.items[i] for p in draft.backgrounds for i in book.backgrounds[p.id].items]
        names = ", ".join(text(item.name_key) for item in extra)
        self._extra.set(text("creation.from_background", items=names) if extra else "")
        self._show_card()

    def handle(self, action: Action) -> None:
        shell = self._shell
        chosen = self._grid.handle(action)
        if chosen is not None:
            if shell.book.items[chosen].kit:
                shell.change(set_kit(shell.draft, chosen, shell.book))
            else:
                shell.change(toggle_item(shell.draft, chosen, shell.book))
        self._show_card()

    def draw(self) -> None:
        self._count.draw(LEFT + 40, TOP)
        self._grid.draw()
        bottom = TOP + 70 + self._grid.height + 12
        self._extra.draw(LEFT + 40, bottom)
        self._help.draw(LEFT + 40, BOTTOM - self._help.size[1])
        self._card.draw(1180, TOP)

    def _show_card(self) -> None:
        cell = self._grid.focused
        if cell is None:
            self._card.show(None)
            return
        shell = self._shell
        note = shell.text("creation.suggested") if cell.badge else ""
        item = shell.book.items[cell.key]
        self._card.show(item_card(item, shell.text, shell.context.theme.assets, note=note))


def portrait(shell: Shell, draft: Draft) -> Image:
    return shell.context.theme.assets.image(draft.portrait)


def steps(shell: Shell) -> Sequence[tuple[str, Step]]:
    return (
        ("card", CardStep(shell)),
        ("history", HistoryStep(shell)),
        ("themes", ThemesStep(shell)),
        ("flaws", FlawsStep(shell)),
        ("abilities", AbilitiesStep(shell)),
        ("magic", MagicStep(shell)),
        ("backpack", BackpackStep(shell)),
    )


def points_text(shell: Shell) -> str:
    return shell.text("creation.points", left=points_left(shell.draft, shell.book))
