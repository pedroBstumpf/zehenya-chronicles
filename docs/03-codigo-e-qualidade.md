# 03 — Código e qualidade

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
│   │   └── ports.py    # ContentRepository, SaveRepository
│   ├── engine/         # janela, canvas, entrada, assets, câmera, andares, som
│   ├── content/        # leitores de JSON e mapas, saves e migrações
│   ├── ui/             # componentes de interface
│   ├── presentation/   # GameContext, personagem → token, animador de eventos
│   └── scenes/         # title/, exploration/, world_map/, map_editor/…
├── data/               # conteúdo do jogo (docs/07)
├── assets/             # arte e áudio (docs/05)
├── tests/              # espelha src/zehenya, mais smoke/ e fixtures/saves/
├── tools/              # validadores, simulador, medição, hooks do Git
└── docs/
```

O brief sugeria `src/core` e `src/systems`. A divisão acima cumpre o mesmo papel e separa as regras do Pygame, o que permite testá-las.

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
1. Título → novo jogo → andar → salvar → carregar (F1-11).
2. Vila → diálogo → combate → vitória → Aspecto evolui (F1-12).
3. Mapa-múndi → viagem → evento → missão concluída (F2-07).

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

## Checklist de revisão
- [ ] A regra está no domínio, com teste, e a cena só mostra eventos.
- [ ] Nada que deveria ser dado ficou no código.
- [ ] Um componente existente não resolveria?
- [ ] Funciona com `dt` variável, em todos os zooms e em mais de um andar.
- [ ] Distâncias comparadas com tolerância, nunca com `==`.
- [ ] Textos em `pt_br.json`.
- [ ] Documentação e catálogo atualizados.

A definição de pronto está no [AGENTS.md](../AGENTS.md#definição-de-pronto).
