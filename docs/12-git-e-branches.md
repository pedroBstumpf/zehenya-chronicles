# 12 — Git e plano de branches

## Regras
- A `main` **sempre abre e roda**. Só recebe código por PR, com **Rebase and merge**.
- **Uma tarefa = uma branch = uma conversa**, em sequência.
- Commits pequenos. Cada um passa nos testes.
- Arte, dados e código em commits separados, mesmo na mesma branch.

## Nome da branch
`<tipo>/<id>-<descricao>`, como `feat/f1-07-combat-core`.

| Tipo | Uso |
|------|-----|
| `feat` | funcionalidade, conteúdo ou arte nova |
| `fix` | correção |
| `refactor` | reorganização sem mudar comportamento |
| `test` | só testes |
| `docs` | só documentação |
| `chore` | configuração, dependências, release |
| `ci` | GitHub Actions |
| `spike` | experimento; o resultado vira ADR |

## Commits
```text
NNNN tipo(escopo): descrição no imperativo

- o que mudou e por quê

Refs: F1-08
```
- `NNNN` vem do hook. Descrição em inglês, minúsculas, sem ponto final; cabeçalho com até 90 caracteres.
- **Tipos**: `feat` `fix` `chore` `ci` `docs` `test` `refactor` `perf` `style`.
- **Escopos**: `app` `engine` `ui` `scenes` `domain` `combat` `maps` `editor` `npcs` `renown` `stealth` `tags` `world` `events` `quests` `dialogue` `saves` `content` `art` `audio` `tools` `ci` `deps` `docs`.
- Branch `spike` usa commits `chore` ou `docs`.

## Ciclo
```mermaid
flowchart LR
  A[Tarefa no plano] --> B[Branch da main]
  B --> C[Teste → regra → tela]
  C --> D[Claude fecha com x]
  D --> E[Pedro joga e revisa]
  E --> F[PR com CI verde]
  F --> G[Rebase and merge]
  G --> A
```

**Se a anterior ainda não entrou na `main`**, a nova nasce dela e os merges seguem a ordem. Depois do merge da primeira, os commits têm outros hashes; o conserto é:

```bash
git fetch origin
git rebase --onto origin/main <último commit da branch anterior> <branch nova>
git push --force-with-lease origin <branch nova>   # só com o pedido do Pedro
```
Essa é a única exceção à proibição de `--force`.

---

## Plano até a v1.0.0
Cada linha é uma branch. "Ler" diz os documentos que o Claude abre, só esses. Toda tarefa inclui testes e documentação, mesmo sem dizer.

### Fase 0 — Fundação
| ✓ | ID | Branch | Entrega | Ler |
|---|----|--------|---------|-----|
| [ ] | F0-01 | `chore/f0-01-bootstrap-project` | Projeto com uv, camadas vazias, ruff, mypy, pytest, import-linter, hooks. `uv run zehenya` abre uma janela e fecha certo. ADRs passam a "Aceito" | 03, 13, ADRs |
| [ ] | F0-02 | `ci/f0-02-workflow` | CI em Windows e Linux, conferência dos commits e `.zip` para Windows gerado por tag, aberto num PC sem Python | 03, 09, 12, 13 |
| [ ] | F0-03 | `spike/f0-03-floor-rendering` | Cena do experimento desenhada pela placa de vídeo e pela CPU, medida no PC do Pedro. Parte de `spikes/f0-03/`, que é apagada no fim. Nasce o `Canvas`; resultado no ADR-0011 | 14, ADR-0010, ADR-0011 |
| [ ] | F0-04 | `feat/f0-04-engine-core` | Loop com `dt`, `SceneManager`, `InputMap`, `AssetStore`, paleta, fontes, `Panel`, `Label`, `MenuList`, tela de título, gerador de rascunhos e `check_assets.py` | 02, 04, 05 |
| [ ] | F0-05 | `feat/f0-05-tags-core` | `Rng`, Rótulos e tags, combinações, Rolagem de Poder com dois Aspectos, Rolagem de Sorte, Aplicar Poder, Condições e Limites | 06 §1–2, §6, §9, 17 §1, ADR-0015 |
| [ ] | F0-06 | `feat/f0-06-content-loader` | Leitor de `data/`, condições e efeitos básicos, `check_content.py`, `GameContext` | 02, 07 |

### Fase 1 — A vila viva
| ✓ | ID | Branch | Entrega | Ler |
|---|----|--------|---------|-----|
| [ ] | F1-01 | `feat/f1-01-map-floors` | Formato do mapa, fusão das camadas fixas, andares com paralaxe, câmera com zoom | 07, 14 §1–3, §11, ADR-0012 |
| [ ] | F1-02 | `feat/f1-02-map-editor` | Editor: assets, pincel e borracha, paredes, portas, zonas, pontos de rotina, ligações, andares, desfazer, testar | 04, 07, 14 §2, §6, §11 |
| [ ] | F1-03 | `feat/f1-03-token-movement` | Tokens, WASD e clique, colisão que desliza, companheiro que segue, escadas, queda, coberturas que somem | 04, 05, 14 §3–4, ADR-0009 |
| [ ] | F1-04 | `feat/f1-04-vision-fog` | Visão com paredes e portas, linha do olho entre andares, névoa e memória | 14 §3, §5, §7 |
| [ ] | F1-05 | `feat/f1-05-interaction-dialogue` | Peças do mapa, NPCs e diálogo com condições | 04, 07, 08 |
| [ ] | F1-06 | `feat/f1-06-npc-routines` | Relógio, luz do dia, Esperar, costumes e atividades dos moradores | 15 §1–5, §9, ADR-0013 |
| [ ] | F1-07 | `feat/f1-07-stealth-renown` | Furtividade com luz e som, percepção, testemunhas, Renome, Postura, Desafios e conversa como Ameaça | 06 §9–11, 14 §5, 15 |
| [ ] | F1-08 | `feat/f1-08-combat-core` | Combate no domínio: grade dinâmica, turnos alternados, áreas, cobertura, flanco, andares, 4 formas de ação, **Reações com cansaço, Limites**, IA, chefe com Fases, simulador. | 02, 06 §2–6, 14 §2–4, 17 §1, ADR-0003, ADR-0014 |
| [ ] | F1-09 | `feat/f1-09-combat-scene` | Combate no mapa: grade que aparece, áreas posicionáveis, prévia, **painel de Reação e teste de tempo**, animações; grama queima, barril explode, empurrão derruba | 02, 04, 05, 06 §1, §6 |
| [ ] | F1-10 | `feat/f1-10-characters` | Criação na ordem do livro: cartão, Idade, Histórico, Alinhamento, 3 Temas, Defeito voluntário e mochila. 72 Aspectos e 30 Defeitos em dados, com o que apoiam. Ficha em cinco abas, Cartas de Item, criação de companheiros. **Antes: o Pedro revisa Aspectos e Defeitos e escreve os Backgrounds** | 04, 06 §3, §7–8, §12, 07 |
| [ ] | F1-11 | `feat/f1-11-saves` | Salvar, carregar, automático, gravação segura, migrações | 07, 09 |
| [ ] | F1-13 | `feat/f1-13-evolution` | **Antes da F1-12.** Treinos, Objetivos e Realização, Pontos de Estória, XP e Nível, 15 Habilidades, Rolagem de Morte, Cicatrizes e Herança | 06 §4–5, §15, 07 |
| [ ] | F1-12 | `feat/f1-12-forest-slice` | Vila em 2 andares com arte e som da Floresta, 8 moradores com rotina, ato 1 até o sonho com a voz. **Marco `v0.1.0`** e teste com 3 pessoas | 05, 08, 10, 15 |

### Fase 2 — O mundo inteiro, com arte provisória
| ✓ | ID | Branch | Entrega | Ler |
|---|----|--------|---------|-----|
| [ ] | F2-01 | `feat/f2-01-world-map-travel` | 19 hexágonos, rota, descoberta, estações, clima como tags, acampar | 08, 15 §4, §8, ADR-0003 |
| [ ] | F2-02 | `feat/f2-02-world-simulation` | Grupos que viajam, encontros entre eles, rotas de comércio, migração, rumores, simulador do mundo. Parte de `spikes/f2-02/`, que é apagada no fim | 15 |
| [ ] | F2-03 | `feat/f2-03-events-quests` | Eventos escritos, missões com prazo, **marcas de caminho**, diário com Objetivos, Promessas e Questlines; 4 eventos e 2 missões | 07, 08 |
| [ ] | F2-04 | `feat/f2-04-encounter-maps` | 6 mapas de encontro com pontos de variação, em rascunho | 07, 08, 14 |
| [ ] | F2-05 | `feat/f2-05-companions` | Companheiros **criados** e **prontos**: recrutar por conversa, Quest ou Promessa, Níveis próprios, **Laços**, opiniões, agir sozinho, partir ou trair | 06 §8, 08 |
| [ ] | F2-06 | `feat/f2-06-economy-property` | Pratas, preço por Rótulo, saque pela Sorte, lojas, montarias, casas e lojas próprias. **Antes: o Pedro define os preços das posses** | 04, 06 §7, §13, 15 §7 |
| [ ] | F2-08 | `feat/f2-08-camp-crafting` | **Antes da F2-07.** Acampamento, Estadia, criação e conserto de itens, Contatos, reunir informações | 06 §7, §16, 08 |
| [ ] | F2-07 | `feat/f2-07-full-loop` | Influência, as 8 formas de ação, um tenente de 2 Fases com as 3 saídas e **os três finais em rascunho**. Antes: vilão e finais definidos com o Pedro. **Marco `v0.2.0`**: saves protegidos | 06 §4, 08, 10 |

### Fase 3 — Conteúdo
Quase tudo é dado e arte. Cada região aberta usa o mesmo molde: kit de arte, 2 locais, 2 mapas de encontro, 4 inimigos, 4 eventos, 2 missões, 1 tenente com 3 desfechos, moradores e fauna.

| ✓ | ID | Branch | Entrega | Ler |
|---|----|--------|---------|-----|
| [ ] | F3-01 | `feat/f3-01-skill-trees` | Acabamento dos 72 Aspectos: ícones, efeitos por tag, as outras 14 Habilidades e equilíbrio medido com jogadores | 05, 06 §1, §3–4 |
| [ ] | F3-02 | `feat/f3-02-forest-region` | Floresta completa | 05, 07, 08, 14, 15 |
| [ ] | F3-03 | `feat/f3-03-plains-region` | Planície completa | 05, 07, 08, 14, 15 |
| [ ] | F3-04 | `feat/f3-04-mountain-region` | Montanha completa | 05, 07, 08, 14, 15 |
| [ ] | F3-05 | `feat/f3-05-story-finale` | Terra Corrompida, a voz, missões do ato 3 e os três finais completos | 05, 08, 14 |
| [ ] | F3-06 | `feat/f3-06-companions-sound` | 4 missões pessoais, 4 eventos gerais, 5 eventos de mundo e as 7 faixas. **Marco `v0.3.0`** | 05, 06 §8, 08 |

### Fase 4 — Lançamento
| ✓ | ID | Branch | Entrega | Ler |
|---|----|--------|---------|-----|
| [ ] | F4-01 | `feat/f4-01-balance-performance` | Encontros, preços e Influência nas metas; RNF medidos e corrigidos | 01, 06, 08, 15 |
| [ ] | F4-02 | `feat/f4-02-options-onboarding` | Opções, teclas, texto maior, checklist de acesso; ensino das tags e dicas | 01, 04, 06 |
| [ ] | F4-03 | `chore/f4-03-playtest-release` | Teste com 5 pessoas, correções, licenças, checklist e build final. **`v1.0.0`** | 01, 09, 10 |

## Versões e tags
- Cada marco fecha com `chore(app): release vX.Y.Z`: versão no `pyproject.toml`, `CHANGELOG.md` e `[x]` aqui.
- Depois do merge, na `main`: `git tag -a vX.Y.Z -m "vX.Y.Z"` e `git push origin vX.Y.Z`. A tag dispara o build.

## Updates (depois da v1.0.0)
- **Como pedir**: *"Novo update: …"*. O Claude acrescenta a linha com o próximo id antes de começar.
- Branch `<tipo>/u-NNN-<descricao>`; rodapé `Refs: U-NNN`.
- `feat` sobe o segundo número; o resto, o terceiro. O primeiro só muda com ADR.

| ✓ | ID | Versão | Branch | Entrega | Ler |
|---|----|--------|--------|---------|-----|
| [ ] | U-001 | `v1.1.0` | `feat/u-001-player-maps` | Mapas criados por jogadores: editor no menu, tutorial, pasta própria, validação e importação segura | 09, 14 §12 |
