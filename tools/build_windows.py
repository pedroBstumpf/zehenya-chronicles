"""Gera o .zip do jogo para Windows com o PyInstaller (docs/03, "Empacotar e lançar").

Uso: `uv run python tools/build_windows.py [versão]`. Sem versão, o nome leva "dev".
"""

import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
NAME = "ZehenyaChronicles"
DIST = ROOT / "dist"
BUILD = ROOT / "build"
# O que o jogo lê ao rodar. Cada pasta entra quando existir.
FOLDERS = ("data", "assets")
# Referências servem a quem desenha, não a quem joga.
SKIPPED = ROOT / "assets" / "references"


def build_app() -> Path:
    """Empacota o jogo em modo pasta, sem console, e devolve a pasta gerada."""
    subprocess.run(
        [
            sys.executable,
            "-m",
            "PyInstaller",
            str(ROOT / "src" / "zehenya" / "__main__.py"),
            "--name",
            NAME,
            "--windowed",
            "--noconfirm",
            "--clean",
            # O save grava a versão do jogo, que o importlib.metadata lê destes dados.
            "--copy-metadata",
            "zehenya",
            "--paths",
            str(ROOT / "src"),
            "--distpath",
            str(DIST),
            "--workpath",
            str(BUILD),
            "--specpath",
            str(BUILD),
        ],
        check=True,
    )
    return DIST / NAME


def skip_references(directory: str, names: list[str]) -> list[str]:
    return [name for name in names if Path(directory, name) == SKIPPED]


def copy_folders(app: Path) -> None:
    # O PyInstaller põe tudo, menos o .exe, em _internal/: é para onde sys._MEIPASS aponta.
    for folder in FOLDERS:
        source = ROOT / folder
        if source.is_dir():
            shutil.copytree(source, app / "_internal" / folder, ignore=skip_references)


def main() -> int:
    if sys.platform != "win32":
        print("O .zip é para Windows: rode este script no Windows.", file=sys.stderr)
        return 1
    version = sys.argv[1] if len(sys.argv) > 1 else "dev"
    app = build_app()
    copy_folders(app)
    archive = shutil.make_archive(
        str(DIST / f"{NAME}-{version}-windows"), "zip", root_dir=DIST, base_dir=NAME
    )
    print(archive)
    return 0


if __name__ == "__main__":
    sys.exit(main())
