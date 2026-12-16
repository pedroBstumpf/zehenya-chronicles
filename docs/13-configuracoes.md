# 13 — Configurações das ferramentas

Blocos para a F0-01 e a F0-02. Cada um é um arquivo do repositório.

**Testados em 15/12/2026**, num projeto descartável em Linux com Python 3.13: lint, tipos, testes e fronteiras passam; import proibido e `random` são barrados; os hooks numeram os commits e recusam mensagens fora do formato. O `ci.yml` passou só no verificador de sintaxe. **No Windows 11**, a F0-01 confirmou tudo isso, hooks incluídos; falta o CI, que a F0-02 confirma.

**Documento temporário**: a F0-02 o apaga, porque os arquivos passam a existir no repositório.

## F0-01

### `pyproject.toml`
O `pygame-ce` tem a versão fixada de propósito ([ADR-0011](decisoes.md#adr-0011)).

`TID251` proíbe `random` e `pickle`. O `Rng` do domínio é o único que usa `random`, com `# noqa: TID251, S311` e o motivo ao lado.

O contrato das cenas precisa de ao menos uma cena: crie `scenes/title/` já na F0-01.
```toml
[project]
name = "zehenya"
version = "0.0.0"
description = "Zehenya Chronicles: RPG tático por turnos baseado em tags"
readme = "README.md"
requires-python = ">=3.13,<3.14"
dependencies = [
  "pygame-ce==2.5.8",
  "numpy>=2.5,<3",
  "pydantic>=2.14,<3",
]

[project.scripts]
zehenya = "zehenya.app.main:main"

[dependency-groups]
dev = [
  "ruff>=0.17",
  "mypy>=2.4",
  "pytest>=9.2",
  "pytest-cov>=7.1",
  "import-linter>=2.17",
  "pre-commit>=4.7",
  "pillow>=13",
  "pyinstaller>=6.22",
]

[build-system]
requires = ["hatchling"]
build-backend = "hatchling.build"

[tool.hatch.build.targets.wheel]
packages = ["src/zehenya"]

[tool.ruff]
line-length = 100
src = ["src", "tests", "tools"]
extend-exclude = ["spikes"]

[tool.ruff.lint]
select = ["E", "F", "W", "I", "N", "UP", "B", "C4", "SIM", "PTH", "RUF", "T20", "S", "ANN", "TID251"]

[tool.ruff.lint.per-file-ignores]
"tests/**" = ["S101", "ANN"]
"tools/**" = ["T20", "S603", "S607"]

[tool.ruff.lint.flake8-tidy-imports.banned-api]
"random".msg = "Use o Rng do domínio, que recebe semente (docs/06)."
"pickle".msg = "Saves e dados são JSON (ADR-0006)."

[tool.mypy]
strict = true
files = ["src", "tools"]
plugins = ["pydantic.mypy"]

[tool.pytest.ini_options]
testpaths = ["tests"]
addopts = "-q --strict-markers"
markers = ["smoke: abre o jogo sem janela e percorre uma jornada"]

[tool.importlinter]
root_package = "zehenya"
include_external_packages = true

[[tool.importlinter.contracts]]
name = "Camadas (docs/02)"
type = "layers"
layers = [
  "zehenya.app",
  "zehenya.scenes",
  "zehenya.presentation",
  "zehenya.ui | zehenya.content",
  "zehenya.engine | zehenya.domain",
]

[[tool.importlinter.contracts]]
name = "Domínio e conteúdo não conhecem o Pygame"
type = "forbidden"
source_modules = ["zehenya.domain", "zehenya.content"]
forbidden_modules = ["pygame", "zehenya.engine", "zehenya.ui"]

[[tool.importlinter.contracts]]
name = "Motor e UI não conhecem as regras do jogo"
type = "forbidden"
source_modules = ["zehenya.engine", "zehenya.ui"]
forbidden_modules = ["zehenya.domain", "zehenya.content"]

[[tool.importlinter.contracts]]
name = "Uma cena não importa outra"
type = "independence"
modules = ["zehenya.scenes.*"]
```

### `.python-version`
```text
3.13
```

### `.pre-commit-config.yaml`
Instale com `uv run pre-commit install`. Sem esse passo, os commits não são numerados.
```yaml
default_install_hook_types: [pre-commit, prepare-commit-msg, commit-msg]
repos:
  - repo: https://github.com/pre-commit/pre-commit-hooks
    rev: v6.0.0
    hooks:
      - id: check-added-large-files
        args: [--maxkb=5000]
      - id: check-json
      - id: check-merge-conflict
      - id: detect-private-key
  - repo: local
    hooks:
      - id: ruff-check
        name: ruff check
        entry: uv run ruff check --force-exclude
        language: system
        types: [python]
      - id: ruff-format
        name: ruff format
        entry: uv run ruff format --check --force-exclude
        language: system
        types: [python]
      - id: number-commit
        name: numerar commit
        entry: uv run python tools/git/number_commit.py
        language: system
        stages: [prepare-commit-msg]
      - id: check-commit-msg
        name: formato do commit
        entry: uv run python tools/git/check_commit_msg.py
        language: system
        stages: [commit-msg]
```

### `tools/git/number_commit.py`
```python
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
```

### `tools/git/check_commit_msg.py`
O escopo novo entra só aqui.
```python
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
```

### `.gitignore`
```gitignore
# Python
.venv/
__pycache__/
*.pyc
.mypy_cache/
.ruff_cache/
.pytest_cache/
.import_linter_cache/
.coverage

# Build
build/
dist/

# Local
.env
.claude/settings.local.json
Thumbs.db
desktop.ini
```

### `.gitattributes`
```gitattributes
* text=auto eol=lf
*.png binary
*.ogg binary
*.ttf binary
*.aseprite binary
```

### `.editorconfig`
```ini
root = true

[*]
charset = utf-8
end_of_line = lf
indent_style = space
indent_size = 2
insert_final_newline = true
trim_trailing_whitespace = true

[*.py]
indent_size = 4

[*.md]
trim_trailing_whitespace = false
```

### `.claude/settings.json`
Evita confirmar cada comando de rotina.
```json
{
  "permissions": {
    "allow": [
      "Bash(uv run ruff *)",
      "Bash(uv run mypy *)",
      "Bash(uv run mypy)",
      "Bash(uv run pytest *)",
      "Bash(uv run pytest)",
      "Bash(uv run lint-imports)",
      "Bash(uv run python tools/check_content.py *)",
      "Bash(uv run python tools/check_assets.py *)"
    ]
  }
}
```

## F0-02

### `.github/workflows/ci.yml`
As tarefas F0-04 e F0-06 acrescentam `check_assets.py` e `check_content.py` ao job `qualidade`. A própria F0-02 cria também o `release.yml`, disparado por tag, que não está neste documento.
```yaml
name: ci

on:
  pull_request:
  push:
    branches: [main]

concurrency:
  group: ci-${{ github.ref }}
  cancel-in-progress: ${{ github.ref != 'refs/heads/main' }}

permissions:
  contents: read

env:
  SDL_VIDEODRIVER: dummy
  SDL_AUDIODRIVER: dummy

jobs:
  quality:
    name: qualidade
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v7.0.1
        with:
          fetch-depth: 0 # a conferência dos commits lê o histórico
      - uses: astral-sh/setup-uv@v10.4.2
      - run: uv sync --locked
      - run: uv run ruff check .
      - run: uv run ruff format --check .
      - run: uv run mypy
      - run: uv run lint-imports
      - name: Mensagens de commit da PR
        if: github.event_name == 'pull_request'
        env:
          BASE: ${{ github.event.pull_request.base.sha }}
          HEAD: ${{ github.event.pull_request.head.sha }}
        run: uv run python tools/git/check_commit_msg.py --range "$BASE..$HEAD"

  tests:
    name: testes (${{ matrix.os }})
    runs-on: ${{ matrix.os }}
    strategy:
      fail-fast: false
      matrix:
        os: [windows-latest, ubuntu-latest]
    steps:
      - uses: actions/checkout@v7.0.1
      - uses: astral-sh/setup-uv@v10.4.2
      - run: uv sync --locked
      - run: uv run pytest
```
