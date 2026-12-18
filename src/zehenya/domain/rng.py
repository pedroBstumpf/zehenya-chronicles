"""Toda a sorte do jogo sai daqui, com semente (docs/02, princípio 5)."""

# O único lugar que usa `random`: o resto do jogo recebe um Rng.
import random  # noqa: TID251
from collections.abc import Sequence
from typing import Any

# O que o gerador guarda: versão, 625 números e um valor da curva normal (ou None).
RngState = tuple[int, tuple[int, ...], float | None]


class Rng:
    """Gerador de dados com semente: a mesma semente repete as mesmas rolagens."""

    def __init__(self, seed: int) -> None:
        # Sorte de jogo, não de segurança: o gerador comum basta.
        self._random = random.Random(seed)  # noqa: S311

    def roll(self, count: int, sides: int) -> tuple[int, ...]:
        """Rola `count` dados de `sides` faces, cada um de 1 a `sides`."""
        return tuple(self._random.randint(1, sides) for _ in range(count))

    def state(self) -> RngState:
        """Onde o gerador está, para o save: recarregar não muda a sorte (decisões)."""
        version, numbers, gauss = self._random.getstate()
        return version, tuple(numbers), gauss

    @classmethod
    def from_state(cls, state: Sequence[Any]) -> "Rng":
        """Continua de onde `state` parou. Aceita listas, como voltam do JSON."""
        version, numbers, gauss = state
        rng = cls(0)
        rng._random.setstate((version, tuple(numbers), gauss))
        return rng
