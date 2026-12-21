"""O que toda cena recebe (docs/02, "Estado do jogo"). Sem variáveis globais."""

import logging
import time
from dataclasses import dataclass, field
from datetime import datetime

from zehenya.content.loader import ContentRepository, starting_party
from zehenya.content.saves import AUTO, FORMAT_VERSION, SaveFile, SaveRepository, game_version
from zehenya.domain.characters import Character, settle_hands
from zehenya.domain.hands import item_kinds
from zehenya.domain.rng import Rng
from zehenya.domain.state import GameState
from zehenya.engine.input import InputMap
from zehenya.engine.scenes import SceneManager
from zehenya.ui.theme import Theme

log = logging.getLogger(__name__)


@dataclass
class GameContext:
    """Conteúdo lido, saves, estado do jogo, pilha de cenas e motor (o `Theme` traz canvas e
    assets).

    `inputs` responde se uma tecla está segurada, como para a câmera andar.

    `state` é trocado inteiro quando uma regra devolve um estado novo. A exploração o
    atualiza com o lugar do grupo e a névoa antes de salvar. `play_seconds` conta só o
    tempo na exploração. `rngs`: um gerador de sorte por finalidade; entram com quem rola.
    """

    content: ContentRepository
    scenes: SceneManager
    theme: Theme
    inputs: InputMap
    saves: SaveRepository
    state: GameState = field(default_factory=GameState)
    play_seconds: float = 0.0
    rngs: dict[str, Rng] = field(default_factory=dict)

    def text(self, key: str) -> str:
        return self.content.texts[key]

    def rng(self, name: str) -> Rng:
        """O gerador de uma finalidade, como `combat`. O primeiro nasce com a hora como
        semente; depois, segue pelo save."""
        if name not in self.rngs:
            self.rngs[name] = Rng(time.time_ns())
        return self.rngs[name]

    def ensure_party(self) -> None:
        """Sem fichas (o `--map`, o teste do editor ou um save de antes da F2-03), o grupo é
        o de teste, de `config/test_party.json`."""
        if self.state.party:
            return
        party, silver = starting_party(self.content)
        self.state = self.state.model_copy(update={"party": party, "silver": silver})

    def new_game(self, party: tuple[Character, ...], silver: int) -> None:
        """Começa do zero com o grupo criado, no mapa de `config/new_game`, e salva no
        automático."""
        self.state, self.play_seconds, self.rngs = GameState(party=party, silver=silver), 0.0, {}
        game_map = self.content.maps[self.content.document("config/new_game")["map"]]
        self.scenes.reset("exploration", game_map)
        self.autosave()

    def playable(self, save: SaveFile) -> bool:
        """O save tem um lugar num mapa que ainda existe."""
        location = save.state.location
        return location is not None and location.map in self.content.maps

    def load(self, save: SaveFile) -> None:
        """Troca o jogo pelo do save e abre o mapa onde o grupo estava."""
        location = save.state.location
        if location is None:
            raise ValueError("save sem lugar")  # quem chama confere com `playable`
        self.state, self.play_seconds = save.state, save.play_seconds
        kinds = item_kinds(self.content.items, self.content.weapons)
        party = tuple(settle_hands(member, kinds) for member in self.state.party)
        self.state = self.state.model_copy(update={"party": party})
        self.ensure_party()
        self.rngs = {name: Rng.from_state(state) for name, state in save.rng.items()}
        self.scenes.reset("exploration", self.content.maps[location.map])

    def save(self, slot: str) -> None:
        """Grava o estado como está. Falhou: `OSError`, e o save anterior fica."""
        self.saves.write(
            slot,
            SaveFile(
                format_version=FORMAT_VERSION,
                game_version=game_version(),
                saved_at=datetime.now().astimezone(),
                play_seconds=self.play_seconds,
                rng={name: rng.state() for name, rng in self.rngs.items()},
                state=self.state,
            ),
        )

    def autosave(self) -> bool:
        """Salva no automático. Se não deu, registra no log e devolve False."""
        try:
            self.save(AUTO)
        except OSError:
            log.exception("autosave_failed")
            return False
        return True
