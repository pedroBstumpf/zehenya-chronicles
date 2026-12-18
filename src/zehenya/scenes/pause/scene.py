"""Pausa: o menu que o Esc abre na exploração, por cima do mapa.

Voltar ao jogo, salvar, carregar ou sair para o título. Sair salva no automático
antes; se não der para salvar, pergunta se sai mesmo assim.
"""

from zehenya.engine.canvas import Area, Canvas
from zehenya.engine.input import Action
from zehenya.presentation.context import GameContext
from zehenya.ui.confirm_dialog import ConfirmDialog
from zehenya.ui.menu_list import MenuItem, MenuList
from zehenya.ui.panel import Panel

OPTIONS = ("resume", "save", "load", "title")
PADDING = 48


class PauseScene:
    def __init__(self, context: GameContext) -> None:
        self._context = context
        theme = context.theme
        layout = context.content.document("ui/menus")
        frame = layout["panel"]
        self._panel = Panel(theme.assets.image(frame["image"]), frame["slice"], frame["border"])
        self._layout = layout
        items = [MenuItem(key, context.text(f"pause.{key}")) for key in OPTIONS]
        width, line_height = layout["width"], layout["line_height"]
        height = len(items) * line_height + 2 * PADDING
        screen_w, screen_h = theme.canvas.size
        x, y = (screen_w - width) / 2, (screen_h - height) / 2
        self.area: Area = (x, y, width, height)
        self._menu = MenuList(
            theme,
            items,
            x=x + PADDING,
            y=y + PADDING,
            width=width - 2 * PADDING,
            line_height=line_height,
        )
        self._confirm: ConfirmDialog | None = None

    def handle(self, action: Action) -> None:
        scenes = self._context.scenes
        if self._confirm is not None:
            answer = self._confirm.handle(action)
            if answer is not None:
                self._confirm = None
            if answer:
                scenes.reset("title")
            return
        if action.name == "cancel":
            scenes.pop()
            return
        match self._menu.handle(action):
            case "resume":
                scenes.pop()
            case "save":
                scenes.push("saves", "save")
            case "load":
                scenes.push("saves", "load", True)
            case "title":
                if self._context.autosave():
                    scenes.reset("title")
                else:
                    self._confirm = self._ask(self._context.text("pause.title_unsaved"))

    def update(self, dt: float) -> None:
        pass

    def draw(self, canvas: Canvas) -> None:
        self._panel.draw(canvas, self.area)
        self._menu.draw()
        if self._confirm is not None:
            self._confirm.draw()

    def _ask(self, question: str) -> ConfirmDialog:
        text = self._context.text
        return ConfirmDialog(
            self._context.theme,
            self._panel,
            question,
            yes=text("confirm.yes"),
            no=text("confirm.no"),
            width=self._layout["confirm_width"],
            line_height=self._layout["line_height"],
        )
