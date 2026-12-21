"""QuickBar: as duas mãos nas pontas e os seis espaços de uso rápido no meio (docs/04,
"Mãos e barra rápida").

Recebe os espaços prontos: a tecla (Z, X, 1 a 6), a imagem do item, a legenda que diz o
que ele faz agora (na Reação, o que se recebe) e o motivo de estar apagado. A legenda vai
em cima do espaço e pode passar da largura dele. `hit` diz que espaço está sob o cursor;
as teclas ficam com quem usa.
"""

from collections.abc import Sequence
from dataclasses import dataclass

from zehenya.engine.canvas import Area, Image
from zehenya.ui.label import Label
from zehenya.ui.panel import Panel
from zehenya.ui.theme import Theme

LEFT, RIGHT = "left", "right"
BAR = tuple(str(n) for n in range(6))
ORDER = (LEFT, *BAR, RIGHT)
PADDING = 16
GAP = 12
FRAME = 3


@dataclass(frozen=True)
class Slot:
    """Um espaço. `key`: `left`, `right` ou `0` a `5`. `marked`: moldura de ouro, como a
    mão aberta ou a Reação sugerida. `faded`: a outra mão da arma de duas mãos. `note`: o
    número no canto, como os usos do Kit."""

    key: str
    keycap: str
    icon: Image | None = None
    caption: str = ""
    note: str = ""
    unavailable: str | None = None
    marked: bool = False
    faded: bool = False


class QuickBar:
    def __init__(
        self, theme: Theme, panel: Panel, *, bottom: float, hand: float, cell: float
    ) -> None:
        """`bottom`: onde a barra acaba, de baixo; `hand` e `cell`: o lado das mãos e dos
        espaços do meio, em pixels lógicos. A barra fica no meio da largura da tela."""
        self._theme = theme
        self._panel = panel
        self._hand, self._cell = hand, cell
        width = 2 * hand + len(BAR) * cell + (len(ORDER) - 1) * GAP + 2 * PADDING
        height = hand + 2 * PADDING
        self.area: Area = ((theme.canvas.size[0] - width) / 2, bottom - height, width, height)
        self._slots: dict[str, Slot] = {}
        self._labels: dict[str, tuple[Label, Label, Label]] = {
            key: (
                Label(theme, "", role="measure", color="parchment_400"),
                Label(theme, "", role="measure", color="parchment_200"),
                Label(theme, "", role="measure", color="parchment_50"),
            )
            for key in ORDER
        }

    def set(self, slots: Sequence[Slot]) -> None:
        self._slots = {slot.key: slot for slot in slots}

    def slot(self, key: str) -> Slot | None:
        return self._slots.get(key)

    def slot_rect(self, key: str) -> Area:
        x, y, _, _ = self.area
        x += PADDING
        bottom = y + PADDING + self._hand
        for each in ORDER:
            side = self._hand if each in (LEFT, RIGHT) else self._cell
            if each == key:
                return x, bottom - side, side, side
            x += side + GAP
        raise KeyError(key)

    def hit(self, pos: tuple[int, int]) -> str | None:
        """O espaço sob o cursor, ou None."""
        for key in ORDER:
            x, y, w, h = self.slot_rect(key)
            if x <= pos[0] < x + w and y <= pos[1] < y + h:
                return key
        return None

    def draw(self) -> None:
        theme, canvas = self._theme, self._theme.canvas
        self._panel.draw(canvas, self.area)
        for key in ORDER:
            slot = self._slots.get(key)
            if slot is None:
                continue
            x, y, w, h = self.slot_rect(key)
            canvas.fill_rect((x, y, w, h), theme.color("leather_800"))
            if slot.icon is not None:
                gray = slot.faded or slot.unavailable is not None
                tint = theme.color("leather_600") if gray else (255, 255, 255)
                inset = w * 0.14
                canvas.draw(
                    slot.icon, (x + inset, y + inset, w - 2 * inset, h - 2 * inset), tint=tint
                )
            frame = "gold_400" if slot.marked else "leather_600"
            canvas.lines(_corners(x, y, w, h), theme.color(frame), width=FRAME, closed=True)
            keycap, note, caption = self._labels[key]
            keycap.set(slot.keycap)
            keycap.draw(x + 6, y + 4)
            if slot.note:
                note.set(slot.note)
                note.draw(x + w - note.size[0] - 6, y + h - note.size[1] - 4)
            text = slot.unavailable or slot.caption
            if text:
                color = (
                    "parchment_400" if slot.unavailable else "gold_300" if slot.marked else "text"
                )
                caption.set(text, color)
                width, height = caption.size
                left = min(max(x + (w - width) / 2, 0), canvas.size[0] - width)
                caption.draw(left, y - height - 6)


def _corners(x: float, y: float, w: float, h: float) -> list[tuple[float, float]]:
    return [(x, y), (x + w, y), (x + w, y + h), (x, y + h)]
