"""Criação de personagem (docs/06 §12; docs/04): o Novo jogo abre aqui.

Passos em abas, que PgUp e PgDn trocam: Cartão, Histórico, Temas, Defeitos, Habilidades,
Magia, Mochila e Resumo. Ctrl+R sorteia uma ficha inteira; se o jogador já mexeu nela,
pergunta antes. No Resumo aparece o que falta
(`domain/creation.missing`); com nada faltando, Começar abre o jogo com o grupo criado.
Dá para criar um companheiro depois do protagonista (`rules.companions`); os dois
começam com Laço entre si. Esc pergunta se abandona e volta ao título.

Enquanto um campo de texto está sendo escrito, todas as teclas vão para ele, e o
`InputMap` fica no modo de digitar.
"""

from collections.abc import Callable

from zehenya.content.loader import creation_book
from zehenya.domain.creation import Draft, build, finish, missing, new_draft, random_draft
from zehenya.engine.canvas import Canvas
from zehenya.engine.input import Action
from zehenya.presentation.context import GameContext
from zehenya.scenes.character_creation.steps import (
    BOTTOM,
    LEFT,
    RIGHT,
    TOP,
    points_text,
    steps,
)
from zehenya.ui.confirm_dialog import ConfirmDialog
from zehenya.ui.label import Label
from zehenya.ui.level_diamond import LevelDiamond
from zehenya.ui.menu_list import MenuItem, MenuList
from zehenya.ui.panel import Panel
from zehenya.ui.tab_bar import TabBar
from zehenya.ui.text_field import TextField
from zehenya.ui.theme_card import ThemeCard, ThemeView, TraitView

HERO = "hero"


class CharacterCreationScene:
    def __init__(self, context: GameContext) -> None:
        self.context = context
        self.book = creation_book(context.content)
        theme = context.theme
        layout = context.content.document("ui/sheet")
        frame = layout["panel"]
        self.panel = Panel(theme.assets.image(frame["image"]), frame["slice"], frame["border"])
        mark = layout["diamond"]
        self.diamond = LevelDiamond(theme, theme.assets.image(mark["image"]), mark["size"])
        self.line: float = layout["line"]
        self._background = theme.assets.image(layout["background"])
        portraits = self.book.rules.portraits
        self.drafts = [new_draft(HERO, portraits[0], self.book.rules)]
        # Cada ficha como nasceu ou saiu do último sorteio: diferente, o jogador mexeu.
        self._settled = list(self.drafts)
        self.current = 0
        self._editing: tuple[TextField, Callable[[str], None]] | None = None
        # A pergunta aberta e o que o "sim" faz.
        self._confirm: tuple[ConfirmDialog, Callable[[], None]] | None = None
        self._steps = steps(self)
        names = [self.text(f"creation.step.{key}") for key, _ in self._steps]
        names.append(self.text("creation.step.summary"))
        self._tabs = TabBar(theme, names, (LEFT, 110, RIGHT - LEFT, 64))
        self._title = Label(theme, "", role="heading", color="gold_300")
        self._points = Label(theme, "", role="ui", color="parchment_50")
        self._random = Label(theme, self.text("creation.random"), role="ui", color="gold_400")
        self._pages = Label(theme, self.text("creation.pages"), role="ui", color="parchment_400")
        self._summary = _Summary(self)
        self.refresh()

    # O que os passos usam (`steps.Shell`).

    @property
    def draft(self) -> Draft:
        return self.drafts[self.current]

    def change(self, draft: Draft) -> None:
        self.drafts[self.current] = draft
        self.refresh()

    def text(self, key: str, **values: object) -> str:
        text = self.context.text(key)
        return text.format(**values) if values else text

    def edit(self, field: TextField, done: Callable[[str], None]) -> None:
        field.start()
        self.context.inputs.set_typing(True)
        self._editing = (field, done)

    # A cena.

    @property
    def step(self) -> int:
        return self._tabs.active

    def refresh(self) -> None:
        for _, step in self._steps:
            step.refresh()
        self._summary.refresh()
        key = "creation.hero" if self.current == 0 else "creation.companion"
        self._title.set(self.text(key))
        self._points.set(points_text(self))

    def handle(self, action: Action) -> None:
        if self._editing is not None:
            self._type(action, *self._editing)
            return
        if self._confirm is not None:
            dialog, yes = self._confirm
            answer = dialog.handle(action)
            if answer is not None:
                self._confirm = None
            if answer:
                yes()
            return
        match action.name:
            case "cancel":
                self._confirm = (self._ask("creation.leave"), self.context.scenes.pop)
                return
            case "menu_prev" | "menu_next":
                step = -1 if action.name == "menu_prev" else 1
                self._tabs.active = (self.step + step) % (len(self._steps) + 1)
                return
            case "menu_random":
                self.randomize()
                return
            case "confirm" if action.pos is not None and self._hit_random(action.pos):
                self.randomize()
                return
        if self._tabs.handle(action) is not None:
            return
        if self.step < len(self._steps):
            self._steps[self.step][1].handle(action)
        else:
            self._summary.handle(action)

    def update(self, dt: float) -> None:
        pass

    def draw(self, canvas: Canvas) -> None:
        canvas.draw(self._background)
        self._title.draw(LEFT, 40)
        self._points.draw(RIGHT - self._points.size[0], 48)
        self._tabs.draw()
        if self.step < len(self._steps):
            self._steps[self.step][1].draw()
        else:
            self._summary.draw()
        self._random.draw(LEFT, BOTTOM + 50)
        self._pages.draw(RIGHT - self._pages.size[0], BOTTOM + 50)
        if self._confirm is not None:
            self._confirm[0].draw()

    # Ações.

    def randomize(self) -> None:
        """Ctrl+R: uma ficha inteira e válida no lugar do rascunho atual. Se o jogador
        mexeu nela, pergunta antes, para não perder o feito sem querer."""
        if self.draft != self._settled[self.current]:
            self._confirm = (self._ask("creation.random_confirm"), self._randomize)
            return
        self._randomize()

    def _randomize(self) -> None:
        names = self.context.content.document("config/names")["names"]
        rng = self.context.rng("creation")
        draft = random_draft(rng, self.book, self.draft.id, names)
        self._settled[self.current] = draft
        self.change(draft)

    def add_companion(self) -> None:
        portraits = self.book.rules.portraits
        free = [p for p in portraits if p != self.drafts[0].portrait]
        number = len(self.drafts)
        self.drafts.append(new_draft(f"companion_{number}", free[0], self.book.rules))
        self._settled.append(self.drafts[-1])
        self.current = number
        self._tabs.active = 0
        self._summary.menu.focus = 0
        self.refresh()

    def drop_companion(self) -> None:
        del self.drafts[1:]
        del self._settled[1:]
        self.current = 0
        self._summary.menu.focus = 0
        self.refresh()

    def start(self) -> None:
        """Monta o grupo e abre o jogo; as Pratas saem dos dados de cada um."""
        party, silver = finish(self.drafts, self.context.rng("creation"), self.book)
        self.context.new_game(party, silver)

    def complete(self) -> bool:
        return all(not missing(draft, self.book) for draft in self.drafts)

    def _type(self, action: Action, field: TextField, done: Callable[[str], None]) -> None:
        result = field.handle(action)
        if result is None:
            return
        self._editing = None
        self.context.inputs.set_typing(False)
        if result == "done":
            done(field.value)

    def _hit_random(self, pos: tuple[int, int]) -> bool:
        width, height = self._random.size
        return LEFT <= pos[0] < LEFT + width and BOTTOM + 50 <= pos[1] < BOTTOM + 50 + height

    def _ask(self, key: str) -> ConfirmDialog:
        menus = self.context.content.document("ui/menus")
        return ConfirmDialog(
            self.context.theme,
            self.panel,
            self.text(key),
            yes=self.text("confirm.yes"),
            no=self.text("confirm.no"),
            width=menus["confirm_width"],
            line_height=menus["line_height"],
        )


class _Summary:
    """O Resumo: a ficha como vai ficar, o que falta e os botões de começar."""

    def __init__(self, scene: CharacterCreationScene) -> None:
        self._scene = scene
        theme = scene.context.theme
        self._name = Label(theme, "", role="heading", color="gold_300")
        self._about = Label(theme, "", role="reading", color="parchment_200", wrap_width=560)
        self._missing = Label(theme, "", role="reading", color="parchment_200", wrap_width=840)
        self._items = Label(theme, "", role="reading", color="parchment_200", wrap_width=1700)
        rules = scene.book.rules
        self._cards = [
            ThemeCard(theme, scene.panel, scene.diamond, 560, scene.line - 6)
            for _ in range(rules.themes)
        ]
        self.menu = MenuList(theme, [], x=LEFT, y=790, width=900, line_height=48)

    def refresh(self) -> None:
        scene = self._scene
        draft, book, text = scene.draft, scene.book, scene.text
        self._name.set(draft.name or text("creation.name_hint"))
        backgrounds = ", ".join(text(book.backgrounds[p.id].name_key) for p in draft.backgrounds)
        self._about.set(f"{text(f'age.{draft.age}')}\n{backgrounds}")
        lacking = missing(draft, book)
        if lacking:
            lines = [text("creation.missing_title")]
            lines += [f"· {text(key, **values)}" for key, values in lacking]
            self._missing.set("\n".join(lines), "parchment_200")
        else:
            self._missing.set(text("creation.ready"), "moss")
        names = []
        if not lacking:
            names = [text(book.items[c.item].name_key) for c in build(draft, book).items]
        self._items.set(", ".join(names))
        unfinished = None if scene.complete() else text("creation.unfinished")
        options = [MenuItem("start", text("creation.start"), unfinished)]
        if len(scene.drafts) <= book.rules.companions and scene.current == len(scene.drafts) - 1:
            reason = text("creation.unfinished") if lacking else None
            options.append(MenuItem("companion", text("creation.add_companion"), reason))
        if scene.current > 0:
            options.append(MenuItem("drop", text("creation.drop_companion")))
        self.menu.set_items(options)

    def handle(self, action: Action) -> None:
        scene = self._scene
        match self.menu.handle(action):
            case "start":
                scene.start()
            case "companion":
                scene.add_companion()
            case "drop":
                scene.drop_companion()

    def draw(self) -> None:
        scene = self._scene
        theme = scene.context.theme
        draft, book, text = scene.draft, scene.book, scene.text
        theme.canvas.draw(theme.assets.image(draft.portrait), (LEFT, TOP, 200, 200))
        self._name.draw(LEFT + 230, TOP)
        self._about.draw(LEFT + 230, TOP + self._name.size[1] + 12)
        self._missing.draw(1000, TOP)
        for index, card in enumerate(self._cards):
            theme_draft = draft.themes[index]
            traits = [
                TraitView(text(book.aspects[a].name_key), draft.level(a), "aspect")
                for a in theme_draft.aspects
            ]
            if theme_draft.flaw:
                traits.append(
                    TraitView(
                        text(book.flaws[theme_draft.flaw].name_key),
                        book.rules.theme_flaw_level,
                        "flaw",
                    )
                )
            card.draw(LEFT + index * 590, 450, ThemeView(theme_draft.name, traits))
        self._items.draw(LEFT, 730)
        self.menu.draw()
