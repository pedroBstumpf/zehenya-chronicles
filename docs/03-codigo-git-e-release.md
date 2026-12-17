# 03 — Código, Git e release

## Repositório
Crie cada pasta quando a primeira tarefa precisar dela.

```text
zehenya-chronicles/
├── src/zehenya/
│   ├── app/            # main.py, configuração, montagem das peças
│   ├── domain/         # regras puras
│   │   ├── rng.py
│   │   ├── tags/       # tags e combinações
│   │   ├── characters/ # Aspectos, Habilidades, progressão
│   │   ├── combat/     # turnos, alcance, comandos, eventos, IA
│   │   ├── maps/       # andares, paredes, colisão, visão, névoa, caminhos
│   │   ├── world/      # hexágonos, tempo, clima, Influência
│   │   ├── npcs/       # costumes, atividades, grupos, encontros, comércio
│   │   ├── events/     # eventos escritos
│   │   ├── quests/
│   │   ├── dialogue/
│   │   └── ports.py    # SaveRepository
│   ├── engine/         # janela, canvas, entrada, assets, câmera, andares, som
│   ├── content/        # leitores de JSON e mapas (ContentRepository), saves e migrações
│   ├── ui/             # componentes de interface
│   ├── presentation/   # GameContext, personagem → token, animador de eventos
│   └── scenes/         # title/, exploration/, world_map/, map_editor/…
├── data/               # conteúdo do jogo (docs/07)
├── assets/             # arte e áudio (docs/05)
├── tests/              # espelha src/zehenya, mais smoke/ e fixtures/saves/
├── tools/              # validadores, simulador, medição, hooks do Git
└── docs/
```

## Nomes
| Item | Convenção | Exemplo |
|------|-----------|---------|
| Módulos e funções | `snake_case` | `resolve_attack` |
| Classes | `PascalCase` | `CombatState` |
| Ids de conteúdo | `snake_case`, em inglês, nunca reaproveitados | `forest_wolf` |
| Assets | ver [docs/05](05-arte-e-audio.md) | `forest_wolf.webp` |
| Idioma | Inglês no código, ids e commits; português nos docs e no jogo | |

## Padrões
- Modelos em pydantic. Definições de conteúdo são imutáveis (`frozen=True`).
- Funções de regra recebem o estado e devolvem estado novo e eventos, sem efeito escondido.
- Tipos em tudo: `mypy --strict`. `Any` só na fronteira com JSON.
- Arquivo acima de ~300 linhas ou função acima de ~40 pede divisão.
- Comentário explica **por quê**. Docstring de uma linha em módulo e classe pública.
- Abstração nova só com o segundo uso real.

## Testes
| Nível | Alvo | Onde |
|-------|------|------|
| Domínio | Regras, combinações de tags, Reações, progressão, hexágonos, prazos. Casos de borda e semente fixa | `tests/domain` |
| Conteúdo | Todo `data/` carrega, sem id órfão; diálogos e missões têm saída | `tests/content` |
| Saves | Salvar e carregar dá o mesmo estado; cada save antigo guardado ainda abre | `tests/content` |
| Mapas | Visão, paredes, portas, linha do olho entre andares e simetria, deslize, caminhos. Parte dos casos vem do VTT | `tests/domain` |
| Motor | Conversão tela ↔ mapa em cada andar e zoom, cache de assets | `tests/engine` |
| Smoke | Abre o jogo sem janela, envia ações e percorre uma jornada | `tests/smoke` |
| Mundo | 200 mundos de 1 ano: grupos não se extinguem, caravanas chegam, mesma semente dá o mesmo mundo | `tools/simulate_world.py` |
| Balanceamento | Simulador joga milhares de combates e compara com as metas do `docs/06` | `tools/simulate_combat.py` |

Sem meta de cobertura. **Risco decide**: domínio e saves têm testes fortes; telas têm o smoke e a conferência visual.

### Jornadas do smoke
1. Título → novo jogo → andar → salvar → carregar (F1-06).
2. Vila → diálogo → combate → vitória → Aspecto evolui (F2-05).
3. Mapa-múndi → viagem → evento → missão concluída (F3-08).

## O que o computador confere
| Regra | Ferramenta |
|-------|------------|
| Estilo, imports, `print` esquecido | ruff |
| `random` e `pickle` proibidos | ruff (`TID251`) |
| Tipos | mypy |
| Camadas | import-linter |
| Formato dos commits | `tools/git/check_commit_msg.py` |
| Ids e formato de `data/` | `tools/check_content.py` |
| Tamanho, formato, nome e origem dos assets | `tools/check_assets.py` |
| Arquivo acima de 5 MB ou chave privada | pre-commit |

## CI
```mermaid
flowchart LR
  P[push na main ou PR] --> L[lint, tipos,<br/>camadas e commits]
  P --> T[testes + smoke<br/>Windows e Linux]
  P --> C[conteúdo e assets]
  R[tag vX.Y.Z] --> B[build para Windows]
```

A definição de pronto está no [AGENTS.md](../AGENTS.md#definição-de-pronto); o checklist de revisão é o modelo de PR, em `.github/`.

## Git
- A `main` **sempre abre e roda**. Só recebe código por PR, com **Rebase and merge**.
- **Uma tarefa = uma branch = uma conversa**, em sequência: `<tipo>/<id>-<descricao>`, como `feat/f2-01-combat-core`.
- Commits pequenos, e cada um passa nos testes. Arte, dados, dependências e código em commits separados.

```text
NNNN tipo(escopo): descrição no imperativo

- o que mudou e por quê

Refs: F2-01
```
- `NNNN` vem do hook. Descrição em inglês, minúsculas, sem ponto final; até 90 caracteres.
- **Tipos**: `feat` `fix` `chore` `ci` `docs` `test` `refactor` `perf` `style`. A branch também pode ser `spike`, com commits `chore` ou `docs`.
- **Escopos**: a lista do `tools/git/check_commit_msg.py`.

**Se a tarefa anterior ainda não entrou na `main`**, a nova nasce dela e os merges seguem a ordem. Depois do primeiro merge, os commits têm outros hashes; o conserto é:

```bash
git fetch origin
git rebase --onto origin/main <último commit da branch anterior> <branch nova>
git push --force-with-lease origin <branch nova>   # só com o pedido do Pedro
```
Essa é a única exceção à proibição de `--force`.

## Segurança
O jogo é local, sem conta, servidor ou dado pessoal. Protege-se o progresso do jogador, o computador dele e o repositório público.

| Risco | Proteção |
|-------|----------|
| Perder progresso | Gravação em `.tmp`, cópia `.bak`, teste que interrompe no meio; migrações e saves antigos nos testes |
| Save ou mapa malicioso | Só JSON e imagens, validados por modelo, com limite de tamanho; `pickle` proibido |
| Dependência comprometida | `uv.lock` com hashes; dependência nova pede justificativa na PR |
| Chave num commit | O jogo não usa nenhuma; `.env` ignorado; *push protection* e hook. Se vazar, troque no serviço primeiro |
| Material sem licença | `CREDITS.csv` e `THIRD_PARTY_NOTICES.md` na mesma branch |

**Log**: `%LOCALAPPDATA%\ZehenyaChronicles\logs\`, os 5 últimos, com versão, semente, cena e erro. Não sai do computador sozinho.

## Empacotar e lançar
- **PyInstaller** em modo pasta, entregue como `.zip`. `uv run python tools/build_windows.py` gera o `.zip` em `dist/`, no PC ou no CI. `data/` e `assets/` vão junto, menos `assets/references/`.
- O workflow `release.yml` roda em Windows ao criar uma tag e deixa um **rascunho** de Release com o `.zip`. O botão *Run workflow* gera o `.zip` sem tag, só para testar.
- Todo acesso a arquivo passa por `app/paths.py`, que funciona no código e no executável.
- Cada marco fecha com `chore(app): release vX.Y.Z`. Depois do merge: `git tag -a vX.Y.Z -m "vX.Y.Z"` e `git push origin vX.Y.Z`.
- `feat` sobe o segundo número; o resto, o terceiro.

**Antes da tag:**
- [ ] CI verde; `check_content.py` e `check_assets.py` sem erros; lista de provisórios conferida.
- [ ] RNF medidos no Windows do Pedro e anotados no `docs/10`.
- [ ] Todos os saves de `tests/fixtures/saves/` abrem; o desta versão foi acrescentado.
- [ ] `CHANGELOG.md`, versão do `pyproject.toml` e créditos atualizados.

**Antes de publicar o rascunho:**
- [ ] `.zip` do rascunho aberto num usuário sem Python, e a parte nova jogada do começo ao fim.

Ao fim de cada fase: `uv lock --upgrade` numa branch própria, e uma passada em provisórios, catálogo e "Ideias".
