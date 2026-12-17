"""Laço principal (docs/02, "Loop principal"): entrada → update(dt) → desenho."""

import pygame

from zehenya.engine.assets import AssetStore
from zehenya.engine.canvas import Canvas, Color
from zehenya.engine.input import InputMap
from zehenya.engine.scenes import SceneManager

FPS = 60
# Depois de uma travada, o jogo avança no máximo isto de uma vez, para nada
# atravessar paredes por ter andado demais num quadro só.
MAX_DT = 0.05
# Com `--watch-assets`, de quanto em quanto tempo olhar os arquivos.
WATCH_SECONDS = 0.5


def run(
    canvas: Canvas,
    scenes: SceneManager,
    inputs: InputMap,
    background: Color,
    watch: AssetStore | None = None,
) -> None:
    """Roda até o jogador fechar a janela ou uma cena pedir `quit`.

    Com `watch`, recarrega os assets cujo arquivo mudou (`--watch-assets`).
    """
    clock = pygame.time.Clock()
    since_watch = 0.0
    while scenes.running:
        dt = min(clock.tick(FPS) / 1000, MAX_DT)
        since_watch += dt
        if watch is not None and since_watch >= WATCH_SECONDS:
            since_watch = 0.0
            watch.reload_changed()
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
