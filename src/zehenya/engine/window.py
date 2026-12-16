"""Janela do jogo: abre, espera o pedido de fechar e encerra o Pygame."""

import pygame

FPS = 60


def open_window(title: str, size: tuple[int, int]) -> None:
    """Inicia o Pygame e abre a janela com o título e o tamanho dados."""
    pygame.init()
    pygame.display.set_caption(title)
    pygame.display.set_mode(size)


def run_until_closed() -> None:
    """Mantém a janela viva até o jogador clicar no X."""
    clock = pygame.time.Clock()
    # Ler os eventos a cada quadro é o que impede o Windows de marcar a janela
    # como "Não está respondendo".
    while not any(event.type == pygame.QUIT for event in pygame.event.get()):
        pygame.display.flip()
        clock.tick(FPS)


def close_window() -> None:
    """Fecha a janela e libera o Pygame."""
    pygame.quit()
