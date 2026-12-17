"""O que toda cena recebe (docs/02, "Estado do jogo"). Sem variáveis globais."""

from dataclasses import dataclass, field

from zehenya.content.loader import ContentRepository
from zehenya.domain.state import GameState
from zehenya.engine.input import InputMap
from zehenya.engine.scenes import SceneManager
from zehenya.ui.theme import Theme


@dataclass
class GameContext:
    """Conteúdo lido, estado do jogo, pilha de cenas e motor (o `Theme` traz canvas e assets).

    `inputs` responde se uma tecla está segurada, como para a câmera andar.

    `state` é trocado inteiro quando uma regra devolve um estado novo.
    """

    content: ContentRepository
    scenes: SceneManager
    theme: Theme
    inputs: InputMap
    state: GameState = field(default_factory=GameState)

    def text(self, key: str) -> str:
        return self.content.texts[key]
