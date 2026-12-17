"""Confere os dados (docs/07, "O que o check_content.py confere").

Uso: `uv run python tools/check_content.py` (sai com erro se algo falhar).

Hoje confere os itens 1 a 3: formato, ids citados e chaves de texto; as chaves sem
uso saem como aviso. Os outros dependem de dados e regras que ainda não existem
(diálogos, missões, colisão nos mapas, a lista completa de tags) e entram com eles.
"""

import sys
from pathlib import Path

from zehenya.content.loader import ContentError, load, unused_texts

ROOT = Path(__file__).resolve().parents[1]


def check(root: Path = ROOT) -> tuple[list[str], list[str]]:
    """Os erros e os avisos, um por linha."""
    try:
        content = load(root / "data")
    except ContentError as error:
        return list(error.problems), []
    return [], [f"chave de texto sem uso: {key}" for key in unused_texts(content)]


def main() -> int:
    errors, warnings = check()
    for warning in warnings:
        print(f"aviso: {warning}")
    for error in errors:
        print(error, file=sys.stderr)
    print(f"{len(errors)} problema(s) nos dados." if errors else "Dados em ordem.")
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main())
