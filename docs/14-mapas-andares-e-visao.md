# 14 — Mapas, andares e visão

O mapa local funciona como a mesa de um VTT: cenários ilustrados, paredes invisíveis, tokens que andam livremente na exploração, campo de visão e névoa de guerra. O diferencial são os **andares sobrepostos**: imagens empilhadas por onde os personagens circulam e se veem, de cima para baixo e de baixo para cima.

Referência de funcionamento: o VTT do Pedro, [Game Master's Dream](https://github.com/pedroBstumpf/DiceTag) (repositório DiceTag), lido em 15/12/2026. Decisões e motivos: [ADR-0003](decisoes.md#adr-0003) e [ADR-0010](decisoes.md#adr-0010).

| Na ponte | No desfiladeiro | Na torre |
|---|---|---|
| ![Da ponte, o grupo vê o rio e um inimigo lá embaixo](assets/referencias/andares-na-ponte.webp) | ![De baixo, a ponte aparece translúcida](assets/referencias/andares-no-desfiladeiro.webp) | ![Da torre, dois andares abaixo aparecem mais escuros](assets/referencias/andares-na-torre.webp) |

As imagens vêm de um experimento em pygame-ce, com arte provisória gerada por código. Mostram o comportamento, **não o estilo final**.

## 1. Peças de um mapa
| Peça | O que é |
|------|---------|
| **Andar** | Um nível do mapa, montado com fundo, pinceladas e assets (§11). O andar 0 é opaco; os de cima têm partes transparentes |
| **Abertura** | Parte transparente de um andar. É por ela que se vê e se cai. É onde nada foi pintado ou onde se usou a borracha |
| **Parede** | Linha, círculo ou porta, invisível para o jogador |
| **Asset fixo** | Imagem parada que faz parte do cenário: pedra, tapete, tronco |
| **Objeto vivo** | Imagem que se move, anima ou reage: baú, barril, fogueira, porta |
| **Cobertura** | Imagem acima dos tokens do mesmo andar: copa, telhado. Cai para 17% quando alguém do grupo está embaixo (`data/rules/floors.json`). É um prop com `cover`, sempre objeto vivo |
| **Zona** | Área com tags ou gatilho: água, grama seca, armadilha, saída |
| **Ligação** | Passagem entre andares: escada, corda, alçapão |

**Escala**: 48 px = 1 metro, com zoom normal. Um token humano tem 1,4 m de diâmetro. Tamanho típico: 60 × 40 m (2880 × 1920 px). Teto: 4096 px de lado e **3 andares**.

**Medidas**: a exploração usa metros; o combate, quadrados de 75 cm, que são 36 px. Pixels só existem no motor.

## 2. Paredes
| Tipo | Bloqueia passo | Bloqueia visão | Uso |
|------|:---:|:---:|-----|
| `wall` | sim | sim | parede, rocha, tronco |
| `window` | sim | não | janela, grade, abismo protegido |
| `foliage` | não | sim | mato alto, cortina, fumaça |
| `low` | custa 2 m a mais no combate; na exploração, atravessa-se à meia velocidade | não | mureta, cerca, mesa virada; dá cobertura |
| `door` | fechada | fechada | porta; aberta, não bloqueia nada |

O VTT tem linha, círculo e porta, e toda parede bloqueia tudo. Os tipos `window`, `foliage` e `low` são acréscimos nossos.

### Portas, baús e alavancas
- **Usar**: `E` usa o que está ao alcance do líder (1 m da borda do token, `data/rules/interaction.json`), e uma dica embaixo diz o que vai acontecer. Clicar na coisa também usa; longe, o líder vai até lá e usa ao chegar. O caminho do clique não atravessa porta fechada.
- **Porta**: aparece como uma tábua ao longo da linha; aberta, gira 90° na primeira ponta. Não fecha com alguém no vão. Abrir ou fechar refaz os caminhos e a visão. `locked` não abre com a mão: diz "Trancada" e só abre pela flag dela.
- **Objeto vivo com `use`**: baú (`open`) abre uma vez; alavanca (`toggle`) vai e volta. Usado, mostra a `used_image` do prop e o `text_key` do objeto, se houver.
- **Estado**: cada coisa guarda o estado numa flag do `GameState`, `"<mapa>.<id>"`. A flag inverte o que o mapa diz: porta fechada no mapa, com a flag, está aberta. A porta pode citar outra `flag`, como a de uma alavanca: no editor, "Abre com a alavanca pN". Motivo: [ADR-0020](decisoes.md#adr-0020).
- **Moradores**: ficam parados no ponto `work` até a rotina (F3-01), aparecem só quando o grupo os vê e não bloqueiam a passagem. Usar é conversar ([docs/08](08-mundo-e-narrativa.md#diálogo)); enquanto a caixa de diálogo está aberta, o grupo para.

## 3. Andares
### Como se desenha
Do andar mais baixo ao mais alto. O **foco** é o andar do personagem selecionado.

| Andar | Aparência |
|-------|-----------|
| 2 abaixo | 86% do tamanho, 50% do brilho |
| 1 abaixo | 93% do tamanho, 68% do brilho, levemente azulado |
| Em foco | tamanho e cor normais |
| 1 acima | 107% do tamanho, translúcido (33%); só aparecem os tokens que o grupo enxerga |
| 2 ou mais acima | não aparece |

A diferença de tamanho em torno da câmera cria **paralaxe**: ao andar, o fundo se move mais devagar. É isso que dá a sensação de altura. Os valores estão em `data/rules/floors.json`.

### Como se enxerga
1. No próprio andar: polígono de visão a partir do personagem, cortado pelas paredes e pelo alcance.
2. No andar de baixo: o polígono calculado com as paredes **de lá**, cruzado com as aberturas do andar de cima.
3. **Linha do olho**: um ponto do chão de baixo só é visível se a reta até ele passar por uma abertura. Com olhos a 1,6 m e 3 m entre andares, essa reta cruza o piso a 35% do caminho. Por isso, da ponte, não se vê o que está logo embaixo dela.
4. A regra é **simétrica**: se A vê B, B vê A. O cálculo sempre parte de quem está em cima.
5. Dois andares abaixo: a reta precisa passar pelas aberturas dos dois.
6. Quem está embaixo não revela o andar de cima: ele aparece translúcido inteiro, mas só com os tokens que o grupo enxerga pela abertura.

### Como se troca de andar
| Meio | Regra |
|------|-------|
| Escada, rampa | anda-se por cima; o foco muda no meio da passagem |
| Corda, parede de escalada | ação de exploração; no combate, gasta todo o movimento |
| Pular por uma abertura | permitido, com confirmação: na exploração, empurrar a borda por meio segundo pergunta se quer pular; ver queda |
| Ser empurrado | a ação Empurrar joga alguém numa abertura se sobrar **6 de Poder ou mais** depois da Reação |

**Queda**: uma Ameaça de 4 de Poder por andar, e o alvo perde 1 ação. Quem cai pode reagir com Aspectos de *esquivar* ou *andar*. Quem pula de propósito reage com uma Vantagem.

**Trocar o andar mostrado** (tecla `V` ou botão) não move ninguém: serve para mirar e planejar. Com o foco em cima, apontar para uma abertura já mira o andar de baixo.

Ninguém cai por acidente: andar não entra em abertura, o personagem para na borda. Quem pula cai no primeiro andar de baixo com chão naquele ponto.

Na exploração, entrar andando na ponta de uma ligação faz a travessia até a outra ponta, mais devagar em escada de mão, corda e escalada. Clicar num ponto de outro andar leva até lá pelas ligações.

## 4. Movimento
- **Exploração**: livre, com WASD ou clique no destino. Clicar num token do grupo o torna líder. Os companheiros andam pelo rastro do líder, a 1,6 m um do outro: contornam o que ele contornou, sobem as mesmas escadas e pulam onde ele pulou. Quem empaca refaz o caminho até o líder.
- **Colisão**: o token é um círculo. Toda peça que bloqueia é uma cápsula (segmento com raio): linha, círculo, porta ou a peça de `data/props/` com `wall`. Ao encostar, o token desliza ao longo dela.
- **Chão**: num andar de cima, o centro do token só pisa onde o andar fundido é opaco ([ADR-0019](decisoes.md#adr-0019)). O andar 0 e os de textura são chão em toda parte.
- **Correr**: segurar `Shift` leva de 7 para 12,5 quadrados por segundo. Correr faz barulho e encerra o modo furtivo. No combate, `Shift` só acelera a animação; a distância por ação é a mesma.
- **Combate**: aparece a **grade dinâmica**, com quadrados de 75 cm. O token comum ocupa 2 × 2. Regras em [docs/09](09-combate.md).

**Malha interna**: ao carregar, o mapa é dividido em células de 25 cm, que o jogador nunca vê. Uma célula é livre se tem chão e nenhuma parede a menos de um raio de token; mureta custa o dobro. Serve para achar caminhos (A*, que também atravessa as ligações) e para montar a grade: cada quadrado do combate são 3 × 3 células e fica bloqueado se a maior parte delas estiver em parede ou abertura.

Velocidades, raio do token, distância entre os seguidores, tempo de empurrar a borda e duração da queda estão em `data/rules/movement.json`.

**A grade é de todos os andares ao mesmo tempo**, alinhada entre eles. Na tela, só aparece no andar em foco, e mais forte perto de quem está agindo.

## 5. Névoa de guerra
| Estado | Aparência | O que aparece |
|--------|-----------|---------------|
| Visível agora | normal | tudo |
| Já explorado | escurecido | o cenário, sem inimigos |
| Desconhecido | couro quase preto | nada |

- A visão é **do grupo**: soma a de todos os personagens, cada um no seu andar.
- Alcance: 15 m de dia, 6 m em lugar `escuro`, mais com luz. O `escuro` e a luz chegam com o relógio, na F3-01.
- A visão e a memória usam a malha de 25 cm. A memória é um bit por célula em cada andar: num mapa de 60 × 40 m são cerca de 5 kB por andar, e vai para o save.
- A visão só é recalculada quando alguém muda de célula ou uma porta muda.
- A névoa vale para o andar em foco e os de baixo. Numa abertura, quem decide é a névoa do andar de baixo.
- Um inimigo aparece quando **qualquer parte** do token entra na visão, como no VTT.
- Portas vistas continuam desenhadas na memória.

Alcance e altura do olho estão em `data/rules/vision.json`; as cores do explorado e do desconhecido, com nomes da paleta, e o quanto a borda da névoa se espalha (`soften`, em metros), em `data/rules/floors.json`.

## 6. O editor de mapas
Uma cena do próprio jogo, aberta com `uv run zehenya --editor <id>`: abre `data/maps/<id>.json` ou começa um mapa novo de 60 × 40 m com esse id. O mapa é visto **exatamente** como no jogo, e o Tiled deixa de ser necessário. As teclas ficam na seção `editor` do `data/config/input.json`.

| Ferramenta | Tecla | Faz |
|------------|:---:|-----|
| Selecionar | V | clica e arrasta objetos, pontos de parede, centro e raio de círculos, pontas de ligação; à direita, troca o tipo da parede, abre, tranca ou liga a porta a uma alavanca, marca as tags da zona |
| Mover mapa | M ou botão do meio | desloca a vista |
| Parede | W | linha ponto a ponto ou círculo; porta, com dois pontos; a barra escolhe o tipo |
| Zona | Z | polígono ou círculo, com tags |
| Fundo | G | textura que cobre tudo, ilustração pronta ou nenhum (andar aberto) |
| Pincel | B | pinta texturas com borda suave, até 4 por andar; a borracha só apaga pincelada |
| Asset | A | lista do `data/props/`, como asset fixo ou objeto vivo |
| Ligação | L | clica numa ponta, troca de andar e clica na outra |
| Ponto | P | marca cama, trabalho, taverna, templo, praça e ronda, para a rotina dos NPCs ([docs/15](15-mundo-vivo-e-npcs.md)) |
| Andar | PageUp / PageDown, Ctrl+N | troca o andar em foco; cria um andar em cima, até 3 |
| Testar | F5 | joga o mapa da memória, no andar e no ponto que o editor mostra |
| Ver como jogador | F6 | liga e desliga a visão e a névoa a partir do mouse, no andar em foco, sem memória |

Também: Delete apaga; `,` e `.` giram 15°; `[` e `]` mudam o tamanho; H espelha; Enter ou clique direito termina uma linha; clicar no primeiro ponto a fecha. Ctrl+Z e Ctrl+Y desfazem e refazem. `Ctrl+S` grava o JSON de `data/maps/` ([docs/07](07-dados-e-conteudo.md#mapas)), o nome dos andares novos no `pt_br.json` e a máscara pintada em `assets/game/maps/<id>/`, com a linha no `CREDITS.csv`. Esc com mudanças não gravadas pede um segundo Esc.

**Como se monta um andar** está no §11, e os mapas dos jogadores, no §12.

## 7. O que se aproveita do VTT
São projetos em linguagens diferentes, então nada é copiado direto. Mas as regras dele são **funções puras com testes**, fáceis de portar para Python:

| No DiceTag | Vira | Observação |
|------------|------|------------|
| `utils/visibility.ts` | `domain/vision.py` | Mesmo algoritmo, com numpy, numa grade de células de 25 cm |
| `utils/fog-memory.ts` | `domain/vision.py` (`Explored`) | Mesma ideia de um bit por célula |
| `utils/walls.ts` | `domain/maps/walls.py` e editor | Alças, mover parede, distância para clicar |
| `state/fog.ts` | comandos do editor | Porta recebe o valor final, nunca "alternar" |
| `state/levels.ts` | estrutura dos andares | Lá são até 5; aqui, 3 |
| `utils/effects.ts` | efeitos por tag | Catálogo de formas montado por dados |
| `docs/regras/design-system.md` | [docs/05](05-arte-e-audio.md) | Couro, ouro e pergaminho |

Os casos dos `.spec.ts` viram casos dos testes em Python.

**O que é novo**: ver através dos andares. No VTT, a visão vale só para o andar em foco, e andares vizinhos só aparecem empilhados na vista isométrica.

**Worldbuilder's Dream**: o repositório não estava acessível quando este documento foi escrito. Só o visual foi aproveitado, pela descrição que existe no DiceTag.

## 8. Medições do experimento
15/12/2026, servidor Linux com processador Xeon de 2,3 GHz, sem placa de vídeo, mapa de 2880 × 1920 px com 3 andares e 21 tokens. Tempo por quadro (95%), desenhando na CPU:

| Resolução interna | 1 andar | 2 andares | 3 andares |
|-------------------|--------:|----------:|----------:|
| 1920 × 1080 | 11,9 ms | 20,8 ms | 25,2 ms |
| 1600 × 900 | 11,8 ms | 16,9 ms | 21,3 ms |
| 1280 × 720 | 7,5 ms | 11,8 ms | 15,2 ms |

O limite para 60 fps é 16,7 ms. A névoa é a parte mais cara: 60% do quadro com 3 andares em 1080p.

| Cálculo da visão, por personagem | 50 paredes | 150 paredes | 400 paredes |
|----------------------------------|-----------:|------------:|------------:|
| Python puro | 11 ms | 80 ms | 552 ms |
| numpy | 0,3 ms | 2,1 ms | 13,3 ms |

**Pelo `Canvas`** (F0-03): 16/12/2026, Windows 11, processador i7-14700 com placa integrada Intel UHD 770, janela de verdade, o mesmo mapa com 40 tokens e a névoa refeita a cada quadro. Tempo por quadro (95%), o pior de duas rodadas:

| Desenho | 1 andar | 2 andares | 3 andares |
|---------|--------:|----------:|----------:|
| Placa de vídeo, 1080p | 4,1 ms | 10,0 ms | 10,0 ms |
| CPU do SDL, 1080p | | | 39,8 ms |
| CPU do SDL, 720p | | | 19,4 ms |
| Desenho do experimento, CPU, 1080p, 21 tokens, sem janela | 9,5 ms | 17,4 ms | 22,3 ms |

**Conclusões**
- numpy é necessário, e a visão só é recalculada quando alguém se move ou uma porta muda.
- Desenhar na CPU em 1080p não basta para três andares. Pela placa de vídeo basta, mesmo numa integrada ([ADR-0011](decisoes.md#adr-0011)).
- Pela placa, cada andar é uma imagem só: o tamanho, o brilho e a transparência de cada profundidade são aplicados na hora de desenhar. O experimento, pela CPU, guardava cópias prontas e usava 449 MB.

## 9. Limitações e respostas
| Limitação | Consequência | Resposta |
|-----------|--------------|----------|
| Uma ilustração não sabe onde estão as paredes | Mudou a pintura, as paredes precisam ser refeitas | Preferir assets, que **trazem a própria colisão**; ilustrar só depois do rascunho jogável |
| O cenário fundido é fixo | Grama pintada não "queima" | Tudo que muda é objeto vivo ou efeito por cima |
| A grade pode poluir a ilustração | O cenário perde beleza no combate | Linhas finas, só no combate e perto de quem age |
| Paredes tortas não seguem quadrados | Um canto parece livre e está bloqueado | Quadrados pequenos; os bloqueados aparecem apagados; o editor mostra a grade |
| Tokens não mostram ação | Golpes podem parecer sem vida | Investida, tremor, efeitos por tag, som e retrato em destaque |
| Profundidade pode confundir | "Esse inimigo está em que andar?" | Brilho, tamanho e selo ▲ ▼ no token; ao selecionar, uma linha liga os dois |
| O tamanho muda com a profundidade | O ponto da tela não é o mesmo do mapa de baixo | Uma só função de conversão, usada por desenho e clique |
| Paredes não têm altura | Da torre, uma casa baixa esconde tudo atrás dela | Aceito na v1.0.0 |
| Imagens grandes pesam | Memória e repositório | WebP, teto de 4096 px, andar recortado ao que tem desenho |
| Estilos diferentes na mesma tela | Parece colagem | Guia visual, um bioma aprovado antes dos outros |

## 10. Perguntas em aberto
| Pergunta | Recomendação | Decidir até |
|----------|--------------|-------------|
| Placa de vídeo ou CPU? | Placa de vídeo; sem ela, a CPU do SDL ([ADR-0011](decisoes.md#adr-0011)) | decidido |
| Quanto a câmera vê de uma vez? | 40 × 22,5 m, com zoom de 70% a 150% (`data/rules/camera.json`) | decidido |
| A visão soma o grupo ou só o selecionado? | Soma; é mais gentil e igual ao VTT | decidido |
| O andar de cima aparece para quem está embaixo? | Sim, translúcido inteiro e sem tokens, salvo os vistos pela abertura | decidido |
| Empurrar alguém de um andar mata? | Em geral não: uma Ameaça de 4 de Poder por andar, e só com 6 de Poder sobrando | decidido |

## 11. Como um andar é montado
Motivos e comparação: [ADR-0012](decisoes.md#adr-0012).

| Ordem | Camada | Vai para | Exemplo |
|:---:|--------|----------|---------|
| 1 | **Fundo**: textura repetida ou ilustração | imagem fundida | grama, piso de pedra |
| 2 | **Pinceladas**: até 4 texturas por andar | imagem fundida | terra, folhas secas, musgo |
| 3 | **Assets fixos** | imagem fundida | rochas, tapetes, troncos |
| 4 | **Objetos vivos** | desenhados a cada quadro | baú, fogueira, água corrente |
| 5 | Tokens | a cada quadro | personagens |
| 6 | **Coberturas** | a cada quadro | copas, telhados |

**Fundir** é juntar as camadas 1 a 3 numa só imagem quando o mapa abre. No editor elas continuam separadas e editáveis. Na partida, o jogo desenha uma imagem por andar, tenha ela 10 ou 1.500 peças.

| Medição de 15/12/2026, 1080p, CPU | A cada quadro, soltos | Fundidos | Fundir, uma vez |
|---|---:|---:|---:|
| 100 assets | 3,9 ms | 1,0 ms | 21 ms |
| 400 assets | 8,2 ms | 1,0 ms | 34 ms |
| 1.500 assets | 23,0 ms | 1,0 ms | 66 ms |

### Pincéis
- A pincelada não grava pixels do mapa: grava **onde** cada textura aparece, numa máscara pequena (um ponto a cada 4 px), com um canal (R, G, B, A) por textura. Trocar a textura de grama atualiza todos os mapas.
- Texturas de 512 × 512 px que se repetem sem emenda.
- Formatos: redondo suave, redondo duro, irregular e borracha. Tamanho e força ajustáveis.
- A borracha só apaga pincelada ([ADR-0017](decisoes.md#adr-0017)). Para um andar de cima com buracos, monte-o sem fundo e pinte o chão, ou use uma ilustração com transparência.

### Assets
- Formatos aceitos: **PNG e WebP**, com transparência. O `check_assets.py --fix` converte para WebP.
- **Biblioteca**: o editor lista `data/props/`. Cada peça traz tamanho em metros, categoria, tipo de parede e tags, então já chega com colisão. Peça nova é uma linha nesses dados; arrastar arquivos para a janela fica para a `v1.1.0`.
- **Animados**: só WebP animado. O GIF perde as bordas suaves.
- 60 assets animados de 128 px custaram 0,9 ms por quadro. Limite: 60 por mapa, 24 quadros cada.

## 12. Mapas fixos e mapas dos jogadores
O arquivo é o mesmo. Muda onde fica e o que pode fazer.

| | Mapa do mundo | Mapa de jogador |
|---|---|---|
| Quem faz | Pedro, com `--editor` | qualquer jogador, pelo menu |
| Onde fica | `data/maps/`, no repositório | `Documentos\Zehenya Chronicles\mapas` |
| Entra no mundo | sim, ligado a um hexágono | não; joga-se à parte, como aventura avulsa |
| Assets | qualquer um | os do jogo e imagens próprias, só no computador dele |
| Missões e história | completas | encontros, tesouros e diálogos simples |
| Quando | Fase 1 | primeiro update, `v1.1.0` |

**Por que não na v1.0.0**: para uso próprio, um editor pode ter arestas. Para o público, pede tutorial, mensagens claras, proteção contra arquivos ruins e suporte. O que garante a chegada depois é decidido agora: formato único, validação e nenhum código dentro de mapas.

**Segurança ao abrir mapas de outros**: só JSON e imagens, nunca scripts; validação completa; limite de tamanho e de quantidade; nomes de arquivo conferidos, para um `.zip` não gravar fora da pasta.
