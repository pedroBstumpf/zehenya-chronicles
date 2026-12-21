"""CharacterView: um personagem do domínio vira um `TokenSprite` na tela (docs/04).

Escolhe a borda pelo lado (aliado, inimigo, neutro) e anima por código, igual para
todos (docs/05, "Movimento dos tokens"): um leve balanço ao andar e, na queda, o token
encolhe e some no andar de cima e reaparece embaixo. No combate, `token` desenha num
ponto qualquer, com o tamanho da criatura, e fora de ação cinza e deitado.
"""

import math
from collections.abc import Mapping
from typing import Literal

from zehenya.domain.exploration import Member
from zehenya.engine.assets import AssetStore
from zehenya.engine.canvas import Canvas, Color, Image
from zehenya.engine.floors import Sprite
from zehenya.engine.token import EXTENT, TokenSprite
from zehenya.engine.tween import Tween, ease_in, ease_out

Side = Literal["ally", "enemy", "neutral"]
# Na queda: some no alto até este tamanho e reaparece embaixo a partir deste.
FALL_SHRINK = 0.2
FALL_GROW = 0.6
# O balanço some aos poucos quando o token para, em vez de congelar inclinado.
BOB_FADE = 0.15


class CharacterView:
    def __init__(
        self,
        canvas: Canvas,
        assets: AssetStore,
        portrait: str,
        side: Side,
        colors: Mapping[str, Color],
        *,
        diameter: float,
        bob_degrees: float,
        bob_meters: float,
    ) -> None:
        """`colors`: `ally`, `enemy`, `neutral` e `ring`. `diameter` em metros (1,4 m)."""
        self._token = TokenSprite(
            canvas, assets.surface(portrait), colors[side], colors["ring"], jagged=side == "enemy"
        )
        self.diameter = diameter
        self._bob_degrees = bob_degrees
        self._bob_meters = bob_meters
        self._swing = Tween(0, 0, 0)
        self._walked: float | None = None

    @property
    def portrait(self) -> Image:
        """O token sem anel: é o retrato da caixa de diálogo."""
        return self._token.image()

    def update(self, member: Member, dt: float) -> None:
        moving = self._walked is not None and member.walked != self._walked
        self._walked = member.walked
        target = 1.0 if moving else 0.0
        if self._swing.end != target:
            self._swing.retarget(target, BOB_FADE)
        self._swing.update(dt)

    def sprite(self, member: Member, selected: bool) -> tuple[int, Sprite]:
        """Em que andar e como desenhar o token neste quadro."""
        floor, at, scale, alpha = member.floor, member.at, 1.0, 255
        fall = member.fall
        if fall is not None:
            t = fall.progress
            if t < 0.5:
                # Primeira metade: encolhe e some onde estava, no andar de cima.
                k = ease_in(t / 0.5)
                floor, at = fall.origin.floor, fall.origin.at
                scale, alpha = 1 - (1 - FALL_SHRINK) * k, round(255 * (1 - k))
            else:
                k = ease_out((t - 0.5) / 0.5)
                scale, alpha = FALL_GROW + (1 - FALL_GROW) * k, round(255 * k)
        side = self.diameter * EXTENT * scale
        phase = math.sin(member.walked / self._bob_meters * 2 * math.pi)
        swing = phase * self._bob_degrees * self._swing.value
        image = self._token.image(selected)
        return floor, Sprite(image, at, (side, side), rotation=swing, alpha=alpha)

    def token(
        self,
        floor: int,
        at: tuple[float, float],
        *,
        diameter: float | None = None,
        selected: bool = False,
        down: bool = False,
        alpha: int = 255,
    ) -> tuple[int, Sprite]:
        """O token num ponto, como o combate o mostra. Fora de ação, cinza e deitado."""
        side = (diameter or self.diameter) * EXTENT
        image = self._token.image(selected, down)
        return floor, Sprite(image, at, (side, side), rotation=90 if down else 0, alpha=alpha)

    def hit(self, member: Member, point: tuple[float, float]) -> bool:
        """O ponto do mapa cai sobre o token?"""
        return math.dist(member.at, point) <= self.diameter / 2
