"""Saves em disco (docs/07, "Saves"; docs/03, "Segurança"). Só JSON, nunca `pickle`.

**Gravação segura**: escreve num `.tmp`, relê e confere, copia o save anterior para o
`.bak` e só então troca o `.tmp` pelo save, num passo só (`Path.replace`). Se o jogo
cair no meio, o save antigo continua lá, inteiro.

**Leitura**: tamanho máximo, migrações em sequência e o modelo, que recusa campo
desconhecido. Save ilegível é `save_corrupted`, e o `.bak` é oferecido no lugar; save
de versão mais nova é `save_newer`, e não abre (docs/02, "Erros").

**Migrações**: uma função por versão, `MIGRATIONS[1] = v1_to_v2`, aplicadas em sequência.
Nunca se edita uma migração publicada: muda-se o formato com uma nova.
"""

import json
import os
import shutil
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass
from importlib import metadata
from pathlib import Path
from typing import Any, Literal

from pydantic import AwareDatetime, BaseModel, ConfigDict, Field, ValidationError

from zehenya.domain.rng import RngState
from zehenya.domain.state import GameState

FORMAT_VERSION = 8
# Bem acima de um jogo inteiro (dezenas de mapas com memória da névoa, ~1 MB).
MAX_BYTES = 16 * 1024 * 1024
AUTO = "auto"

Migration = Callable[[dict[str, Any]], dict[str, Any]]


def _v1_to_v2(raw: dict[str, Any]) -> dict[str, Any]:
    """O formato 2 guarda as fichas do grupo e as Pratas (F2-03). O save antigo chega sem
    fichas, e o jogo põe nele o grupo do novo jogo (`GameContext.ensure_party`)."""
    state = dict(raw.get("state") or {})
    state.setdefault("party", [])
    state.setdefault("silver", 0)
    return {**raw, "state": state}


def _v2_to_v3(raw: dict[str, Any]) -> dict[str, Any]:
    """O formato 3 guarda os Laços de cada ficha (F2-03b). Os grupos antigos não têm
    nenhum: a lista vazia é o padrão, e o save passa como está."""
    return dict(raw)


def _v3_to_v4(raw: dict[str, Any]) -> dict[str, Any]:
    """O formato 4 guarda a mão e o espaço da barra de cada item (F2-03c). Sem o conteúdo,
    a migração não sabe o que é arma: o save passa como está, e ao abrir a arma e o escudo
    equipados vão para as mãos (`characters.settle_hands`, no `GameContext.load`)."""
    return dict(raw)


def _v4_to_v5(raw: dict[str, Any]) -> dict[str, Any]:
    """O formato 5 guarda a evolução de cada ficha (F2-04): Nível, XP, PE, pontos de barra e
    os espaços de Treino dos Temas. Os padrões são os de quem nunca evoluiu: Nível 1, nada
    juntado e nenhum PE. O save passa como está."""
    return dict(raw)


def _v5_to_v6(raw: dict[str, Any]) -> dict[str, Any]:
    """O formato 6 guarda as Habilidades de cada ficha (F2-04b). As fichas antigas não têm
    nenhuma: quem já tem Aspecto no Nível 3 escolhe na aba Evolução. O save passa como está."""
    return dict(raw)


def _v6_to_v7(raw: dict[str, Any]) -> dict[str, Any]:
    """O formato 7 guarda as marcas de cada ficha, Cicatrizes e Herança, e a mortalidade do
    jogo (F2-04c). As fichas antigas não têm marca, e o jogo é Normal. O save passa como está."""
    return dict(raw)


def _v7_to_v8(raw: dict[str, Any]) -> dict[str, Any]:
    """O formato 8 guarda o Objetivo de cada Tema (F2-04d) e aceita Tema sem Defeito, que a
    Realização pode tirar. Os Temas antigos não têm Objetivo: escolhe-se na aba Evolução. O
    save passa como está."""
    return dict(raw)


MIGRATIONS: dict[int, Migration] = {
    1: _v1_to_v2,
    2: _v2_to_v3,
    3: _v3_to_v4,
    4: _v4_to_v5,
    5: _v5_to_v6,
    6: _v6_to_v7,
    7: _v7_to_v8,
}
"""`MIGRATIONS[n]` leva um save do formato n ao n + 1."""

Problem = Literal["save_corrupted", "save_newer"]


class SaveError(Exception):
    def __init__(self, code: Problem, detail: str) -> None:
        super().__init__(f"{code}: {detail}")
        self.code: Problem = code


class SaveFile(BaseModel):
    """O arquivo inteiro. `rng`: o estado de cada gerador de sorte, por finalidade."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    format_version: int
    game_version: str
    saved_at: AwareDatetime
    play_seconds: float = Field(ge=0)
    rng: dict[str, RngState]
    state: GameState


@dataclass(frozen=True)
class Slot:
    """Um espaço como aparece na lista: vazio, com save, ou com problema.

    `backup`: a cópia anterior, se for legível; é oferecida quando o save não abre.
    """

    id: str
    save: SaveFile | None = None
    problem: Problem | None = None
    backup: SaveFile | None = None


def default_folder() -> Path:
    """`%APPDATA%\\ZehenyaChronicles\\saves`; fora do Windows, em `~/.local/share`."""
    base = os.environ.get("APPDATA") or str(Path.home() / ".local" / "share")
    return Path(base) / "ZehenyaChronicles" / "saves"


def game_version() -> str:
    try:
        return metadata.version("zehenya")
    except metadata.PackageNotFoundError:
        return "dev"


def migrate(
    raw: dict[str, Any],
    migrations: Mapping[int, Migration] = MIGRATIONS,
    current: int = FORMAT_VERSION,
) -> dict[str, Any]:
    """Aplica as migrações, uma a uma, do formato do save até `current`."""
    version = raw.get("format_version")
    if not isinstance(version, int) or version < 1:
        raise SaveError("save_corrupted", "sem format_version")
    if version > current:
        raise SaveError("save_newer", f"formato {version}, este jogo lê até {current}")
    while version < current:
        step = migrations.get(version)
        if step is None:
            raise SaveError("save_corrupted", f"falta a migração do formato {version}")
        raw = step(raw)
        version += 1
        raw["format_version"] = version
    return raw


def parse(data: bytes) -> SaveFile:
    if len(data) > MAX_BYTES:
        raise SaveError("save_corrupted", f"maior que {MAX_BYTES} bytes")
    try:
        raw = json.loads(data.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError) as error:
        raise SaveError("save_corrupted", f"JSON inválido ({error})") from error
    if not isinstance(raw, dict):
        raise SaveError("save_corrupted", "precisa ser um objeto")
    try:
        return SaveFile.model_validate(migrate(raw))
    except ValidationError as error:
        raise SaveError("save_corrupted", str(error)) from error


class SaveRepository:
    """Os espaços de save numa pasta: `AUTO` e os de `slots`, um arquivo `.json` cada."""

    def __init__(self, folder: Path, slots: Sequence[str]) -> None:
        self.folder = folder
        self.slot_ids = (AUTO, *slots)

    def path(self, slot: str, suffix: str = ".json") -> Path:
        return self.folder / f"{slot}{suffix}"

    def write(self, slot: str, save: SaveFile) -> None:
        """Grava com segurança. Se falhar, levanta `OSError` e o save anterior fica."""
        self.folder.mkdir(parents=True, exist_ok=True)
        data = save.model_dump_json(indent=2).encode("utf-8")
        target, tmp, backup = self.path(slot), self.path(slot, ".tmp"), self.path(slot, ".bak")
        with tmp.open("wb") as file:
            file.write(data)
            file.flush()
            os.fsync(file.fileno())
        parse(tmp.read_bytes())  # confere a leitura antes de trocar
        if target.exists() and self._readable(target):
            # Um save estragado não toma o lugar de uma cópia boa.
            shutil.copyfile(target, backup)
        tmp.replace(target)

    def read(self, slot: str, *, backup: bool = False) -> SaveFile:
        path = self.path(slot, ".bak" if backup else ".json")
        try:
            data = self._bytes(path)
        except OSError as error:
            raise SaveError("save_corrupted", str(error)) from error
        return parse(data)

    def slot(self, slot: str) -> Slot:
        if not self.path(slot).exists():
            return Slot(slot)
        try:
            return Slot(slot, save=self.read(slot))
        except SaveError as error:
            backup = None
            if error.code == "save_corrupted" and self.path(slot, ".bak").exists():
                try:
                    backup = self.read(slot, backup=True)
                except SaveError:
                    backup = None
            return Slot(slot, problem=error.code, backup=backup)

    def slots(self) -> list[Slot]:
        return [self.slot(slot) for slot in self.slot_ids]

    def latest(self) -> SaveFile | None:
        """O save mais recente que abre, de qualquer espaço: é o "Continuar"."""
        found = [slot.save for slot in self.slots() if slot.save is not None]
        return max(found, key=lambda save: save.saved_at, default=None)

    def _readable(self, path: Path) -> bool:
        try:
            parse(self._bytes(path))
        except (OSError, SaveError):
            return False
        return True

    @staticmethod
    def _bytes(path: Path) -> bytes:
        # O tamanho vem antes de ler: um arquivo enorme nem entra na memória.
        if path.stat().st_size > MAX_BYTES:
            raise SaveError("save_corrupted", f"{path.name} é maior que {MAX_BYTES} bytes")
        return path.read_bytes()
