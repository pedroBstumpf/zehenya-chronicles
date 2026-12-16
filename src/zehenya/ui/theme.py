"""Cores e fontes da interface, vindas de `palette.json` e `fonts.json` (docs/05)."""

from collections.abc import Mapping
from dataclasses import dataclass

import pygame

from zehenya.engine.assets import AssetStore
from zehenya.engine.canvas import Canvas, Color, Image


@dataclass(frozen=True)
class FontRole:
    """Um papel de texto ("title", "ui"): qual fonte e em que tamanho."""

    font: str
    size: int


class Theme:
    def __init__(
        self,
        canvas: Canvas,
        assets: AssetStore,
        palette: Mapping[str, str],
        fonts: Mapping[str, FontRole],
    ) -> None:
        """`palette`: id → "#RRGGBB". `fonts`: papel → fonte e tamanho."""
        self.canvas = canvas
        self.assets = assets
        self._colors = {name: _hex(value) for name, value in palette.items()}
        self._fonts = dict(fonts)

    def color(self, name: str) -> Color:
        """Cor da paleta. Um nome que não existe é erro: a interface só usa a paleta."""
        return self._colors[name]

    def font(self, role: str) -> pygame.font.Font:
        spec = self._fonts[role]
        return self.assets.font(spec.font, spec.size)

    def text(self, text: str, role: str, color: str, wrap_width: int = 0) -> Image:
        return self.canvas.text(self.font(role), text, self.color(color), wrap_width)


def _hex(value: str) -> Color:
    color = pygame.Color(value)
    return color.r, color.g, color.b
