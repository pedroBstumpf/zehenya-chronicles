"""A aba Evolução da ficha (docs/06 §5; docs/04, "Ficha"): Nível, XP, PE, os espaços de
Treino de cada Tema e as escolhas que faltam.

Uma lista com uma linha por espaço de Treino, mais as escolhas pendentes: pontos de barra,
Formas que os Níveis das Escolas deram, Habilidades dos Níveis 3 e 6 dos Aspectos e Defeitos
que o PE baixa. Na lista das Habilidades, o texto da que tem o foco aparece ao lado. Enter
num espaço abre o que se pode treinar nele; P gasta 1 PE no espaço, com confirmação. As
regras são as de `domain/evolution.py`; aqui só se mostra e se pede.
"""

import math
from collections.abc import Callable
from typing import cast, get_args

from zehenya.content.loader import evolution_book
from zehenya.domain.abilities import chosen as chosen_abilities
from zehenya.domain.abilities import options as ability_options
from zehenya.domain.abilities import waiting
from zehenya.domain.characters import Character
from zehenya.domain.evolution import (
    FORM,
    EvolutionError,
    pending_abilities,
    pending_forms,
    pick_ability,
    pick_form,
    progress,
    raise_limit,
    reducible_flaws,
    set_training,
    spend_on_flaw,
    spend_on_training,
    trainable,
    xp_to_next,
)
from zehenya.domain.labels import LimitName
from zehenya.domain.magic import Grimoire, School, options
from zehenya.engine.input import Action
from zehenya.presentation.context import GameContext
from zehenya.presentation.growth_view import growth_lines
from zehenya.ui.confirm_dialog import ConfirmDialog
from zehenya.ui.label import Label
from zehenya.ui.menu_list import COLUMN_GAP, MenuItem, MenuList
from zehenya.ui.panel import Panel

CLEAR, CANCEL = "clear", "cancel"
# A lista do que treinar tem quase todos os Aspectos: quebra em colunas, por cima da aba.
PICKER_ROWS, PICKER_COLUMN, PICKER_LINE, PICKER_PADDING = 15, 250, 40, 40


class EvolutionTab:
    """`member`: quem a ficha mostra; `replace` grava a ficha mudada no `GameState`."""

    def __init__(
        self,
        context: GameContext,
        panel: Panel,
        area: tuple[float, float, float, float],
        line_height: float,
        replace: Callable[[Character], None],
    ) -> None:
        self._context = context
        self._panel = panel
        self._book = evolution_book(context.content)
        self._replace = replace
        theme = context.theme
        x, y, width, _ = area
        self._x, self._y = x, y
        self._header = Label(theme, "", role="ui", color="gold_300")
        self._rows_y = y + 60
        self._rows = MenuList(
            theme, [], x=x, y=self._rows_y, width=width, line_height=line_height, role="reading"
        )
        self._help = Label(
            theme, self._text("evolution.help"), role="reading", color="parchment_400"
        )
        self._message = Label(theme, "", role="reading", color="parchment_200", wrap_width=760)
        self._line_height = line_height
        self._picker: MenuList | None = None
        self._picker_title = Label(theme, "", role="ui", color="gold_300")
        self._picking = ""
        self._confirm: ConfirmDialog | None = None
        self._confirming = ""
        self._character: Character | None = None

    @property
    def busy(self) -> bool:
        """Há uma lista ou uma pergunta aberta por cima: ela recebe as teclas."""
        return self._picker is not None or self._confirm is not None

    def refresh(self, character: Character) -> None:
        self._character = character
        rules, text = self._book.rules, self._text
        header = text(
            "evolution.header",
            level=character.level,
            xp=character.xp,
            next=xp_to_next(character.level, rules),
            points=character.story_points,
            max=rules.max_story_points,
        )
        if character.story_points >= rules.max_story_points:
            # O aviso antes: com o máximo, o PE do próximo Nível se perde (docs/06 §5).
            header = f"{header} · {text('evolution.full')}"
        self._header.set(header)
        self._rows.set_items(self._items(character))

    def handle(self, action: Action) -> None:
        if self._confirm is not None:
            answer = self._confirm.handle(action)
            if answer is not None:
                self._confirm = None
                if answer:
                    self._spend(self._confirming)
            return
        if self._picker is not None:
            self._handle_picker(action, self._picker)
            return
        if action.name == "menu_spend":
            key = self._rows.focused.key if self._rows.items else ""
            if key.startswith("slot:") and progress(self._me, *self._slot(key), self._book):
                self._ask(key, self._text("evolution.confirm_slot"))
            return
        chosen = self._rows.handle(action)
        if chosen is not None:
            self._choose(chosen)

    def draw(self) -> None:
        self._header.draw(self._x, self._y)
        self._rows.draw()
        self._help.draw(self._x, self._rows_y + self._rows.height + 20)
        self._message.draw(self._x + 1000, self._y)
        if self._picker is not None:
            columns = math.ceil(len(self._picker.items) / PICKER_ROWS)
            width = columns * (PICKER_COLUMN + COLUMN_GAP) + 2 * PICKER_PADDING
            height = self._picker.height + 3 * PICKER_PADDING
            area = (self._x, self._y - PICKER_PADDING, width, height)
            self._panel.draw(self._context.theme.canvas, area)
            self._picker_title.draw(area[0] + PICKER_PADDING, area[1] + PICKER_PADDING / 2)
            self._picker.draw()
        if self._confirm is not None:
            self._confirm.draw()

    # A lista.

    @property
    def _me(self) -> Character:
        if self._character is None:
            raise RuntimeError("a aba Evolução mostra alguém só depois de refresh")
        return self._character

    def _items(self, character: Character) -> list[MenuItem]:
        text, content = self._text, self._context.content
        items = []
        for t, theme in enumerate(character.themes):
            for s in range(self._book.rules.slots_per_theme):
                found = progress(character, t, s, self._book)
                slot = theme.training[s] if s < len(theme.training) else None
                note = text("evolution.free")
                if slot is not None and found is not None:
                    note = f"{self._name(slot.form or slot.aspect or '')} {found[0]}/{found[1]}"
                label = text("evolution.slot", theme=theme.name, slot=s + 1)
                items.append(MenuItem(f"slot:{t}:{s}", label, note=note))
        left = text("evolution.bar_left", points=character.bar_points)
        for limit in get_args(LimitName) if character.bar_points else ():
            label = text("evolution.bar", limit=text(f"combat.limit.{limit}"))
            note = f"{character.limits[limit]} · {left}"
            items.append(MenuItem(f"limit:{limit}", label, note=note))
        for school, count in pending_forms(character, self._book).items():
            label = text("evolution.pick_form", school=text(content.aspects[school].name_key))
            items.append(MenuItem(f"form:{school}", label, note=str(count)))
        for aspect, count in pending_abilities(character, self._book).items():
            label = text("evolution.pick_ability", aspect=self._name(aspect))
            items.append(MenuItem(f"ability:{aspect}", label, note=str(count)))
        no_points = None if character.story_points else text("evolution.no_points")
        for index, flaw in enumerate(reducible_flaws(character)):
            if flaw.level <= 1:
                continue
            label = text("evolution.flaw", flaw=text(content.every_flaw[flaw.id].name_key))
            items.append(MenuItem(f"flaw:{index}", label, no_points, note=str(flaw.level)))
        return items

    def _choose(self, key: str) -> None:
        kind, _, rest = key.partition(":")
        if kind == "slot":
            self._open_slot(key)
        elif kind == "limit":
            self._apply(lambda c: raise_limit(c, cast(LimitName, rest), self._book))
        elif kind == "form":
            self._open_forms(key, rest)
        elif kind == "ability":
            self._open_abilities(key, rest)
        elif kind == "flaw":
            self._ask(key, self._text("evolution.confirm_flaw"))

    # O que se treina num espaço, e a Forma de uma escolha de Nível.

    def _open_slot(self, key: str) -> None:
        theme, slot = self._slot(key)
        party = self._context.state.party
        own = {a.id for a in self._me.themes[theme].aspects}
        targets = trainable(self._me, theme, self._book, party, slot)
        # Os do Tema primeiro, como na ficha; os novos e as Formas, pelo nome.
        found = [MenuItem(t, self._name(t)) for t in targets if t in own]
        found += sorted(
            (MenuItem(t, self._name(t.removeprefix(FORM))) for t in targets if t not in own),
            key=lambda item: item.text,
        )
        found += [
            MenuItem(CLEAR, self._text("evolution.clear")),
            MenuItem(CANCEL, self._text("party.cancel")),
        ]
        title = self._text("evolution.choose_training", theme=self._me.themes[theme].name)
        self._open_picker(key, title, found)

    def _open_forms(self, key: str, school: str) -> None:
        level = next(a.level for a in self._me.aspects() if a.id == school)
        grimoire = Grimoire(frozenset(self._me.forms))
        found = [
            MenuItem(f.id, self._name(f.id), note=str(f.grade))
            for f in options(grimoire, cast(School, school), level, self._book.forms)
        ]
        found.append(MenuItem(CANCEL, self._text("party.cancel")))
        self._open_picker(key, self._text("evolution.choose_form"), found)

    def _open_abilities(self, key: str, aspect: str) -> None:
        """As Habilidades que cabem no Aspecto; a que já está nele vira Nv. 2. As que esperam
        um sistema aparecem apagadas, com o motivo."""
        content, book = self._context.content, self._book
        definition = content.aspects[aspect]
        mine = chosen_abilities(self._me.abilities, aspect)
        found = [
            MenuItem(
                a.id,
                self._text(a.name_key),
                note=self._text("evolution.rank_two") if a.id in mine else "",
            )
            for a in ability_options(definition, self._me.abilities, book.abilities)
        ]
        found += [
            MenuItem(a.id, self._text(a.name_key), self._text(a.waiting_key or ""))
            for a in waiting(definition, book.abilities)
        ]
        found.append(MenuItem(CANCEL, self._text("party.cancel")))
        title = self._text("evolution.choose_ability", aspect=self._name(aspect))
        self._open_picker(key, title, found)
        self._describe()

    def _describe(self) -> None:
        """O texto da Habilidade com o foco, ao lado da lista."""
        picker = self._picker
        if picker is None or not self._picking.startswith("ability:") or not picker.items:
            return
        ability = self._book.abilities.get(picker.focused.key)
        self._message.set(self._text(ability.text_key) if ability is not None else "")

    def _open_picker(self, key: str, title: str, items: list[MenuItem]) -> None:
        self._picking = key
        self._picker_title.set(title)
        self._picker = MenuList(
            self._context.theme,
            items,
            x=self._x + PICKER_PADDING,
            y=self._y + PICKER_PADDING,
            width=PICKER_COLUMN,
            line_height=PICKER_LINE,
            role="reading",
            per_column=PICKER_ROWS,
        )

    def _handle_picker(self, action: Action, picker: MenuList) -> None:
        if action.name == "cancel":
            self._picker = None
            self._message.set("")
            return
        chosen = picker.handle(action)
        if chosen is None:
            self._describe()
            return
        self._picker = None
        if chosen == CANCEL:
            self._message.set("")
            return
        if self._picking.startswith("form:"):
            self._apply(lambda c: pick_form(c, chosen, self._book))
            return
        if self._picking.startswith("ability:"):
            owner = self._picking.removeprefix("ability:")
            self._apply(lambda c: pick_ability(c, owner, chosen, self._book))
            return
        theme, slot = self._slot(self._picking)
        party = self._context.state.party
        aspect, form = None, None
        if chosen.startswith(FORM):
            form = chosen.removeprefix(FORM)
        elif chosen != CLEAR:
            aspect = chosen
        self._apply(
            lambda c: set_training(
                c, theme, slot, self._book, aspect=aspect, form=form, party=party
            )
        )

    # Pontos de Estória.

    def _ask(self, key: str, question: str) -> None:
        self._confirming = key
        self._confirm = ConfirmDialog(
            self._context.theme,
            self._panel,
            question,
            yes=self._text("evolution.spend"),
            no=self._text("party.cancel"),
            width=720,
            line_height=self._line_height,
        )

    def _spend(self, key: str) -> None:
        kind, _, rest = key.partition(":")
        if kind == "flaw":
            self._apply(lambda c: spend_on_flaw(c, int(rest), self._book))
            return
        theme, slot = self._slot(key)
        try:
            spent, growth = spend_on_training(self._me, theme, slot, self._book)
        except EvolutionError:
            self._message.set(self._text("evolution.refused"))
            return
        self._replace(spent)
        content = self._context.content
        lines = growth_lines(
            {spent.id: growth},
            {spent.id: spent.name},
            {aspect_id: a.name_key for aspect_id, a in content.aspects.items()},
            {form_id: f.name_key for form_id, f in content.forms.items()},
            self._context.text,
        )
        self._message.set("\n".join(lines))

    # Apoio.

    def _apply(self, change: Callable[[Character], Character]) -> None:
        try:
            changed = change(self._me)
        except EvolutionError:
            self._message.set(self._text("evolution.refused"))
            return
        self._message.set("")
        self._replace(changed)

    def _slot(self, key: str) -> tuple[int, int]:
        _, theme, slot = key.split(":")
        return int(theme), int(slot)

    def _name(self, item_id: str) -> str:
        content = self._context.content
        if item_id in content.aspects:
            return self._text(content.aspects[item_id].name_key)
        if item_id in content.forms:
            return self._text(content.forms[item_id].name_key)
        return item_id

    def _text(self, key: str, **values: object) -> str:
        text = self._context.text(key)
        return text.format(**values) if values else text
