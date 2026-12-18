"""Saves: a lista dos espaços, para salvar ou carregar (docs/07, "Saves").

Cada linha diz o espaço, o andar onde o grupo estava, o tempo de jogo e a data.
Para **salvar**, só os espaços manuais; gravar por cima pede confirmação. Para
**carregar**, também o automático. Vazio, de versão mais nova ou de um mapa que não
existe mais aparece apagado, com o motivo. Um save ilegível oferece a cópia anterior.
Carregar no meio do jogo (`in_game`) pergunta antes, porque o que não foi salvo se perde.
"""

from typing import Literal

from zehenya.content.saves import AUTO, SaveFile, Slot
from zehenya.engine.canvas import Area, Canvas
from zehenya.engine.input import Action
from zehenya.presentation.context import GameContext
from zehenya.ui.confirm_dialog import ConfirmDialog
from zehenya.ui.label import Label
from zehenya.ui.menu_list import MenuItem, MenuList
from zehenya.ui.panel import Panel

Mode = Literal["save", "load"]
PADDING = 48
GAP = 16


class SavesScene:
    def __init__(self, context: GameContext, mode: Mode, in_game: bool = False) -> None:
        self._context = context
        self._mode = mode
        self._in_game = in_game
        theme = context.theme
        layout = context.content.document("ui/menus")
        frame = layout["panel"]
        self._panel = Panel(theme.assets.image(frame["image"]), frame["slice"], frame["border"])
        self._layout = layout
        self._title = Label(theme, context.text(f"saves.title_{mode}"), color="gold_400")
        self._message = Label(theme, "", role="reading", color="gold_300")
        self._confirm: ConfirmDialog | None = None
        self._pending: tuple[str, SaveFile | None] | None = None
        self._slots: dict[str, Slot] = {}
        self._menu = self._build()

    def handle(self, action: Action) -> None:
        if self._confirm is not None:
            self._answer(self._confirm.handle(action))
            return
        if action.name == "cancel":
            self._context.scenes.pop()
            return
        key = self._menu.handle(action)
        if key is not None:
            self._choose(self._slots[key])

    def update(self, dt: float) -> None:
        pass

    def draw(self, canvas: Canvas) -> None:
        x, y, _, h = self.area
        self._panel.draw(canvas, self.area)
        self._title.draw(x + PADDING, y + PADDING)
        self._menu.draw()
        self._message.draw(x + PADDING, y + h - PADDING - self._message.size[1])
        if self._confirm is not None:
            self._confirm.draw()

    # Escolher.

    def _choose(self, slot: Slot) -> None:
        text = self._context.text
        if self._mode == "save":
            if slot.save is not None or slot.problem is not None:
                self._ask(text("saves.overwrite"), slot.id, None)
            else:
                self._write(slot.id)
        elif slot.save is None and slot.backup is not None:
            self._ask(text("saves.use_backup"), slot.id, slot.backup)
        elif slot.save is not None and self._in_game:
            self._ask(text("saves.load_confirm"), slot.id, slot.save)
        elif slot.save is not None:
            self._context.load(slot.save)

    def _ask(self, question: str, slot: str, save: SaveFile | None) -> None:
        text = self._context.text
        self._pending = (slot, save)
        self._confirm = ConfirmDialog(
            self._context.theme,
            self._panel,
            question,
            yes=text("confirm.yes"),
            no=text("confirm.no"),
            width=self._layout["confirm_width"],
            line_height=self._layout["line_height"],
        )

    def _answer(self, answer: bool | None) -> None:
        if answer is None or self._pending is None:
            return
        (slot, save), self._pending, self._confirm = self._pending, None, None
        if not answer:
            return
        if self._mode == "save":
            self._write(slot)
        elif save is not None:
            self._context.load(save)

    def _write(self, slot: str) -> None:
        text = self._context.text
        focus = self._menu.focus
        try:
            self._context.save(slot)
        except OSError as error:
            self._message.set(text("saves.write_failed").format(error=error.strerror or error))
            return
        self._message.set(text("saves.saved"))
        self._menu = self._build()
        self._menu.focus = focus

    # Montar a lista.

    def _build(self) -> MenuList:
        saves = self._context.saves
        shown = [s for s in saves.slot_ids if self._mode == "load" or s != AUTO]
        self._slots = {slot: saves.slot(slot) for slot in shown}
        items = [self._item(slot) for slot in self._slots.values()]
        theme, layout = self._context.theme, self._layout
        width, line_height = layout["saves_width"], layout["line_height"]
        title_h = self._title.size[1] + GAP
        # Opções, a linha do motivo e a da mensagem.
        height = 2 * PADDING + title_h + (len(items) + 2) * line_height
        screen_w, screen_h = theme.canvas.size
        x, y = (screen_w - width) / 2, (screen_h - height) / 2
        self.area: Area = (x, y, width, height)
        return MenuList(
            theme,
            items,
            x=x + PADDING,
            y=y + PADDING + title_h,
            width=width - 2 * PADDING,
            line_height=line_height,
        )

    def _item(self, slot: Slot) -> MenuItem:
        text, context = self._context.text, self._context
        if slot.id == AUTO:
            name = text("saves.slot.auto")
        else:
            name = text("saves.slot").format(number=slot.id.removeprefix("slot_"))
        if slot.save is not None:
            line = text("saves.line").format(
                slot=name,
                place=self._place(slot.save),
                time=self._time(slot.save.play_seconds),
                date=slot.save.saved_at.astimezone().strftime(text("saves.date")),
            )
        elif slot.problem is not None:
            line = text("saves.line_problem").format(slot=name)
        else:
            line = text("saves.line_empty").format(slot=name)
        if self._mode == "save":
            return MenuItem(slot.id, line)
        reason = None
        readable = slot.save or slot.backup
        if slot.problem == "save_newer":
            reason = text("saves.newer")
        elif slot.problem is not None and slot.backup is None:
            reason = text("saves.corrupted")
        elif slot.problem is None and slot.save is None:
            reason = text("saves.empty")
        elif readable is not None and not context.playable(readable):
            reason = text("saves.unknown_map")
        return MenuItem(slot.id, line, reason)

    def _place(self, save: SaveFile) -> str:
        """O nome do andar onde o líder estava, como "Ponte"."""
        location = save.state.location
        game_map = None if location is None else self._context.content.maps.get(location.map)
        if location is None or game_map is None:
            return "?"
        leader = next((s for s in location.members if s.id == location.leader), None)
        if leader is None:
            return "?"
        floors = game_map.floors
        return self._context.text(floors[min(leader.place.floor, len(floors) - 1)].name_key)

    def _time(self, seconds: float) -> str:
        hours, minutes = divmod(int(seconds // 60), 60)
        if hours:
            return self._context.text("saves.hours").format(hours=hours, minutes=minutes)
        return self._context.text("saves.minutes").format(minutes=minutes)
