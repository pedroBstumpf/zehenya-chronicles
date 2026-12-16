"""Confere o formato `NNNN tipo(escopo): descrição` (docs/03).

Hook commit-msg: recebe o arquivo da mensagem. No CI: `--range BASE..HEAD`.
"""

import re
import subprocess
import sys
from pathlib import Path

TYPES = "feat|fix|chore|ci|docs|test|refactor|perf|style"
SCOPES = (
    "app|engine|ui|scenes|domain|combat|maps|editor|npcs|renown|stealth|tags|world|events|quests|dialogue|saves"
    "|content|art|audio|tools|ci|deps|docs"
)
HEADER = re.compile(rf"^\d{{4}} (?:{TYPES})\((?:{SCOPES})\): [a-z0-9].*[^.]$")
MAX_LENGTH = 90


def problem(header: str) -> str | None:
    if len(header) > MAX_LENGTH:
        return f"cabeçalho com mais de {MAX_LENGTH} caracteres"
    if not HEADER.match(header):
        return "use `NNNN tipo(escopo): descrição`, em minúsculas e sem ponto final"
    return None


def headers(args: list[str]) -> list[str]:
    if args[0] == "--range":
        log = subprocess.run(
            ["git", "log", "--format=%s", args[1]], capture_output=True, text=True, check=True
        )
        return log.stdout.splitlines()
    return Path(args[0]).read_text(encoding="utf-8-sig").splitlines()[:1]


def main() -> int:
    errors = [(h, p) for h in headers(sys.argv[1:]) if (p := problem(h))]
    for header, reason in errors:
        print(f"{header!r}: {reason}", file=sys.stderr)
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main())
