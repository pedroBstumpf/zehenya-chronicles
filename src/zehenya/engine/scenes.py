"""Pilha de cenas (docs/04): `push` abre por cima, `pop` volta, `replace` troca o topo
e `reset` troca a pilha inteira, como ao carregar um save ou voltar ao título.

As cenas são pedidas pelo nome, com argumentos se for o caso: o editor pede
`push("exploration", mapa)` para testar o mapa da memória. Quem sabe criar cada uma
é o `app`, que as registra; assim nenhuma cena importa outra.
"""

from collections.abc import Callable
from typing import Any, Protocol

from zehenya.engine.canvas import Canvas
from zehenya.engine.input import Action


class Scene(Protocol):
    def handle(self, action: Action) -> None:
        """Reage a uma ação do jogador. Só a cena do topo recebe."""

    def update(self, dt: float) -> None:
        """Avança `dt` segundos. Só a cena do topo avança."""

    def draw(self, canvas: Canvas) -> None:
        """Desenha. Todas as cenas da pilha desenham, de baixo para cima."""


class SceneManager:
    def __init__(self) -> None:
        self._factories: dict[str, Callable[..., Scene]] = {}
        self._stack: list[Scene] = []
        self._running = True

    def register(self, name: str, factory: Callable[..., Scene]) -> None:
        self._factories[name] = factory

    @property
    def running(self) -> bool:
        return self._running and bool(self._stack)

    @property
    def top(self) -> Scene:
        return self._stack[-1]

    def push(self, name: str, *args: Any) -> None:  # noqa: ANN401  (cada cena pede os seus)
        self._stack.append(self._factories[name](*args))

    def pop(self) -> None:
        self._stack.pop()

    def replace(self, name: str, *args: Any) -> None:  # noqa: ANN401
        scene = self._factories[name](*args)
        self._stack[-1:] = [scene]

    def reset(self, name: str, *args: Any) -> None:  # noqa: ANN401
        """Esvazia a pilha e abre `name`. A cena nova nasce antes: se falhar, nada muda."""
        scene = self._factories[name](*args)
        self._stack = [scene]

    def quit(self) -> None:
        """Pede o fim do jogo; o laço termina no fim do quadro."""
        self._running = False

    def handle(self, action: Action) -> None:
        if self._stack:
            self.top.handle(action)

    def update(self, dt: float) -> None:
        if self._stack:
            self.top.update(dt)

    def draw(self, canvas: Canvas) -> None:
        for scene in list(self._stack):
            scene.draw(canvas)
