"""A aba Evolução da ficha (docs/06 §5; docs/04, "Ficha"): Nível, XP, PE, os espaços de
Treino e o Objetivo de cada Tema, e as escolhas que faltam.

Uma lista com os dois espaços de Treino e o Objetivo de cada Tema, mais as escolhas
pendentes: Realizações, pontos de barra, Formas que os Níveis das Escolas deram,
Habilidades dos Níveis 3 e 6 dos Aspectos e Defeitos que o PE baixa. Enter num espaço abre
o que se pode treinar nele; num Tema sem Objetivo, os modelos, o alvo e o nome. P gasta 1
PE no espaço ou no Objetivo, com confirmação. A Realização segue em passos, cada um uma
lista por cima da aba: o que muda no Tema e o Defeito, ou o nome, os Aspectos, os pontos e o
Defeito do Tema novo. As regras são as de `domain/evolution.py`; aqui só se mostra e se pede.
"""

import math
from collections.abc import Callable
from dataclasses import dataclass, field
from typing import cast, get_args

from zehenya.content.loader import evolution_book
from zehenya.domain.abilities import chosen as chosen_abilities
from zehenya.domain.abilities import options as ability_options
from zehenya.domain.abilities import waiting
from zehenya.domain.characters import Character, Trait
from zehenya.domain.evolution import (
    FORM,
    EvolutionBook,
    EvolutionError,
    Growth,
    alter_theme,
    choose_goal,
    create_theme,
    goal_growth,
    goal_targets,
    new_theme_points,
    pending_abilities,
    pending_forms,
    pick_ability,
    pick_form,
    progress,
    raise_limit,
    realizations,
    reducible_flaws,
    set_training,
    spend_on_flaw,
    spend_on_goal,
    spend_on_training,
    trainable,
    xp_to_next,
)
from zehenya.domain.goals import completed
from zehenya.domain.labels import LimitName
from zehenya.domain.magic import Grimoire, School, options
from zehenya.engine.input import Action
from zehenya.presentation.context import GameContext
from zehenya.presentation.growth_view import growth_lines
from zehenya.ui.confirm_dialog import ConfirmDialog
from zehenya.ui.label import Label
from zehenya.ui.menu_list import COLUMN_GAP, MenuItem, MenuList
from zehenya.ui.panel import Panel
from zehenya.ui.text_field import TextField

CLEAR, CANCEL = "clear", "cancel"
NEW_ASPECT, RAISE, NEW_THEME = "new_aspect", "raise", "new_theme"
KEEP, SWAP, REMOVE = "keep", "swap", "remove"
# A lista do que treinar tem quase todos os Aspectos: quebra em colunas, por cima da aba.
PICKER_ROWS, PICKER_COLUMN, PICKER_LINE, PICKER_PADDING = 15, 250, 40, 40
WIDE_COLUMN = 460
ROWS_WIDTH, ROWS_PER_COLUMN = 620, 13
MESSAGE_X, MESSAGE_WIDTH = 1300, 440
FIELD_WIDTH, FIELD_HEIGHT = 720, 56
NAME_LIMIT = 30  # cabe no cartão do Tema, com 5 Temas


@dataclass
class _Realization:
    """O que a Realização em passos já juntou. `levels`: os Níveis do Tema novo."""

    theme: int
    new_aspect: str | None = None
    raise_aspect: str | None = None
    name: str = ""
    levels: dict[str, int] = field(default_factory=dict)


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
        x, y, _, _ = area
        self._x, self._y = x, y
        self._header = Label(theme, "", role="ui", color="gold_300")
        self._rows_y = y + 60
        # Com 4 ou 5 Temas, a lista passa para uma segunda coluna.
        self._rows = MenuList(
            theme,
            [],
            x=x,
            y=self._rows_y,
            width=ROWS_WIDTH,
            line_height=line_height,
            role="reading",
            per_column=ROWS_PER_COLUMN,
        )
        self._help = Label(
            theme, self._text("evolution.help"), role="reading", color="parchment_400"
        )
        self._message = Label(
            theme, "", role="reading", color="parchment_200", wrap_width=MESSAGE_WIDTH
        )
        self._line_height = line_height
        self._picker: MenuList | None = None
        self._picker_title = Label(theme, "", role="ui", color="gold_300")
        self._picking = ""
        self._picker_column: float = PICKER_COLUMN
        self._confirm: ConfirmDialog | None = None
        self._confirming = ""
        self._field: TextField | None = None
        self._typed: Callable[[str], None] = lambda _: None
        self._realization: _Realization | None = None
        self._character: Character | None = None

    @property
    def busy(self) -> bool:
        """Há uma lista, um campo ou uma pergunta aberta por cima: ela recebe as teclas."""
        return self._picker is not None or self._confirm is not None or self._field is not None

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
        if self._field is not None:
            self._handle_field(action, self._field)
            return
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
            self._ask_spend()
            return
        chosen = self._rows.handle(action)
        if chosen is not None:
            self._choose(chosen)

    def draw(self) -> None:
        self._header.draw(self._x, self._y)
        self._rows.draw()
        self._help.draw(self._x, self._rows_y + self._rows.height + 20)
        self._message.draw(self._x + MESSAGE_X, self._rows_y)
        if self._picker is not None:
            columns = math.ceil(len(self._picker.items) / PICKER_ROWS)
            width = columns * (self._picker_column + COLUMN_GAP) + 2 * PICKER_PADDING
            width = max(width, self._picker_title.size[0] + 2 * PICKER_PADDING)
            height = self._picker.height + 3 * PICKER_PADDING
            area = (self._x, self._y - PICKER_PADDING, width, height)
            self._panel.draw(self._context.theme.canvas, area)
            self._picker_title.draw(area[0] + PICKER_PADDING, area[1] + PICKER_PADDING / 2)
            self._picker.draw()
        if self._field is not None:
            area = (
                self._x,
                self._y - PICKER_PADDING,
                FIELD_WIDTH + 2 * PICKER_PADDING,
                FIELD_HEIGHT + 3 * PICKER_PADDING,
            )
            self._panel.draw(self._context.theme.canvas, area)
            self._picker_title.draw(area[0] + PICKER_PADDING, area[1] + PICKER_PADDING / 2)
            self._field.draw(focused=True)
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
        marks = self._book.rules.goal_marks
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
            goal = theme.goal
            note = text("evolution.goal_none")
            if goal is not None:
                note = text("evolution.goal_note", name=goal.name, track=goal.track, marks=marks)
            items.append(
                MenuItem(f"goal:{t}", text("evolution.goal_row", theme=theme.name), note=note)
            )
        for t, side in realizations(character, self._book).items():
            label = text("evolution.realize", theme=character.themes[t].name)
            items.append(MenuItem(f"realize:{t}", label, note=text(f"evolution.side.{side}")))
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
        elif kind == "goal":
            self._open_goal(int(rest))
        elif kind == "realize":
            self._open_realize(int(rest))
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
        found = self._aspect_items(targets, own)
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

    # O Objetivo: o modelo, o alvo e o nome.

    def _open_goal(self, theme: int) -> None:
        """Sem Objetivo, os modelos; os que esperam um sistema, apagados com o motivo. Com
        Objetivo, o texto do modelo ao lado."""
        goal = self._me.themes[theme].goal
        if goal is not None:
            self._message.set(self._text(self._book.goals[goal.model].text_key))
            return
        found = [
            MenuItem(
                model.id,
                self._text(model.name_key),
                None
                if goal_targets(self._me, model.id, self._book)
                else self._text(model.waits_key or ""),
            )
            for model in self._book.goals.values()
        ]
        found.append(MenuItem(CANCEL, self._text("party.cancel")))
        title = self._text("evolution.choose_goal", theme=self._me.themes[theme].name)
        self._open_picker(f"goal_model:{theme}", title, found, WIDE_COLUMN)

    def _open_targets(self, theme: int, model: str) -> None:
        own = {a.id for a in self._me.themes[theme].aspects}
        found = self._aspect_items(goal_targets(self._me, model, self._book), own)
        found.append(MenuItem(CANCEL, self._text("party.cancel")))
        title = self._text(
            "evolution.choose_target", goal=self._text(self._book.goals[model].name_key)
        )
        self._open_picker(f"goal_target:{theme}:{model}", title, found)

    def _ask_goal_name(self, theme: int, model: str, target: str) -> None:
        self._type(
            self._text("evolution.goal_name"),
            self._name(target),
            lambda name: self._apply(
                lambda c: choose_goal(c, theme, model, target, name, self._book)
            ),
        )

    # A Realização.

    def _open_realize(self, theme: int) -> None:
        self._realization = _Realization(theme)
        full = len(self._me.themes) >= self._book.rules.max_themes
        points = new_theme_points(self._me, theme, self._book)
        found = [
            MenuItem(NEW_ASPECT, self._text("evolution.realize.new_aspect")),
            MenuItem(RAISE, self._text("evolution.realize.raise")),
            MenuItem(
                NEW_THEME,
                self._text("evolution.realize.new_theme", points=points),
                self._text("evolution.realize.full") if full else None,
            ),
            MenuItem(CANCEL, self._text("party.cancel")),
        ]
        title = self._text("evolution.realize_title", theme=self._me.themes[theme].name)
        self._open_picker("realize", title, found, WIDE_COLUMN)

    def _realize_choice(self, chosen: str, plan: _Realization) -> None:
        mine = self._me.themes[plan.theme]
        known = {a.id for a in self._me.aspects()}
        if chosen == NEW_ASPECT:
            new = [a for a in self._book.aspects if a not in known]
            found = self._aspect_items(new, set())
            title = self._text("evolution.choose_new_aspect")
            self._open_picker("realize_new", title, [*found, self._cancel_item()])
        elif chosen == RAISE:
            top = self._book.rules.max_level
            found = [
                MenuItem(a.id, self._name(a.id), note=str(a.level))
                for a in mine.aspects
                if a.level < top
            ]
            title = self._text("evolution.choose_raise")
            self._open_picker("realize_raise", title, [*found, self._cancel_item()])
        elif chosen == NEW_THEME:
            self._type(self._text("evolution.theme_name"), "", self._named_theme)

    def _ask_flaw(self, plan: _Realization) -> None:
        """Manter, trocar ou tirar o Defeito do Tema; sem Defeito, a Realização se aplica."""
        flaw = self._me.themes[plan.theme].flaw
        if flaw is None:
            self._alter(plan)
            return
        found = [
            MenuItem(KEEP, self._text("evolution.flaw.keep")),
            MenuItem(SWAP, self._text("evolution.flaw.swap")),
            MenuItem(REMOVE, self._text("evolution.flaw.remove")),
            self._cancel_item(),
        ]
        name = self._text(self._context.content.every_flaw[flaw.id].name_key)
        self._open_picker("realize_flaw", self._text("evolution.flaw_title", flaw=name), found)

    def _open_new_flaws(self, step: str, title: str) -> None:
        owned = {f.id for f in self._me.flaws()}
        found = sorted(
            (
                MenuItem(f.id, self._text(f.name_key))
                for f in self._book.flaws.values()
                if f.id not in owned
            ),
            key=lambda item: item.text,
        )
        self._open_picker(step, title, [*found, self._cancel_item()])

    def _alter(
        self, plan: _Realization, *, new_flaw: str | None = None, remove: bool = False
    ) -> None:
        self._realization = None
        self._grow(
            lambda c: alter_theme(
                c,
                plan.theme,
                self._book,
                new_aspect=plan.new_aspect,
                raise_aspect=plan.raise_aspect,
                new_flaw=new_flaw,
                remove_flaw=remove,
            )
        )

    def _named_theme(self, name: str) -> None:
        plan = self._realization
        if plan is None or not name.strip():
            self._realization = None
            return
        plan.name = name
        self._next_theme_step(plan)

    def _next_theme_step(self, plan: _Realization) -> None:
        """Os Aspectos do Tema novo, um a um; depois, os pontos, um a um; por fim, o Defeito."""
        total = self._book.characters.aspects_per_theme
        if len(plan.levels) < total:
            known = {a.id for a in self._me.aspects()} | set(plan.levels)
            found = self._aspect_items([a for a in self._book.aspects if a not in known], set())
            title = self._text(
                "evolution.choose_theme_aspect", number=len(plan.levels) + 1, total=total
            )
            self._open_picker("theme_aspect", title, [*found, self._cancel_item()])
            return
        left = new_theme_points(self._me, plan.theme, self._book) - sum(
            level - 1 for level in plan.levels.values()
        )
        if left > 0:
            top = self._book.characters.creation_max_level
            found = [
                MenuItem(a, self._name(a), note=str(level))
                for a, level in plan.levels.items()
                if level < top
            ]
            title = self._text("evolution.place_point", left=left)
            self._open_picker("theme_point", title, [*found, self._cancel_item()])
            return
        self._open_new_flaws("theme_flaw", self._text("evolution.choose_flaw"))

    def _create(self, plan: _Realization, flaw: str) -> None:
        self._realization = None
        aspects = [Trait(id=a, level=level) for a, level in plan.levels.items()]
        self._grow(
            lambda c: create_theme(
                c, plan.theme, self._book, name=plan.name, aspects=aspects, flaw=flaw
            )
        )

    # As listas por cima da aba.

    def _open_picker(
        self, key: str, title: str, items: list[MenuItem], column: float = PICKER_COLUMN
    ) -> None:
        """`column`: a largura de cada coluna, maior para os nomes longos."""
        self._picking = key
        self._picker_column = column
        self._picker_title.set(title)
        self._picker = MenuList(
            self._context.theme,
            items,
            x=self._x + PICKER_PADDING,
            y=self._y + PICKER_PADDING,
            width=column,
            line_height=PICKER_LINE,
            role="reading",
            per_column=PICKER_ROWS,
        )
        self._describe()

    def _describe(self) -> None:
        """O texto da Habilidade ou do modelo de Objetivo com o foco, ao lado da lista."""
        picker = self._picker
        if picker is None or not picker.items:
            return
        key = picker.focused.key
        if self._picking.startswith("ability:"):
            ability = self._book.abilities.get(key)
            self._message.set(self._text(ability.text_key) if ability is not None else "")
        elif self._picking.startswith("goal_model:"):
            model = self._book.goals.get(key)
            self._message.set(self._text(model.text_key) if model is not None else "")

    def _handle_picker(self, action: Action, picker: MenuList) -> None:
        if action.name == "cancel":
            self._close()
            return
        chosen = picker.handle(action)
        if chosen is None:
            self._describe()
            return
        self._picker = None
        if chosen == CANCEL:
            self._close()
            return
        step, _, rest = self._picking.partition(":")
        if step == "form":
            self._apply(lambda c: pick_form(c, chosen, self._book))
        elif step == "ability":
            self._apply(lambda c: pick_ability(c, rest, chosen, self._book))
        elif step == "slot":
            self._train(self._picking, chosen)
        elif step == "goal_model":
            self._open_targets(int(rest), chosen)
        elif step == "goal_target":
            theme, model = rest.split(":")
            self._ask_goal_name(int(theme), model, chosen)
        elif self._realization is not None:
            self._realize_step(step, chosen, self._realization)

    def _realize_step(self, step: str, chosen: str, plan: _Realization) -> None:
        if step == "realize":
            self._realize_choice(chosen, plan)
        elif step == "realize_new":
            plan.new_aspect = chosen
            self._ask_flaw(plan)
        elif step == "realize_raise":
            plan.raise_aspect = chosen
            self._ask_flaw(plan)
        elif step == "realize_flaw" and chosen == SWAP:
            self._open_new_flaws("realize_swap", self._text("evolution.choose_flaw"))
        elif step == "realize_flaw":
            self._alter(plan, remove=chosen == REMOVE)
        elif step == "realize_swap":
            self._alter(plan, new_flaw=chosen)
        elif step == "theme_aspect":
            plan.levels[chosen] = 1
            self._next_theme_step(plan)
        elif step == "theme_point":
            plan.levels[chosen] += 1
            self._next_theme_step(plan)
        elif step == "theme_flaw":
            self._create(plan, chosen)

    def _close(self) -> None:
        self._picker = None
        self._realization = None
        self._message.set("")

    def _train(self, key: str, chosen: str) -> None:
        theme, slot = self._slot(key)
        party = self._context.state.party
        aspect, form = None, None
        if chosen.startswith(FORM):
            form = chosen.removeprefix(FORM)
        elif chosen != CLEAR:
            aspect = chosen
        self._grow(
            lambda c: _with_goals(
                c,
                set_training(c, theme, slot, self._book, aspect=aspect, form=form, party=party),
                self._book,
            )
        )

    # O campo de texto do nome.

    def _type(self, title: str, value: str, done: Callable[[str], None]) -> None:
        self._picker_title.set(title)
        area = (self._x + PICKER_PADDING, self._y + PICKER_PADDING, FIELD_WIDTH, FIELD_HEIGHT)
        self._field = TextField(self._context.theme, area, limit=NAME_LIMIT)
        self._field.value = value
        self._field.start()
        self._typed = done
        self._context.inputs.set_typing(True)

    def _handle_field(self, action: Action, text_field: TextField) -> None:
        result = text_field.handle(action)
        if result is None:
            return
        self._field = None
        self._context.inputs.set_typing(False)
        if result == "done":
            self._typed(text_field.value)
        else:
            self._realization = None

    # Pontos de Estória.

    def _ask_spend(self) -> None:
        key = self._rows.focused.key if self._rows.items else ""
        kind, _, rest = key.partition(":")
        if kind == "slot" and progress(self._me, *self._slot(key), self._book):
            self._ask(key, self._text("evolution.confirm_slot"))
        elif kind == "goal":
            goal = self._me.themes[int(rest)].goal
            if goal is not None and not completed(goal, self._book.rules.goal_marks):
                self._ask(key, self._text("evolution.confirm_goal"))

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
        elif kind == "goal":
            self._grow(
                lambda c: _with_goals(c, spend_on_goal(c, int(rest), self._book), self._book)
            )
        else:
            theme, slot = self._slot(key)
            self._grow(lambda c: spend_on_training(c, theme, slot, self._book))

    # Apoio.

    def _apply(self, change: Callable[[Character], Character]) -> None:
        try:
            changed = change(self._me)
        except EvolutionError:
            self._message.set(self._text("evolution.refused"))
            return
        self._message.set("")
        self._replace(changed)

    def _grow(self, change: Callable[[Character], tuple[Character, tuple[Growth, ...]]]) -> None:
        """Muda a ficha e conta ao lado o que cresceu."""
        try:
            changed, growth = change(self._me)
        except EvolutionError:
            self._message.set(self._text("evolution.refused"))
            return
        self._replace(changed)
        content = self._context.content
        lines = growth_lines(
            {changed.id: growth},
            {changed.id: changed.name},
            {aspect_id: a.name_key for aspect_id, a in content.aspects.items()},
            {form_id: f.name_key for form_id, f in content.forms.items()},
            self._context.text,
        )
        self._message.set("\n".join(lines))

    def _aspect_items(self, targets: list[str], own: set[str]) -> list[MenuItem]:
        """Os do Tema primeiro, como na ficha; os outros e as Formas, pelo nome."""
        found = [MenuItem(t, self._name(t)) for t in targets if t in own]
        found += sorted(
            (MenuItem(t, self._name(t.removeprefix(FORM))) for t in targets if t not in own),
            key=lambda item: item.text,
        )
        return found

    def _cancel_item(self) -> MenuItem:
        return MenuItem(CANCEL, self._text("party.cancel"))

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


def _with_goals(
    before: Character, after: Character, book: EvolutionBook
) -> tuple[Character, tuple[Growth, ...]]:
    """A ficha mudada e os Objetivos que ela fez andar, para o aviso."""
    return after, goal_growth(before, after, book)
