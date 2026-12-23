"""Pausa: o menu que o Esc abre na exploração, por cima do mapa.

Voltar ao jogo, salvar, carregar, ver as teclas ou sair para o título. Sair salva no
automático antes; se não der para salvar, pergunta se sai mesmo assim. As teclas da
exploração e do combate só aparecem aqui: a tela do jogo fica livre.
"""

from zehenya.engine.canvas import Area, Canvas
from zehenya.engine.input import Action
from zehenya.presentation.context import GameContext
from zehenya.ui.confirm_dialog import ConfirmDialog
from zehenya.ui.label import Label
from zehenya.ui.menu_list import MenuItem, MenuList
from zehenya.ui.panel import Panel

OPTIONS = ("resume", "save", "load", "keys", "title")
PADDING = 48
# As colunas da página de teclas: o título e a lista de cada uma.
KEY_COLUMNS = ("exploration", "combat")
KEY_COLUMN_WIDTH = 760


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
        self._keys_open = False
        self._key_title = Label(theme, context.text("keys.title"), role="heading", color="gold_300")
        self._key_columns = [
            (
                Label(theme, context.text(f"keys.{name}"), role="ui", color="gold_300"),
                Label(
                    theme,
                    context.text(f"keys.{name}_list"),
                    role="reading",
                    color="parchment_50",
                    wrap_width=KEY_COLUMN_WIDTH,
                ),
            )
            for name in KEY_COLUMNS
        ]
        self._key_hint = Label(
            theme, context.text("keys.back"), role="reading", color="parchment_400"
        )

    def handle(self, action: Action) -> None:
        scenes = self._context.scenes
        if self._confirm is not None:
            answer = self._confirm.handle(action)
            if answer is not None:
                self._confirm = None
            if answer:
                scenes.reset("title")
            return
        if self._keys_open:
            if action.name in ("cancel", "confirm"):
                self._keys_open = False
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
            case "keys":
                self._keys_open = True
            case "title":
                if self._context.autosave():
                    scenes.reset("title")
                else:
                    self._confirm = self._ask(self._context.text("pause.title_unsaved"))

    def update(self, dt: float) -> None:
        pass

    def draw(self, canvas: Canvas) -> None:
        if self._keys_open:
            self._draw_keys(canvas)
            return
        self._panel.draw(canvas, self.area)
        self._menu.draw()
        if self._confirm is not None:
            self._confirm.draw()

    def _draw_keys(self, canvas: Canvas) -> None:
        """A página de teclas: uma coluna para a exploração e outra para o combate."""
        title, hint, columns = self._key_title, self._key_hint, self._key_columns
        gap = PADDING
        body = max(head.size[1] + gap / 2 + lines.size[1] for head, lines in columns)
        width = len(columns) * KEY_COLUMN_WIDTH + (len(columns) - 1) * gap + 2 * PADDING
        height = title.size[1] + gap + body + gap + hint.size[1] + 2 * PADDING
        screen_w, screen_h = canvas.size
        x, y = (screen_w - width) / 2, (screen_h - height) / 2
        self._panel.draw(canvas, (x, y, width, height))
        top = y + PADDING
        title.draw(x + (width - title.size[0]) / 2, top)
        top += title.size[1] + gap
        for index, (head, lines) in enumerate(columns):
            left = x + PADDING + index * (KEY_COLUMN_WIDTH + gap)
            head.draw(left, top)
            lines.draw(left, top + head.size[1] + gap / 2)
        hint.draw(x + (width - hint.size[0]) / 2, top + body + gap)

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
