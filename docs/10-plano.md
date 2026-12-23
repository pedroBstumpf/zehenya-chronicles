# 10 — Plano de produção

Seis fases, 36 tarefas. Cada fase termina em algo que se joga e responde a **uma pergunta**. Se a resposta for "não", conserta-se antes de seguir.

| Fase | A pergunta | Termina quando | Semanas | Versão |
|------|------------|----------------|--------:|--------|
| **0 · Base** | Dá para construir com estas ferramentas? | o `.zip` do GitHub abre a tela de título num PC sem Python | 4–5 | — |
| **1 · Mapa** | É bom andar por este mundo? | andar, subir, descer, ver, conversar e salvar num mapa feito no editor | 7–9 | — |
| **2 · Luta e ficha** | **É divertido?** | 20 a 30 min: criar personagem, vila, luta em dois andares, evoluir | 8–10 | `v0.1.0` |
| **3 · Mundo** | Funciona do começo ao fim? | um final provisório alcançado viajando, com missões, grupo e mundo vivo | 9–11 | `v0.2.0` |
| **4 · Conteúdo** | Vale 5 horas? | as quantidades do `docs/01` existem, e os três finais terminam | 7–9 | `v0.3.0` |
| **5 · Arte e lançamento** | Está bonito e pronto? | nenhum provisório visível, RNF cumpridos, 5 pessoas terminaram | 5–7 | `v1.0.0` |
| **Total** | | | **40–51** | |

Contas para 8 horas por semana, com o Claude escrevendo o código. São ordens de grandeza: **recalcule ao fim da Fase 2**, com o ritmo real.

## Por que nesta ordem
1. **O maior risco primeiro.** Se a luta não divertir, nada depois dela importa. Por isso rotina, Renome e viagem esperam o teste da Fase 2.
2. **Arte por último, e fora do caminho.** O jogo inteiro é feito com assets gerados por Python. Trocá-los é soltar arquivos numa pasta ([docs/05](05-arte-e-audio.md#trocar-os-assets)); dá para fazer a qualquer momento, e nenhuma tarefa espera um desenho.
3. **Sistema antes de conteúdo.** Na Fase 4 quase não se escreve código: só dados, mapas e texto.
4. **Jogar toda semana.** O que não diverte com formas simples não melhora com arte.

## Tarefas
Cada linha é uma branch. "Ler" diz o que o Claude abre, **só isso**. Toda tarefa inclui testes, documentação e os assets provisórios que usar.

### Fase 0 — Base
| ✓ | ID | Branch | Entrega | Ler |
|---|----|--------|---------|-----|
| [x] | F0-01 | `chore/f0-01-bootstrap-project` | Projeto com uv, camadas vazias, lint, tipos, testes, fronteiras e hooks. `uv run zehenya` abre uma janela e fecha certo | 02, 03 |
| [x] | F0-02 | `ci/f0-02-workflow` | CI em Windows e Linux, e `.zip` para Windows gerado por tag. Apaga o `docs/13` | 03 |
| [x] | F0-03 | `spike/f0-03-floor-rendering` | Placa de vídeo ou CPU, medido no PC do Pedro. Nasce o `Canvas`; resultado na decisão 0011. Parte de `spikes/f0-03/`, apagada no fim | 14 §3, §8, decisão 0011 |
| [x] | F0-04 | `feat/f0-04-engine-core` | Loop com `dt`, `SceneManager`, `InputMap`, paleta, fontes, `Panel`, `Label`, `MenuList`, tela de título. **`AssetStore` por camadas, gerador de provisórios e `check_assets.py`, que entra no job `qualidade` do CI** | 02, 04, 05 |
| [x] | F0-05 | `feat/f0-05-rules-core` | `Rng`, Rótulos e tags, combinações, Rolagem de Poder e de Sorte, Aplicar Poder, Condições e Limites | 06 §1–2, §9, 09 "Limites e Condições" |
| [x] | F0-06 | `feat/f0-06-content-loader` | Leitor de `data/`, condições e efeitos básicos, `check_content.py` no job `qualidade` do CI, `GameContext` | 02, 07 |

### Fase 1 — Mapa
| ✓ | ID | Branch | Entrega | Ler |
|---|----|--------|---------|-----|
| [x] | F1-01 | `feat/f1-01-map-floors` | Formato do mapa, fusão das camadas fixas, andares com paralaxe, câmera com zoom. `check_assets.py`: ilustrações do mesmo mapa e texturas sem emenda | 07 "Mapas", 14 §1–3, §11 |
| [x] | F1-02 | `feat/f1-02-map-editor` | Editor **essencial**: fundo, pincel e borracha, assets, paredes, portas, zonas, ligações, pontos, andares, desfazer, salvar, testar. `check_assets.py --fix`, conferência dos animados e `--watch-assets`. Objetos vivos, com `AnimatedImage`, desenhados no editor e na exploração | 04, 14 §2, §6, §11 |
| [x] | F1-03 | `feat/f1-03-token-movement` | Tokens, WASD e clique, colisão que desliza, grupo que segue, escadas, queda, coberturas que somem | 05 "Tokens", 14 §3–4 |
| [x] | F1-04 | `feat/f1-04-vision-fog` | Visão com paredes e portas, linha do olho entre andares, névoa e memória | 14 §3, §5, §7 |
| [x] | F1-05 | `feat/f1-05-interaction-dialogue` | Baús, portas, alavancas, NPCs parados e diálogo com condições | 04, 07, 08 "Diálogo" |
| [x] | F1-06 | `feat/f1-06-saves` | Salvar, carregar, automático, gravação segura, migrações | 07 "Saves", 03 "Segurança" |

### Fase 2 — Luta e ficha
| ✓ | ID | Branch | Entrega | Ler |
|---|----|--------|---------|-----|
| [x] | F2-00 | `feat/f2-00-magic` | Magia, a base: as 5 Escolas como Aspectos, o Grimório e como se aprende, os Métodos En, Po e In, o custo escolhido antes de rolar e a Ação Extra. Todas as Formas em dados, com nome e Grau; prontas, as do Grau 1 da Elementarística (os seis elementos). A tabela de combinações do docs/06 §1 vira dados. Regra no docs/06 §14, teste de domínio | 06 §1–4, §14, `data/magic/` |
| [x] | F2-01 | `feat/f2-01-combat-core` | Combate no domínio, sem tela: grade, turnos alternados, áreas, cobertura, flanco, andares, as ações fixas dos cinco grupos e os ataques que cada arma permite, os pares de Condições opostas, que se consomem, Ação Extra, Reações, magia, IA, chefe com Fases e **simulador** | 06 §1–2, §4, §14, 09 |
| [x] | F2-02 | `feat/f2-02-combat-scene` | Combate no mapa: grade, prévia, painel de Reação, teste de tempo, efeitos por tag; grama queima, barril explode, empurrão derruba, o relâmpago salta. Quem é atingido entra na luta, mesmo de outro bando | 04, 05, 09 |
| [x] | F2-03 | `feat/f2-03-characters` | A ficha no domínio: 74 Aspectos, 30 Defeitos e 20 Backgrounds em dados, Cartas de Item, regras da criação, o grupo no save. O combate lê a ficha real: filtros dos Aspectos, Defeitos, Backgrounds, Rótulos que ajudam, a divisão do Poder com as Condições dos Aspectos; a troca do par (`▾`) na tela. As ações de Itens que faltavam: Usar item e Kit, Arremessar, Armar armadilha, Furtar | 04, 06 §3, §7, §12, 07, 12 |
| [x] | F2-03b | `feat/f2-03b-character-screens` | As telas da ficha e da criação (`party`, `character_creation`), com `AspectList`, `ThemeCard`, `LevelDiamond`, `ItemCard`, `TagChip`, `ProgressPips` e `GridPicker`; o companheiro criado. A criação troca o `test_party.json` do novo jogo; `domain/characters.problems` já diz o que a ficha fere | 04, 06 §3, §7, §8, §12 |
| [x] | F2-03c | `feat/f2-03c-hands-and-quick-bar` | Mãos e barra rápida (Pedro, 21/12/2026). Embaixo da tela, dois espaços grandes nas pontas, mão esquerda e mão direita, e seis espaços no centro para itens de uso rápido. **Na vez**: Z usa a mão esquerda e X a direita, e as ações mostradas dependem do item na mão (espada corta e perfura, escudo prepara defesa); a Magia aparece sempre, em qualquer mão. 1 a 6 usam o item do espaço (1 ação). Z, X e 1 a 6 substituem as abas Itens e Combate; Magia, Movimento e Interação continuam nas abas, em F1 a F3. **Na Reação**: Z ou X bloqueia ou apara com o que a mão segura, ou usa Magia; Shift esquiva; R resiste, só com a armadura; Espaço para o marcador do teste de tempo. O painel de Reação some. Na Reação, a Magia lista só as Formas marcadas como Reação nos dados (a Barreira por En, F3-09); sem nenhuma, aparece apagada, com o motivo. **Contra-ataque** não se escolhe: acontece sozinho quando o Poder da Reação passa do Poder do ataque, e só para quem tem a Habilidade Contra-Ataque (F2-04). **Regras**: arma de duas mãos (arco, lança) ocupa as duas; duas armas, uma em cada mão, só trocam rápido entre si, sem ataque a mais. Passar um item da barra para a mão custa a ação de Trocar a arma. O X deixa de cancelar: cancelar fica no Esc e no botão direito. Os itens se põem nas mãos e na barra pela mochila da F2-03b. O objetivo é menos interface na tela | 04, 06 §4, §7, 09 "Reação" |
| [x] | F2-04 | `feat/f2-04-evolution` | Treinos (2 por Tema, trava de 6 Sucessos por Aspecto em cada luta), aprender Forma de Magia por Treino depois do Nível 6, XP e Nível com pontos de barra, Pontos de Estória fora da luta (começa com 1), aba Evolução na ficha e o que a luta ensinou no resultado (Pedro, 22/12/2026: a F2-04 virou quatro partes) | 06 §4–5, 07 |
| [x] | F2-04b | `feat/f2-04b-abilities` | As 15 Habilidades: uma ao chegar ao Nível 3 do Aspecto e outra no 6, a lista em dados do que cabe em cada Aspecto, os efeitos na luta (o Contra-Ataque é automático, docs/09 "Reação") e os botões das de gatilho (Ação Surpresa, Salvaguarda, Segunda Chance). Os personagens criados com Aspecto no 3 ou 4 escolhem na criação | 06 §4, 09 "Reação" |
| [x] | F2-04c | `feat/f2-04c-death-and-scars` | Rolagem de Morte, Cicatrizes (tabelas em `data/scars/`, escolher entre duas), Luto e herdeiro, e o PE na luta: refazer com +5 e mudar o mundo com um Rótulo, 1 vez por Cena | 06 §5, §15 |
| [x] | F2-04d | `feat/f2-04d-goals` | Objetivos (7 modelos em `data/goals/`, escolhidos na ficha) e Realização. Marca sozinho o que já existe, como "Dominar Aspecto"; o efeito `mark_goal` serve aos sistemas da Fase 3. O PE marca 1 marco | 06 §5, 07 |
| [x] | F2-05 | `feat/f2-05-first-slice` | Vila em 2 andares, 8 moradores, 3 lutas, o Minotauro e o começo do ato 1. Do chefe: Covil, Características Lendárias e Defeitos escondidos; com eles, a luta chega às 4 a 8 rodadas da meta (docs/09). **`v0.1.0`** | 08, 09 |

**Parada obrigatória.** 3 pessoas jogam sem ajuda. Entenderam as tags? Usaram o cenário sem ninguém mandar? Souberam em que andar cada um estava? As Reações cansaram? A ficha assustou? Querem continuar? Se a maioria disser não, a Fase 3 espera.

### Fase 3 — Mundo
| ✓ | ID | Branch | Entrega | Ler |
|---|----|--------|---------|-----|
| [ ] | F3-01 | `feat/f3-01-npc-routines` | Relógio, luz do dia e alcance da visão no `escuro`, Esperar, costumes e atividades dos moradores | 15 §1–5, §9 |
| [ ] | F3-02 | `feat/f3-02-stealth-renown` | Furtividade, percepção, testemunhas, Renome, Postura, Desafios e conversa com rolagem. No combate: Esconder-se, Procurar, Abaixar, Escalar e Nadar | 06 §9–11, 14 §5 |
| [ ] | F3-03 | `feat/f3-03-world-map-camp` | 19 hexágonos, rota, descoberta, estações, clima, Acampamento e Estadia | 06 §16, 08 "Mapa-múndi", "Tempo" |
| [ ] | F3-04 | `feat/f3-04-world-simulation` | Grupos que viajam, encontros, comércio, rumores e simulador do mundo. Parte de `spikes/f3-04/`, apagada no fim | 15 §5–10 |
| [ ] | F3-05 | `feat/f3-05-events-quests` | Eventos, missões com prazo, marcas de caminho, diário com Objetivos e Promessas; 4 eventos e 2 missões | 07, 08 |
| [ ] | F3-06 | `feat/f3-06-companions` | NPCs recrutáveis, Laços, opiniões, agir sozinho, partir ou trair. **Antes: o Pedro define os 4** | 06 §8, 08 |
| [ ] | F3-07 | `feat/f3-07-economy` | Pratas, preço por Rótulo, saque pela Sorte, lojas e montarias. **Antes: o Pedro define o preço das montarias** | 06 §7, §13, 15 §7 |
| [ ] | F3-08 | `feat/f3-08-full-loop` | Influência, um tenente com as 3 saídas e os três finais em rascunho. **Antes: vilão e finais com o Pedro.** **`v0.2.0`**: saves protegidos daqui em diante | 08 |
| [ ] | F3-09 | `feat/f3-09-magic-taumaturgia` | Formas da Taumaturgia: Métodos, efeitos e Ação Extra, como o Pedro aprovou no docs/12 "Taumaturgia"; tratar Condições por Método, `Provocado` e Barreira como Reação (`reaction` no Método; a tela de Reação já lê `Battle.reaction_forms`). As Condições dos Aspectos mágicos (`applies`) entram na divisão da Forma, como nos golpes. As outras quatro Escolas pedem antes a aprovação do Pedro à proposta do Claude. Esta e as quatro abaixo podem começar logo depois da F2-00, em qualquer ordem; esta primeiro, porque cura | 06 §14, 12 "Taumaturgia", `data/magic/` |
| [ ] | F3-10 | `feat/f3-10-magic-elementaristica` | Formas da Elementarística, do Grau 3 ao 6. Mesma regra da F3-09 | 06 §14, `data/magic/` |
| [ ] | F3-11 | `feat/f3-11-magic-arcanismo` | Formas do Arcanismo. Mesma regra da F3-09 | 06 §14, `data/magic/` |
| [ ] | F3-12 | `feat/f3-12-magic-ilusao` | Formas da Ilusão. Mesma regra da F3-09 | 06 §14, `data/magic/` |
| [ ] | F3-13 | `feat/f3-13-magic-conjuracao` | Formas da Conjuração. Mesma regra da F3-09 | 06 §14, `data/magic/` |

### Fase 4 — Conteúdo
Só dados, mapas e texto, com arte provisória. Cada região usa o mesmo molde: 2 locais, 2 mapas de encontro, 4 inimigos, 4 eventos, 2 missões, 1 tenente com 3 desfechos, moradores e fauna.

| ✓ | ID | Branch | Entrega | Ler |
|---|----|--------|---------|-----|
| [ ] | F4-01 | `feat/f4-01-forest-region` | Floresta. Aqui o molde se acerta: as outras copiam | 07, 08, 15 |
| [ ] | F4-02 | `feat/f4-02-plains-region` | Planície | 07, 08, 15 |
| [ ] | F4-03 | `feat/f4-03-mountain-region` | Montanha | 07, 08, 15 |
| [ ] | F4-04 | `feat/f4-04-story-finale` | Terra Corrompida, a voz, missões do ato 3 e os três finais | 08 |
| [ ] | F4-05 | `feat/f4-05-companion-stories` | 4 missões pessoais, 4 eventos gerais e 5 eventos de mundo. **`v0.3.0`** | 06 §8, 08 |

### Fase 5 — Arte e lançamento
| ✓ | ID | Branch | Entrega | Ler |
|---|----|--------|---------|-----|
| [ ] | F5-01 | `feat/f5-01-balance-performance` | Lutas, preços e Influência nas metas; RNF medidos e corrigidos | 01, 09 |
| [ ] | F5-02 | `feat/f5-02-options-onboarding` | Opções, teclas, texto maior, acesso; ensino das tags e dicas | 01, 04 |
| [ ] | F5-03 | `feat/f5-03-final-art` | Troca dos provisórios, uma PR por kit. **Pode começar antes, em paralelo** | 05 |
| [ ] | F5-04 | `feat/f5-04-audio` | 7 músicas, ambientes e efeitos, no lugar dos sons provisórios | 05 "Áudio" |
| [ ] | F5-05 | `chore/f5-05-playtest-release` | Teste com 5 pessoas, correções, licenças e build final. **`v1.0.0`** | 01, 03 |

## Depois da v1.0.0
Peça com *"Novo update: …"*. Branch `<tipo>/u-NNN-<descricao>`.

| ID | Versão | Entrega |
|----|--------|---------|
| U-001 | `v1.1.0` | Mapas criados por jogadores ([docs/14 §12](14-mapas-andares-e-visao.md#12-mapas-fixos-e-mapas-dos-jogadores)) |
| U-002 | `v1.2.0` | O que saiu da v1.0.0 para ela chegar antes: criação de itens, casas e lojas próprias, Alinhamento e as outras 14 Habilidades. As regras já estão no `docs/06` |
| U-003 | `v1.1.0` | As Formas de Magia que as tarefas de Escola deixaram "ainda não disponíveis", como Memória, Profecia e as Maestrias difíceis |

**Ideias** (anote em vez de implementar): Guilda, Hordas, Time-Skip, Agouro e Long Shot, do livro · multiplayer cooperativo · caminhos Governante, Mercador e Clérigo · mais regiões e companheiros · voo e mergulho · retrato do próprio jogador · importar cenas do VTT · começar em qualquer hexágono · tradução para inglês · conforto do editor: busca na biblioteca, cor do asset fixo, espalhar vários, Ctrl+C e Ctrl+V, Shift para alinhar, mudar o tamanho do mapa, rolar listas longas · escolher quem do grupo faz a Ação Surpresa, quando mais de um a tem (hoje, o escolhido ou o primeiro) · Cicatriz grave que tira um Tema · o Desafio do Rótulo de Estória quando algo protege o alvo · depois da derrota, o bando que venceu esperar um pouco antes de atacar de novo (hoje, volta ao seu lugar e pode ver o grupo logo na entrada) · escolher o Objetivo de cada Tema na criação (hoje, na aba Evolução) · com 4 ou 5 Temas, nome e Habilidades que cabem no cartão estreito da ficha · o Sortear da criação montar pares de Aspectos para a luta (hoje espalha os pontos, e a ficha sorteada vence pouco na vila) · a IA do grupo no simulador mirar nas Características Lendárias e procurar o Defeito · Perceber e Reconhecimento revelarem Defeitos escondidos (hoje, conversa ou acerto).

## Se atrasar, corte nesta ordem
1. missões pessoais dos companheiros; 2. eventos escritos, de 16 para 8; 3. companheiros prontos, de 4 para 3; 4. terceiro andar dos mapas; 5. Montanha para um update.

**Nunca corte**: prévia das tags, saves seguros, testes com jogadores.

## Riscos
| Risco | Resposta |
|-------|----------|
| Combate sem graça | Vem cedo, com simulador e parada obrigatória |
| Escopo cresce no meio | Teto no `docs/01`; ideia nova vai para "Ideias" |
| Três andares pesados | Pela placa de vídeo, 10 ms numa integrada (F0-03); medir de novo na F5-01, com mapas reais |
| Desenho por placa de vídeo é experimental no pygame-ce | Tudo atrás do `Canvas`; versão fixada |
| Editor toma tempo demais | Só o essencial da F1-02; conforto vai para "Ideias" |
| Regras demais para quem nunca jogou Estória | Uma ideia por vez; botão Sortear; ações iguais para todos; par de Aspectos já escolhido |
| Perder personagem frustra | Opção Branda, automático antes da luta, Herança |
| Mundo simulado desanda | Simulador de 200 mundos no CI; tetos do `docs/15` §9 |
| Arte final não chega | O jogo funciona inteiro sem ela; troca por kits, do mais visto ao menos visto |
| Cansaço em projeto longo | Fases curtas, que terminam em algo jogável |

## Medições dos RNF
| Data | Versão | Máquina | RNF-01 (95%) | RNF-02 | RNF-03 | RNF-04 |
|------|--------|---------|--------------|--------|--------|--------|
| | | | | | | |
