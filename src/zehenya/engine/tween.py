"""Tween: um valor que vai de um número a outro num tempo, com `dt` (docs/04).

Serve para tudo que anima por código: a cobertura que some, o token que cai, a investida
e o tremor do combate. A curva (`ease`) diz como o caminho é feito: igual do começo ao
fim, rápido no começo ou devagar no fim.
"""

from collections.abc import Callable

Ease = Callable[[float], float]


def linear(t: float) -> float:
    return t


def ease_in(t: float) -> float:
    """Começa devagar e acelera, como algo que cai."""
    return t * t


def ease_out(t: float) -> float:
    """Começa rápido e freia, como algo que pousa."""
    return 1 - (1 - t) * (1 - t)


class Tween:
    def __init__(self, start: float, end: float, duration: float, ease: Ease = linear) -> None:
        """De `start` a `end` em `duration` segundos. Duração 0 já começa no fim."""
        self._start = start
        self._end = end
        self._duration = duration
        self._ease = ease
        self._elapsed = 0.0

    @property
    def value(self) -> float:
        return self._start + (self._end - self._start) * self._ease(self.progress)

    @property
    def progress(self) -> float:
        """De 0 a 1, sem a curva."""
        return 1.0 if self._duration <= 0 else min(self._elapsed / self._duration, 1.0)

    @property
    def done(self) -> bool:
        return self.progress >= 1

    @property
    def end(self) -> float:
        return self._end

    def update(self, dt: float) -> float:
        self._elapsed += dt
        return self.value

    def retarget(self, end: float, duration: float) -> None:
        """Novo destino, saindo de onde está agora, sem salto."""
        self._start, self._end = self.value, end
        self._duration, self._elapsed = duration, 0.0
