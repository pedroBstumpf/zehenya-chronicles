# 10 — Roadmap

Estimativas para uma pessoa com cerca de 8 horas por semana e o Claude escrevendo o código. São ordens de grandeza: **recalcule ao fim da Fase 1**, com o ritmo real. Com 16 horas por semana, o prazo cai perto da metade, menos na arte, que depende de você.

## Estratégia
1. **Primeiro uma fatia completa, depois o volume.** Uma região pequena com tudo funcionando prova o jogo antes de produzir quatro.
2. **Sistemas com arte provisória; arte final por kit.** Nenhum sistema espera desenho.
3. **O jogo inteiro, de ponta a ponta, na Fase 2.** Feio e curto, mas com começo e fim. A Fase 3 só preenche.
4. **Rascunho jogável antes da ilustração.** Decorar um mapa que não diverte é o desperdício mais caro deste projeto.
5. **Jogar toda semana.** O que não é divertido com quadrados coloridos não melhora com arte.

```mermaid
flowchart LR
  F0[Fase 0<br/>Fundação] --> F1[Fase 1<br/>Fatia jogável<br/>v0.1.0]
  F1 --> D{É divertido?}
  D -->|ajustar| F1
  D -->|sim| F2[Fase 2<br/>Mundo completo<br/>v0.2.0]
  F2 --> F3[Fase 3<br/>Conteúdo<br/>v0.3.0]
  F3 --> F4[Fase 4<br/>Acabamento<br/>v1.0.0]
  F4 --> U[Updates]
```

## Fases
| Fase | Entrega | Semanas | Versão |
|------|---------|--------:|--------|
| 0 · Fundação | Janela, motor básico, tags, dados validados, CI e build | 4–5 | — |
| 1 · A vila viva | Vila em andares, editor, névoa, moradores com rotina, Furtividade, Renome, combate em grade dinâmica com as regras do Estória, os 9 arquétipos, evolução e save | 18–24 | `v0.1.0` |
| 2 · Mundo completo | Mapa-múndi, estações, simulação do mundo, missões, companheiros com Laços, acampamento, criação de itens, posses e os três finais em rascunho | 11–14 | `v0.2.0` |
| 3 · Conteúdo | 3 regiões e a Terra Corrompida, acabamento dos Aspectos, as 29 Habilidades, 12 inimigos, chefes com Fases, história e trilha | 11–14 | `v0.3.0` |
| 4 · Acabamento | Balanceamento, opções, acesso, testes com jogadores e release | 3–4 | `v1.0.0` |
| **Total** | | **47–61** | |

### Fase 0 — pronto quando
A forma de desenhar está decidida com medição no seu PC, a tela de título abre no Windows, o CI está verde e um `.zip` gerado pelo GitHub abre em um computador sem Python.

### Fase 1 — pronto quando
Uma pessoa que nunca viu o jogo cria um personagem, explora a vila, percebe a rotina dos moradores, conversa, vence um combate usando o terreno **e a diferença de andar**, vê um Aspecto evoluir, salva e continua. Cerca de 20 minutos, com a arte final da Floresta.

**Parada obrigatória**: 3 pessoas jogam sem ajuda. Perguntas: entenderam as tags? Usaram o cenário sem ninguém mandar? Souberam sempre em que andar cada um estava? A grade ajudou ou atrapalhou? Notaram que os moradores têm rotina? Querem continuar? Se não, a Fase 2 espera.

### Fase 2 — pronto quando
Dá para começar, viajar pelos 19 hexágonos, ver caravanas e animais seguirem a vida, ouvir rumores, cumprir ou perder missões, recrutar e chegar a um final provisório por um caminho. A partir daqui, saves não podem quebrar.

### Fase 3 — pronto quando
As quantidades do `docs/01` foram atingidas, não há provisório visível e os três caminhos terminam.

### Fase 4 — pronto quando
Os RNF estão cumpridos, o checklist do `docs/09` está completo e 5 pessoas terminaram o jogo.

## Onde cortar, se atrasar
O grande corte já foi feito em 16/12/2026. Se ainda atrasar, siga esta ordem, por ADR. O jogo continua completo em todas:
1. missões pessoais dos companheiros;
2. eventos escritos de 16 para 8;
3. companheiros de 4 para 3;
4. terceiro andar dos mapas;
5. casas e lojas próprias para um update;
6. criação de itens, deixando só consertar;
7. Alinhamento;
8. Montanha para um update.

**Nunca corte**: prévia das tags, saves seguros, testes com jogadores.

## Riscos
| Risco | Impacto | Resposta |
|-------|---------|----------|
| Escopo cresce no meio | Não termina | Teto no `docs/01`; ideia nova vai para "Ideias" |
| Três andares pesados para o Pygame | Jogo lento | Prova técnica na F0-03, antes de qualquer mapa; CPU em 720p como reserva |
| Desenho por placa de vídeo é experimental no pygame-ce | Atualização quebra o jogo | Tudo atrás do `Canvas`; versão fixada; moderngl como plano seguinte |
| Profundidade confusa | Jogador perde a luta sem entender | Selo de andar, brilho, linha de ligação; pergunta obrigatória no teste da Fase 1 |
| Combate longo com 5 personagens | Cansa | Áreas que atingem vários alvos, Limites baixos nos inimigos comuns, animação rápida; meta de 3 a 5 rodadas |
| Três finais viram três jogos | Nunca termina | Mesma espinha, e só 21 peças próprias, listadas no `docs/08` |
| Editor consome tempo demais | Atrasa o jogo | Só as ferramentas do `docs/14`; melhoria nova vai para "Ideias" |
| Assets de estilos diferentes | Mapas parecem colagem | Um só guia de luz, contorno e escala; kit da Floresta aprovado antes dos outros; sombra feita pelo editor |
| Combate sem graça | O jogo não se sustenta | Combate na Fase 1, parada obrigatória, simulador |
| Simulação cresce sem fim | Nunca fica pronta | Teto de 15 costumes, 10 atividades e 12 encontros; limites do `docs/15` §9 |
| Mundo simulado desanda | Regiões vazias, preços absurdos | Simulador de 200 mundos no CI, com faixas aceitáveis |
| Regras demais para quem nunca jogou Estória | Jogador desiste na ficha | Uma ideia por vez na vila; botão Sortear; o segundo Aspecto já vem escolhido; pergunta no teste da Fase 1 |
| Perder personagem de vez frustra | Jogador abandona | Opção Branda; automático antes de cada luta; Herança. Decidir com o Pedro |
| Regras de tags confusas | Jogador não entende | Prévia com motivo; teto de 30 tags |
| Saves quebrados | Perda de confiança | Migrações e saves antigos no CI |
| Executável não abre em outro PC | Não dá para distribuir | Build real já na Fase 0 |
| Cansaço em projeto longo | Abandono | Fases que terminam em algo jogável; tarefas de poucos dias |

## Medições dos RNF
| Data | Versão | Máquina | RNF-01 (95%) | RNF-02 | RNF-03 | RNF-04 |
|------|--------|---------|--------------|--------|--------|--------|
| | | | | | | |

## Ideias (fora do escopo atual)
Anote aqui em vez de implementar. Reveja ao fim de cada fase.
- Mais hexágonos, locais, companheiros e inimigos: o formato já permite, é só conteúdo.
- Produção, oferta e procura entre cidades.
- NPCs com família, humor e memória longa.
- Multiplayer cooperativo.
- Caminhos Governante, Mercador e Clérigo.
- Voo e mergulho.
- Compartilhar mapas de jogadores dentro do jogo.
- Importar cenas do Game Master's Dream.
- Retrato enviado pelo próprio jogador.
- Altura das paredes na visão de cima.
- Guilda, Hordas, Time-Skip, Agouro e Aspectos de Escola, do livro Estória ([docs/17 §4](17-estoria-no-jogo.md#4-fora-da-v100)).
- Modo Long Shot: o jogo inteiro sem dados.
- Começar em qualquer hexágono.
- Tradução para inglês (os textos já ficam separados).
