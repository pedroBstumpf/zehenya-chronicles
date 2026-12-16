"""Entrada: tecla e clique viram ações com nome (docs/04, "Controles padrão").

O resto do jogo só vê `Action("confirm")`, nunca `K_RETURN`; por isso trocar
uma tecla é mudar `data/config/input.json`.
"""

from collections.abc import Mapping, Sequence
from dataclasses import dataclass

import pygame

# O cursor se moveu. Não é tecla: serve para pôr o foco no que está sob o mouse.
POINT = "point"

_MOUSE_BUTTONS = {"left": 1, "middle": 2, "right": 3}


@dataclass(frozen=True)
class Action:
    """Uma intenção do jogador. `pos` é o ponto do mouse na tela lógica, se houver."""

    name: str
    pos: tuple[int, int] | None = None


class InputMap:
    def __init__(
        self, keys: Mapping[str, Sequence[str]], mouse: Mapping[str, str] | None = None
    ) -> None:
        """`keys`: ação → nomes de tecla do Pygame ("return", "page up"). `mouse`: ação → botão."""
        self._keys: dict[int, str] = {}
        for action, names in keys.items():
            for name in names:
                code = pygame.key.key_code(name)  # ValueError se o nome não existe
                if code in self._keys:
                    raise ValueError(f"tecla '{name}' usada em '{self._keys[code]}' e '{action}'")
                self._keys[code] = action
        self._buttons = {_MOUSE_BUTTONS[button]: action for action, button in (mouse or {}).items()}

    def translate(self, event: pygame.event.Event) -> Action | None:
        """A ação que o evento representa, ou None se ele não importa ao jogo."""
        if event.type == pygame.KEYDOWN:
            name = self._keys.get(event.key)
            return Action(name) if name else None
        if event.type == pygame.MOUSEBUTTONDOWN:
            name = self._buttons.get(event.button)
            return Action(name, _point(event.pos)) if name else None
        if event.type == pygame.MOUSEMOTION:
            return Action(POINT, _point(event.pos))
        return None


def _point(pos: tuple[float, float]) -> tuple[int, int]:
    return int(pos[0]), int(pos[1])
