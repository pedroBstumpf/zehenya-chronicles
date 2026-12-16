"""Hook prepare-commit-msg: prefixa a mensagem com o número do commit (0001, 0002, ...)."""

import os
import re
import subprocess
import sys
from pathlib import Path


def main() -> int:
    if os.environ.get("PRE_COMMIT_COMMIT_MSG_SOURCE", "") in {"merge", "squash"}:
        return 0
    path = Path(sys.argv[1])
    text = path.read_text(encoding="utf-8-sig")
    if not re.match(r"^\d{4} ", text):
        result = subprocess.run(
            ["git", "rev-list", "--count", "HEAD"], capture_output=True, text=True, check=False
        )
        count = int(result.stdout.strip()) if result.returncode == 0 else 0
        text = f"{count + 1:04d} {text}"
    # Regravar sempre remove o BOM que o PowerShell põe no começo.
    path.write_text(text, encoding="utf-8", newline="\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
