"""AnimatedImage: os quadros de um WebP animado, tocados pelo tempo (docs/04).

Uma imagem parada é uma animação de um quadro só. Por isso o código trata as duas
igual, e uma fogueira parada pode ganhar animação depois sem mudar nada (docs/05).
"""

import bisect
import itertools
from collections.abc import Sequence

from zehenya.engine.canvas import Image


class AnimatedImage:
    def __init__(self, frames: Sequence[tuple[Image, float]]) -> None:
        """`frames`: cada quadro e quanto tempo fica na tela, em segundos."""
        self.set_frames(frames)

    def set_frames(self, frames: Sequence[tuple[Image, float]]) -> None:
        """Troca os quadros sem trocar o objeto, como no `--watch-assets`."""
        if not frames:
            raise ValueError("animação sem quadros")
        self._images = [image for image, _ in frames]
        # Onde cada quadro termina, somando as durações: acha-se o quadro por busca binária.
        self._ends = list(itertools.accumulate(max(0.0, seconds) for _, seconds in frames))

    @property
    def size(self) -> tuple[int, int]:
        return self._images[0].size

    @property
    def duration(self) -> float:
        """Uma volta inteira, em segundos. Zero: imagem parada."""
        return self._ends[-1]

    def at(self, seconds: float) -> Image:
        """O quadro que aparece `seconds` depois do começo. A animação se repete."""
        if self.duration <= 0:
            return self._images[0]
        index = bisect.bisect_right(self._ends, seconds % self.duration)
        return self._images[min(index, len(self._images) - 1)]
