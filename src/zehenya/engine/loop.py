"""Laço principal (docs/02, "Loop principal"): entrada → update(dt) → desenho."""

import pygame

from zehenya.engine.canvas import Canvas, Color
from zehenya.engine.input import InputMap
from zehenya.engine.scenes import SceneManager

FPS = 60
# Depois de uma travada, o jogo avança no máximo isto de uma vez, para nada
# atravessar paredes por ter andado demais num quadro só.
MAX_DT = 0.05


def run(canvas: Canvas, scenes: SceneManager, inputs: InputMap, background: Color) -> None:
    """Roda até o jogador fechar a janela ou uma cena pedir `quit`."""
    clock = pygame.time.Clock()
    while scenes.running:
        dt = min(clock.tick(FPS) / 1000, MAX_DT)
        # Ler os eventos a cada quadro também impede o Windows de marcar a janela
        # como "Não está respondendo".
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                return
            action = inputs.translate(event)
            if action is not None:
                scenes.handle(action)
        scenes.update(dt)
        canvas.clear(background)
        scenes.draw(canvas)
        canvas.present()
