"""Ponto de entrada do jogo: `uv run zehenya`."""

from zehenya.engine import window

# Nome próprio, que não se traduz. Fica aqui até existir o leitor de data/ (F0-06).
GAME_TITLE = "Zehenya Chronicles"
WINDOW_SIZE = (1280, 720)


def main() -> None:
    """Abre a janela e a fecha quando o jogador clica no X."""
    try:
        window.open_window(GAME_TITLE, WINDOW_SIZE)
        window.run_until_closed()
    finally:
        # Mesmo se algo quebrar, o Pygame é encerrado e a janela não fica presa na tela.
        window.close_window()
