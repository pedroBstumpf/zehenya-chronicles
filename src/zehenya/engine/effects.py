"""EffectPlayer: efeitos por tag, montados por dados (docs/04; docs/05, "Efeitos por tag").

Um efeito é uma imagem pedida por id, pintada numa cor, num ponto do mapa: cresce e
some no tempo dado. Com `toward`, vira um feixe esticado de um ponto a outro, como o
raio que salta. Imagem branca pintada pela cor: uma imagem serve a todos os elementos.

O tempo anda com `dt`, nunca por quadro. Quem escolhe que efeito tocar é o
`EventAnimator`, que lê os dados; aqui só se toca.
"""

import math
from dataclasses import dataclass

from zehenya.engine.assets import AssetStore
from zehenya.engine.camera import Point
from zehenya.engine.canvas import Color
from zehenya.engine.floors import Sprite
from zehenya.engine.tween import ease_out


@dataclass(frozen=True)
class EffectSpec:
    """`size`: lado em metros (no feixe, a largura); `grow`: quanto cresce até sumir."""

    image: str
    color: Color
    seconds: float
    size: float
    grow: float = 1.6


@dataclass
class _Playing:
    spec: EffectSpec
    floor: int
    at: Point
    toward: Point | None
    time: float = 0.0


class EffectPlayer:
    def __init__(self, assets: AssetStore) -> None:
        self._assets = assets
        self._playing: list[_Playing] = []

    @property
    def busy(self) -> bool:
        return bool(self._playing)

    def play(self, spec: EffectSpec, floor: int, at: Point, toward: Point | None = None) -> None:
        self._playing.append(_Playing(spec, floor, at, toward))

    def update(self, dt: float) -> None:
        for effect in self._playing:
            effect.time += dt
        self._playing = [e for e in self._playing if e.time < e.spec.seconds]

    def sprites(self, floor: int) -> list[Sprite]:
        """O que desenhar neste quadro sobre o andar `floor`."""
        found = []
        for effect in self._playing:
            if effect.floor != floor:
                continue
            spec = effect.spec
            t = min(effect.time / spec.seconds, 1.0)
            alpha = round(255 * (1 - ease_out(t)))
            image = self._assets.animation(spec.image).at(effect.time)
            if effect.toward is None:
                side = spec.size * (1 + (spec.grow - 1) * ease_out(t))
                found.append(Sprite(image, effect.at, (side, side), alpha=alpha, tint=spec.color))
                continue
            (ax, ay), (bx, by) = effect.at, effect.toward
            length = math.hypot(bx - ax, by - ay)
            angle = math.degrees(math.atan2(by - ay, bx - ax))
            middle = ((ax + bx) / 2, (ay + by) / 2)
            found.append(
                Sprite(image, middle, (length, spec.size), angle, alpha=alpha, tint=spec.color)
            )
        return found
