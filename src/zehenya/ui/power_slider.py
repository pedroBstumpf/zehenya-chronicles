"""PowerSlider: quanto Poder pôr na magia, escolhido antes de rolar (docs/04; docs/06 §14).

Esquerda e direita (ou A e D) mudam o valor, de 1 ao teto; um clique no trilho também.
A legenda, com a Mana gasta e o Espírito que sobra, vem pronta de quem usa.
"""

from zehenya.engine.canvas import Area
from zehenya.engine.input import Action
from zehenya.ui.label import Label
from zehenya.ui.theme import Theme

KNOB = 18


class PowerSlider:
    def __init__(self, theme: Theme, area: Area) -> None:
        """`area`: o trilho. Pode mudar de lugar entre um desenho e outro."""
        self._theme = theme
        self.area = area
        self._caption = Label(theme, "", role="measure", color="parchment_50")
        self.value = 1
        self.maximum = 1

    def set(self, value: int, maximum: int) -> None:
        self.maximum = max(maximum, 1)
        self.value = min(max(value, 1), self.maximum)

    def handle(self, action: Action) -> bool:
        """Muda o valor. True se mudou."""
        before = self.value
        if action.name == "move_left":
            self.value = max(self.value - 1, 1)
        elif action.name == "move_right":
            self.value = min(self.value + 1, self.maximum)
        elif action.name == "confirm" and action.pos is not None:
            x, y, w, h = self.area
            if x <= action.pos[0] < x + w and y - KNOB <= action.pos[1] < y + h + KNOB:
                share = (action.pos[0] - x) / w
                self.value = min(max(round(share * self.maximum + 0.5), 1), self.maximum)
        return self.value != before

    def draw(self, caption: str) -> None:
        canvas, theme = self._theme.canvas, self._theme
        x, y, w, h = self.area
        canvas.fill_rect(self.area, theme.color("leather_700"))
        share = self.value / self.maximum
        canvas.fill_rect((x, y, w * share, h), theme.color("ink"))
        knob = (x + w * share - KNOB / 2, y - KNOB / 2, KNOB, h + KNOB)
        canvas.fill_rect(knob, theme.color("gold_300"))
        self._caption.set(caption)
        self._caption.draw(x, y + h + KNOB)
