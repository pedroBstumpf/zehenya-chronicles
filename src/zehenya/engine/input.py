"""Entrada: tecla e clique viram ações com nome (docs/04, "Controles padrão").

O resto do jogo só vê `Action("confirm")`, nunca `K_RETURN`; por isso trocar
uma tecla é mudar `data/config/input.json`.

As teclas vêm em seções: a do jogo e a do editor. A mesma tecla pode ter uma ação em
cada seção (W é `move_up` e `editor_wall`), e cada cena usa as ações que conhece.
Dentro de uma seção, uma tecla tem uma ação só.

**Digitar** (`typing`): enquanto um campo de texto tem o foco, as letras viram `TEXT`, com
o texto em `Action.text`, e as teclas não viram as ações de sempre (o "e" não confirma).
Só Enter, Esc e Backspace continuam: `confirm`, `cancel` e `TEXT_BACK`.
"""

from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass

import pygame

# O cursor se moveu. Não é tecla: serve para pôr o foco no que está sob o mouse.
POINT = "point"
# Um botão do mouse foi solto: termina um arraste.
RELEASE = "release"
# "ctrl+z": a ação só vale com Ctrl apertado, e Ctrl apertado só dispara essas.
CTRL = "ctrl+"
# Digitando: o texto escrito e o apagar.
TEXT = "text"
TEXT_BACK = "text_back"
_TYPING_KEYS = {
    pygame.K_RETURN: "confirm",
    pygame.K_KP_ENTER: "confirm",
    pygame.K_ESCAPE: "cancel",
    pygame.K_BACKSPACE: TEXT_BACK,
}

_MOUSE_BUTTONS = {"left": 1, "middle": 2, "right": 3}
# A roda não é botão: vira um evento próprio, para cima ou para baixo.
_WHEEL = ("wheel_up", "wheel_down")


@dataclass(frozen=True)
class Action:
    """Uma intenção do jogador. `pos` é o ponto do mouse na tela lógica, se houver;
    `text`, o que se digitou, em `TEXT`."""

    name: str
    pos: tuple[int, int] | None = None
    text: str = ""


@dataclass(frozen=True)
class Bindings:
    """Uma seção do `input.json`: ação → teclas, e ação → botão ou roda do mouse."""

    keys: Mapping[str, Sequence[str]]
    mouse: Mapping[str, str] | None = None


class _Section:
    def __init__(self, bindings: Bindings) -> None:
        self.keys: dict[int, str] = {}
        self.ctrl_keys: dict[int, str] = {}
        for action, names in bindings.keys.items():
            for name in names:
                ctrl = name.startswith(CTRL)
                table = self.ctrl_keys if ctrl else self.keys
                code = pygame.key.key_code(name.removeprefix(CTRL))  # ValueError se não existe
                if code in table:
                    raise ValueError(f"tecla '{name}' usada em '{table[code]}' e '{action}'")
                table[code] = action
        mouse = bindings.mouse or {}
        self.buttons = {
            _MOUSE_BUTTONS[button]: action
            for action, button in mouse.items()
            if button not in _WHEEL
        }
        self.wheel = {button: action for action, button in mouse.items() if button in _WHEEL}


class InputMap:
    def __init__(
        self,
        keys: Mapping[str, Sequence[str]],
        mouse: Mapping[str, str] | None = None,
        extra: Sequence[Bindings] = (),
    ) -> None:
        """`keys`: ação → nomes de tecla do Pygame ("return", "page up", "ctrl+z").

        `mouse`: ação → botão ("left", "middle", "right") ou roda ("wheel_up", "wheel_down").
        `extra`: outras seções, como a do editor.
        """
        self._sections = [_Section(Bindings(keys, mouse)), *(_Section(b) for b in extra)]
        self._down: set[int] = set()
        self._typing = False

    @property
    def typing(self) -> bool:
        return self._typing

    def set_typing(self, on: bool) -> None:
        """Liga ou desliga a digitação, quando um campo de texto ganha ou perde o foco."""
        self._typing = on
        if on:
            pygame.key.start_text_input()
        else:
            pygame.key.stop_text_input()

    def held(self, action: str) -> bool:
        """Se alguma tecla da ação está apertada agora, como para a câmera andar."""
        return any(s.keys.get(code) == action for s in self._sections for code in self._down)

    def translate(self, event: pygame.event.Event) -> list[Action]:
        """As ações que o evento representa, uma por seção; vazia se ele não importa."""
        if event.type == pygame.TEXTINPUT:
            return [Action(TEXT, text=event.text)] if self._typing else []
        if event.type == pygame.KEYDOWN and self._typing:
            name = _TYPING_KEYS.get(event.key)
            return [Action(name)] if name else []
        if event.type == pygame.KEYDOWN:
            self._down.add(event.key)
            ctrl = bool(getattr(event, "mod", 0) & pygame.KMOD_CTRL)
            return self._each(lambda s: (s.ctrl_keys if ctrl else s.keys).get(event.key))
        if event.type == pygame.KEYUP:
            self._down.discard(event.key)
            return []
        if event.type == pygame.MOUSEWHEEL and event.y:
            button = "wheel_up" if event.y > 0 else "wheel_down"
            return self._each(lambda s: s.wheel.get(button))
        if event.type == pygame.MOUSEBUTTONDOWN:
            pos = _point(event.pos)
            return self._each(lambda s: s.buttons.get(event.button), pos)
        if event.type == pygame.MOUSEBUTTONUP:
            return [Action(RELEASE, _point(event.pos))]
        if event.type == pygame.MOUSEMOTION:
            return [Action(POINT, _point(event.pos))]
        return []

    def _each(
        self, lookup: Callable[[_Section], str | None], pos: tuple[int, int] | None = None
    ) -> list[Action]:
        names = [lookup(section) for section in self._sections]
        return [Action(name, pos) for name in dict.fromkeys(names) if name]


def _point(pos: tuple[float, float]) -> tuple[int, int]:
    return int(pos[0]), int(pos[1])
