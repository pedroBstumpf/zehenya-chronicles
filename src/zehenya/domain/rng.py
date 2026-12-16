"""Toda a sorte do jogo sai daqui, com semente (docs/02, princípio 5)."""

# O único lugar que usa `random`: o resto do jogo recebe um Rng.
import random  # noqa: TID251


class Rng:
    """Gerador de dados com semente: a mesma semente repete as mesmas rolagens."""

    def __init__(self, seed: int) -> None:
        # Sorte de jogo, não de segurança: o gerador comum basta.
        self._random = random.Random(seed)  # noqa: S311

    def roll(self, count: int, sides: int) -> tuple[int, ...]:
        """Rola `count` dados de `sides` faces, cada um de 1 a `sides`."""
        return tuple(self._random.randint(1, sides) for _ in range(count))
