"""Ficha do grupo (docs/06 §3, "A ficha"; docs/04), por cima da exploração.

Retratos do grupo no alto (PgUp e PgDn, ou clique, trocam o personagem) e seis abas
(F1 a F6): Ficha, Evolução, Mochila, Laços, Arquétipos e Anotações. A Evolução está em
`evolution.py`. Na Mochila, Enter põe ou tira
do lugar de costume (a arma na mão direita, o escudo na esquerda, a armadura no corpo); Z
e X, numa mão; 1 a 6, num espaço da barra rápida, que aparece embaixo como na luta. G dá
o item a outro do grupo. C, Esc ou o botão direito fecham; I abre e fecha a
Mochila. O que a ficha muda vai direto para o `GameState`.

Os campos de sistemas que ainda não existem (Renome, Promessas, Diário) não aparecem: cada
tarefa põe o seu.
"""

from typing import get_args

from zehenya.domain.abilities import chosen, limits_of
from zehenya.domain.characters import Character, equip, give, hold, put_in_bar
from zehenya.domain.conditions import LimitBar as BarState
from zehenya.domain.conditions import limit_bar
from zehenya.domain.hands import BAR_SLOTS, HANDS, Hand, held, item_kinds
from zehenya.domain.labels import LimitName
from zehenya.engine.canvas import Canvas
from zehenya.engine.input import POINT, Action
from zehenya.presentation.context import GameContext
from zehenya.presentation.item_view import item_card
from zehenya.scenes.party.evolution import EvolutionTab
from zehenya.ui.aspect_list import ArchetypeView, AspectList, AspectRow
from zehenya.ui.item_card import ItemCard
from zehenya.ui.label import Label
from zehenya.ui.level_diamond import LevelDiamond
from zehenya.ui.limit_bar import COLUMN, BarValue, LimitBar
from zehenya.ui.menu_list import MenuItem, MenuList
from zehenya.ui.panel import Panel
from zehenya.ui.quick_bar import QuickBar, Slot
from zehenya.ui.tab_bar import TabBar
from zehenya.ui.theme_card import ThemeCard, ThemeView, TraitView
from zehenya.ui.tooltip import Tooltip

TABS = ("sheet", "evolution", "backpack", "bonds", "archetypes", "notes")
LEFT, RIGHT, TOP, BOTTOM = 80, 1840, 260, 960
PORTRAIT = 96
CARD_GAP = 30
GIVE_CANCEL = "cancel"
HAND_KEYS: dict[str, Hand] = {"hand_left": "left", "hand_right": "right"}
QUICK_KEYS = tuple(f"quick_{n}" for n in range(1, BAR_SLOTS + 1))


class PartyScene:
    def __init__(self, context: GameContext, tab: str = "sheet") -> None:
        self._context = context
        content, theme = context.content, context.theme
        layout = content.document("ui/sheet")
        frame = layout["panel"]
        self._panel = Panel(theme.assets.image(frame["image"]), frame["slice"], frame["border"])
        mark = layout["diamond"]
        self._diamond = LevelDiamond(theme, theme.assets.image(mark["image"]), mark["size"])
        line = layout["line"]
        self._tabs = TabBar(
            theme, [self._text(f"party.tab.{t}") for t in TABS], (LEFT, 160, RIGHT - LEFT, 64)
        )
        self._tabs.active = TABS.index(tab)
        self.member = 0
        self._tooltip = Tooltip(theme, self._panel)
        self._help = Label(theme, self._text("party.help"), role="reading", color="parchment_400")
        # Ficha.
        self._name = Label(theme, "", role="heading", color="gold_300")
        self._about = Label(theme, "", role="reading", color="parchment_200", wrap_width=700)
        self._limits_title = Label(theme, self._text("party.limits"), role="ui", color="gold_300")
        # Sem nome: só as três colunas, a partir do título.
        self._limits = LimitBar(theme, 3 * COLUMN)
        self._conditions = Label(theme, "", role="reading", color="parchment_200", wrap_width=760)
        # Os cartões dos Temas, pelo número deles: com 4 ou 5, ficam mais estreitos.
        self._cards: dict[int, list[ThemeCard]] = {}
        self._card_line = line - 6
        self._extra = Label(theme, "", role="reading", color="parchment_200", wrap_width=1760)
        # Mochila.
        self._items = MenuList(
            theme, [], x=LEFT, y=TOP + 50, width=760, line_height=line, role="reading", reason=False
        )
        self._backpack_help = Label(
            theme, self._text("party.backpack_help"), role="reading", color="parchment_400"
        )
        self._card = ItemCard(theme, self._panel, layout["card_width"])
        self._kinds = item_kinds(content.items, content.weapons)
        sizes = content.document("ui/combat")["layout"]
        self._quick = QuickBar(
            theme, self._panel, bottom=BOTTOM + 40, hand=sizes["hand_size"], cell=sizes["cell_size"]
        )
        self._give: MenuList | None = None
        self._give_title = Label(theme, "", role="ui", color="gold_300")
        # Laços, Arquétipos e Anotações.
        self._bonds = MenuList(
            theme, [], x=LEFT, y=TOP, width=900, line_height=line, role="reading", reason=False
        )
        self._empty = Label(theme, "", role="reading", color="parchment_400", wrap_width=1200)
        self._archetypes = AspectList(theme, self._diamond, (LEFT, TOP, 820, 640), line + 6)
        self._aspect_about = Label(theme, "", role="reading", color="parchment_200", wrap_width=860)
        self._archetypes_help = Label(
            theme,
            self._text("party.archetypes_help"),
            role="reading",
            color="parchment_400",
            wrap_width=860,
        )
        self._notes = Label(theme, "", role="reading", color="parchment_200", wrap_width=1700)
        self._evolution = EvolutionTab(
            context,
            self._panel,
            (LEFT, TOP, 860, BOTTOM - TOP),
            line,
            lambda character: self._set(self.member, character),
        )
        self._refresh()

    @property
    def tab(self) -> str:
        return TABS[self._tabs.active]

    @property
    def character(self) -> Character:
        return self._context.state.party[self.member]

    def handle(self, action: Action) -> None:
        if self._give is not None:
            self._handle_give(action, self._give)
            return
        if self.tab == "evolution" and self._evolution.busy:
            self._evolution.handle(action)
            self._refresh()
            return
        party = self._context.state.party
        match action.name:
            case "cancel" | "party":
                self._context.scenes.pop()
                return
            case "inventory" if self.tab == "backpack":
                self._context.scenes.pop()
                return
            case "inventory":
                self._tabs.active = TABS.index("backpack")
            case name if name.startswith("group_"):
                self._tabs.active = int(name.removeprefix("group_")) - 1
            case "menu_prev" | "menu_next":
                step = -1 if action.name == "menu_prev" else 1
                self.member = (self.member + step) % len(party)
            case "confirm" if (
                action.pos is not None and (at := self._portrait_at(action.pos)) is not None
            ):
                self.member = at
            case _:
                if self._tabs.handle(action) is None:
                    self._handle_tab(action)
        self._refresh()

    def update(self, dt: float) -> None:
        pass

    def draw(self, canvas: Canvas) -> None:
        theme = self._context.theme
        canvas.fill_rect((0, 0, *canvas.size), theme.color("leather_950"))
        for index, member in enumerate(self._context.state.party):
            x = LEFT + index * (PORTRAIT + 24)
            canvas.draw(theme.assets.image(member.portrait), (x, 40, PORTRAIT, PORTRAIT))
            if index == self.member:
                corners = [
                    (x, 40),
                    (x + PORTRAIT, 40),
                    (x + PORTRAIT, 40 + PORTRAIT),
                    (x, 40 + PORTRAIT),
                ]
                canvas.lines(corners, theme.color("gold_400"), width=4, closed=True)
        self._tabs.draw()
        getattr(self, f"_draw_{self.tab}")()
        self._help.draw(LEFT, BOTTOM + 60)
        if self._give is not None:
            area = (660, 340, 600, self._give.height + 120)
            self._panel.draw(canvas, area)
            self._give_title.draw(area[0] + 40, area[1] + 30)
            self._give.draw()
        self._tooltip.draw()

    # Cada aba.

    def _handle_tab(self, action: Action) -> None:
        if self.tab == "backpack":
            self._handle_backpack(action)
        elif self.tab == "evolution":
            self._evolution.handle(action)
        elif self.tab == "archetypes":
            self._archetypes.handle(action)
        elif self.tab == "sheet" and action.name == POINT and action.pos is not None:
            self._hover_limits(action.pos)

    def _refresh(self) -> None:
        text, content = self._text, self._context.content
        character = self.character
        self._name.set(character.name)
        about = [
            " · ".join(
                (
                    text(f"species.{character.species}"),
                    text(f"age.{character.age}"),
                    text(f"size.{character.size}"),
                )
            ),
            text("party.silver", silver=self._context.state.silver),
        ]
        self._about.set("\n".join(about))
        conditions = [
            f"{text(content.conditions[c.definition].name_key)} {c.level}"
            for c in character.conditions
        ]
        self._conditions.set(", ".join(conditions) or text("party.no_conditions"))
        extra = []
        flaws = [*character.age_flaws, *((character.voluntary,) if character.voluntary else ())]
        defs = content.every_flaw
        if flaws:
            extra.append(", ".join(f"{text(defs[f.id].name_key)} {f.level}" for f in flaws))
        if character.marks:
            marks = ", ".join(f"{text(defs[f.id].name_key)} {f.level}" for f in character.marks)
            extra.append(text("party.marks", marks=marks))
        if character.forms:
            names = ", ".join(text(content.forms[f].name_key) for f in character.forms)
            extra.append(text("party.forms", forms=names))
        self._extra.set("\n".join(extra))
        self._evolution.refresh(character)
        self._refresh_backpack()
        self._refresh_bonds()
        self._refresh_archetypes()
        notes = []
        for pick in character.backgrounds:
            background = content.backgrounds[pick.id]
            line = f"{text(background.name_key)}: {text(background.text_key)}"
            notes.append(f"{line}\n    “{pick.note}”" if pick.note else line)
        self._notes.set(f"{text('party.history')}\n\n" + "\n\n".join(notes))

    def _draw_sheet(self) -> None:
        theme = self._context.theme
        character = self.character
        content, text = self._context.content, self._text
        theme.canvas.draw(theme.assets.image(character.portrait), (LEFT, TOP, 200, 200))
        self._name.draw(LEFT + 230, TOP)
        self._about.draw(LEFT + 230, TOP + self._name.size[1] + 12)
        self._limits_title.draw(1000, TOP)
        bars = [
            BarValue(text(f"combat.limit.{limit}"), bar.remaining, bar.cap)
            for limit, bar in self._bars(character)
        ]
        height = self._limits.draw(1000, TOP + 50, "", bars, "parchment_50")
        self._conditions.draw(1000, TOP + 60 + height)
        cards = self._theme_cards(len(character.themes))
        bottom: float = TOP + 330
        for index, (card, theme_sheet) in enumerate(zip(cards, character.themes, strict=True)):
            traits = [
                TraitView(
                    text(content.aspects[a.id].name_key),
                    a.level,
                    "aspect",
                    self._abilities_note(character, a.id),
                )
                for a in theme_sheet.aspects
            ]
            flaw = theme_sheet.flaw
            if flaw is not None:
                name = text(content.flaws[flaw.id].name_key)
                traits.append(TraitView(name, flaw.level, "flaw"))
            goal = theme_sheet.goal
            line = text("party.no_goal")
            if goal is not None:
                line = text("party.goal", name=goal.name, track=goal.track)
            view = ThemeView(theme_sheet.name, traits, line)
            height = card.draw(LEFT + index * (card.width + CARD_GAP), TOP + 330, view)
            bottom = max(bottom, TOP + 330 + height)
        self._extra.draw(LEFT, bottom + 20)

    def _theme_cards(self, count: int) -> list[ThemeCard]:
        """Um cartão por Tema, lado a lado na largura da ficha; até 3, na largura de 3."""
        if count not in self._cards:
            width = (RIGHT - LEFT - 2 * CARD_GAP) / 3
            if count > 3:
                width = (RIGHT - LEFT - (count - 1) * CARD_GAP) / count
            theme = self._context.theme
            self._cards[count] = [
                ThemeCard(theme, self._panel, self._diamond, width, self._card_line)
                for _ in range(count)
            ]
        return self._cards[count]

    def _abilities_note(self, character: Character, aspect: str) -> str:
        """As Habilidades do Aspecto, ao lado dele: a de Nv. 2 leva o número."""
        content = self._context.content
        mine = chosen(character.abilities, aspect)
        return " · ".join(
            self._text(content.abilities[a].name_key) + (" 2" if mine.count(a) > 1 else "")
            for a in dict.fromkeys(mine)
        )

    def _bars(self, character: Character) -> list[tuple[LimitName, BarState]]:
        content = self._context.content
        defs = content.conditions
        conditions = tuple(c.condition() for c in character.conditions)
        limits = limits_of(character, content.abilities)
        return [
            (limit, limit_bar(limit, limits[limit], conditions, defs))
            for limit in get_args(LimitName)
        ]

    def _hover_limits(self, pos: tuple[int, int]) -> None:
        index = self._limits.hit(pos)
        if index is None:
            self._tooltip.hide()
            return
        self._tooltip.show(self._conditions.text, pos)

    def _refresh_backpack(self) -> None:
        content, text = self._context.content, self._text
        items = []
        for carried in self.character.items:
            item = content.items[carried.item]
            notes = []
            if carried.equipped:
                notes.append(text("party.equipped"))
            if carried.hand is not None:
                both = self._kinds[carried.item] == "two"
                notes.append(text("party.both_hands" if both else f"party.hand.{carried.hand}"))
            if carried.bar is not None:
                notes.append(text("party.bar", slot=carried.bar + 1))
            if carried.uses is not None and item.uses is not None:
                notes.append(f"{carried.uses}/{item.uses}")
            placed = carried.equipped or carried.hand is not None or carried.bar is not None
            items.append(
                MenuItem(carried.item, text(item.name_key), chosen=placed, note=" · ".join(notes))
            )
        self._items.set_items(items)
        self._show_card()

    def _show_card(self) -> None:
        character = self.character
        if not character.items:
            self._card.show(None)
            return
        carried = character.items[self._items.focus]
        item = self._context.content.items[carried.item]
        self._card.show(item_card(item, self._text, self._context.theme.assets, uses=carried.uses))

    def _handle_backpack(self, action: Action) -> None:
        if action.name == POINT and action.pos is not None:
            explanation = self._card.explanation_at(action.pos)
            if explanation:
                self._tooltip.show(explanation, action.pos)
            else:
                self._tooltip.hide()
        if (
            action.name == "menu_give"
            and self.character.items
            and len(self._context.state.party) > 1
        ):
            self._open_give()
            return
        focus, character = self._items.focus, self.character
        if character.items and action.name in HAND_KEYS:
            self._set(self.member, hold(character, focus, HAND_KEYS[action.name], self._kinds))
        elif character.items and action.name in QUICK_KEYS:
            slot = QUICK_KEYS.index(action.name)
            self._set(self.member, put_in_bar(character, focus, slot, self._kinds))
        elif self._items.handle(action) is not None:
            content = self._context.content
            self._set(self.member, equip(character, self._items.focus, content.items, self._kinds))
        self._show_card()

    def _open_give(self) -> None:
        theme, text = self._context.theme, self._text
        others = [
            MenuItem(m.id, m.name)
            for i, m in enumerate(self._context.state.party)
            if i != self.member
        ]
        others.append(MenuItem(GIVE_CANCEL, text("party.cancel")))
        item = self._context.content.items[self.character.items[self._items.focus].item]
        self._give_title.set(text("party.give_to", item=text(item.name_key)))
        self._give = MenuList(theme, others, x=700, y=420, width=520, line_height=56)

    def _handle_give(self, action: Action, menu: MenuList) -> None:
        if action.name == "cancel":
            self._give = None
            return
        chosen = menu.handle(action)
        if chosen is None:
            return
        self._give = None
        if chosen != GIVE_CANCEL:
            party = self._context.state.party
            target = next(i for i, m in enumerate(party) if m.id == chosen)
            giver, receiver = give(self.character, self._items.focus, party[target])
            self._set(self.member, giver)
            self._set(target, receiver)
        self._refresh()

    def _draw_backpack(self) -> None:
        self._backpack_help.draw(LEFT, TOP)
        if self.character.items:
            self._items.draw()
            self._card.draw(1180, TOP)
            self._quick.set(self._slots())
            self._quick.draw()
        else:
            self._empty.set(self._text("party.empty_backpack"))
            self._empty.draw(LEFT, TOP + 50)

    def _slots(self) -> list[Slot]:
        """As mãos e a barra do personagem, como na luta."""
        assets, items = self._context.theme.assets, self._context.content.items
        carried = self.character.items
        places = [c.place for c in carried]
        kinds = [self._kinds[c.item] for c in carried]
        slots = []
        for hand in HANDS:
            index = held(places, kinds, hand)
            icon = assets.image(items[carried[index].item].icon) if index is not None else None
            faded = index is not None and carried[index].hand != hand
            slots.append(Slot(hand, self._text(f"combat.key.{hand}"), icon, faded=faded))
        for slot in range(BAR_SLOTS):
            found = next((c for c in carried if c.bar == slot), None)
            icon = assets.image(items[found.item].icon) if found is not None else None
            slots.append(Slot(str(slot), str(slot + 1), icon))
        return slots

    def _refresh_bonds(self) -> None:
        names = {m.id: m.name for m in self._context.state.party}
        self._bonds.set_items(
            [
                MenuItem(b.id, names.get(b.id, b.id), note=f"{b.level:+d}")
                for b in self.character.bonds
            ]
        )

    def _draw_evolution(self) -> None:
        self._evolution.draw()

    def _draw_bonds(self) -> None:
        if self.character.bonds:
            self._bonds.draw()
        else:
            self._empty.set(self._text("party.no_bonds"))
            self._empty.draw(LEFT, TOP)

    def _refresh_archetypes(self) -> None:
        content, text = self._context.content, self._text
        levels = {a.id: a.level for a in self.character.aspects()}
        grouped: dict[str, list[AspectRow]] = {}
        for aspect in sorted(content.aspects.values(), key=lambda a: text(a.name_key)):
            level = levels.get(aspect.id)
            row = AspectRow(aspect.id, text(aspect.name_key), level, chosen=level is not None)
            grouped.setdefault(aspect.archetype, []).append(row)
        self._archetypes.set(
            [ArchetypeView(text(f"archetype.{a}.name"), rows) for a, rows in grouped.items()]
        )

    def _draw_archetypes(self) -> None:
        self._archetypes.draw()
        focused = self._archetypes.focused
        if focused is not None:
            aspect = self._context.content.aspects[focused.key]
            self._aspect_about.set(self._text(aspect.text_key))
            self._aspect_about.draw(980, TOP)
        self._archetypes_help.draw(980, BOTTOM - self._archetypes_help.size[1])

    def _draw_notes(self) -> None:
        self._notes.draw(LEFT, TOP)

    # Apoio.

    def _set(self, index: int, character: Character) -> None:
        state = self._context.state
        party = (*state.party[:index], character, *state.party[index + 1 :])
        self._context.state = state.model_copy(update={"party": party})

    def _portrait_at(self, pos: tuple[int, int]) -> int | None:
        for index in range(len(self._context.state.party)):
            x = LEFT + index * (PORTRAIT + 24)
            if x <= pos[0] < x + PORTRAIT and 40 <= pos[1] < 40 + PORTRAIT:
                return index
        return None

    def _text(self, key: str, **values: object) -> str:
        text = self._context.text(key)
        return text.format(**values) if values else text
