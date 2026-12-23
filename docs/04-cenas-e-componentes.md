# 04 — Cenas e componentes

## Cenas
| Cena | Mostra | Tarefa |
|------|--------|:----:|
| `title` | Novo jogo, continuar (o save mais recente), carregar, opções | F0-04 |
| `map_editor` | Ferramenta de produção, aberta com `--editor <id>` ([docs/14 §6](14-mapas-andares-e-visao.md#6-o-editor-de-mapas)) | F1-02 |
| `character_creation` | Aberta pelo Novo jogo: Cartão, Histórico, Temas e pontos, Defeitos, Habilidades (do Aspecto que começa no 3 ou 4), Magia, Mochila e Resumo, em abas; Sortear; um companheiro opcional ([docs/06 §12](06-sistemas-de-jogo.md#12-protagonista-e-criação)) | F2-03b |
| `exploration` | Mapa local, com os modos explorar, diálogo e combate. Abre pelo novo jogo, por um save, com `--map <id>` ou pelo F5 do editor (`map_test`, que não salva e volta ao editor com Esc) | F1-01 |
| `pause` | Menu do Esc na exploração: voltar, salvar, carregar, teclas (as da exploração e as do combate, que não tem pausa), sair para o título | F1-06 |
| `saves` | Espaços de save, para salvar ou carregar, com andar, tempo de jogo e data | F1-06 |
| `party` | Ficha em seis abas ([docs/06 §3](06-sistemas-de-jogo.md#a-ficha)), por cima da exploração: C abre na Ficha, I na Mochila. Na Evolução, Enter num espaço de Treino abre o que ele pode treinar, em colunas, e P gasta 1 PE nele, com pergunta; num Tema sem Objetivo, Enter escolhe o modelo, o alvo e o nome, e P marca 1 Avanço. A linha da Realização abre os passos dela, um por lista. Enter também põe pontos de barra, escolhe Formas e Habilidades e baixa Defeitos. Na Ficha, cada Aspecto mostra as Habilidades dele, e cada Tema, o Objetivo; com 4 ou 5 Temas, os cartões estreitam. Na Mochila, Enter põe o item no lugar de costume, Z e X numa mão, 1 a 6 na barra rápida, e G dá a outro do grupo; embaixo, as mãos e a barra (`QuickBar`) | F2-04d |
| `world_map` | Ilustração com hexágonos, rota, custo em períodos, clima e Influência | F3-03 |
| `journal` | Objetivos próprios, missões, prazos, rumores e crônica | F3-05 |
| `travel_event` | Ilustração, texto, escolhas e resultado | F3-05 |
| `shop` | Comprar, vender, encomendar | F3-07 |
| `camp` | Acampamento e Estadia: ações de cada personagem, rolagens e o que veio à noite | F3-03 |
| `death_roll` | Depois da luta, uma queda por vez: os dados da Rolagem de Morte, a escolha da Cicatriz (ou aposentar), a Herança e como o grupo acorda | F2-04c |
| `options` | Som, tela, teclas, texto e velocidade | F5-02 |
| `ending` | Final conforme o caminho e as escolhas | F3-08 |

O `SceneManager` guarda as cenas numa pilha: `push` abre um menu sobre o jogo, `pop` volta, `replace` troca o topo e `reset` troca a pilha inteira, como ao carregar um save. As cenas são pedidas pelo nome; quem sabe criar cada uma é o `app`, que as registra. As transições são componentes do motor.

## Controles padrão
O código usa só o nome da ação. As teclas ficam em `data/config/input.json` e podem ser trocadas nas opções. As do editor ficam na seção `editor` do mesmo arquivo ([docs/14 §6](14-mapas-andares-e-visao.md#6-o-editor-de-mapas)); as `menu_*`, na seção `menus`; as do combate e da Mochila (`quick_*`, `react_*`, `ability`, `surprise`, `aim_trait`), na seção `combat`.

Num campo de texto, como o nome do personagem, as letras viram texto e as teclas não fazem o de sempre: só Enter (termina), Esc (desfaz) e Backspace valem.

| Ação | Teclado | Mouse |
|------|---------|-------|
| `move_*` | WASD ou setas | Clique no destino |
| `zoom_in`, `zoom_out` | + e − | Roda do mouse |
| `look_up`, `look_down` | PageUp e PageDown | Selo ▲ ▼ do token |
| `confirm` | Enter, Espaço ou E | Botão esquerdo |
| `cancel` | Esc | Botão direito |
| `party` | C | Botão na tela |
| `inventory` | I | Botão na tela |
| `journal` | J | Botão na tela |
| `run` | segurar Shift | Botão na tela |
| `wait` | T | Botão na tela |
| `world_map` | M | Botão na tela |
| `inspect` | Tab | Passar o cursor. Na criação, passa da lista aos espaços (Temas, Defeitos, frases do Histórico) |
| `end_turn` | R | Botão na tela |
| `undo_move` | Backspace | — |
| `group_1` a `group_6` | F1 a F6. No combate, F1 a F4: Magia, Movimento, Interação e Estória | Clique na aba |
| `hand_left`, `hand_right` | Z e X: ações da mão no turno, Bloquear ou Aparar com ela na Reação; na Mochila, põe o item na mão | Clique na mão |
| `quick_1` a `quick_6` | 1 a 6: usa o item do espaço; na Mochila, põe o item no espaço | Clique no espaço |
| `react_dodge` | Shift: Esquivar, na Reação | Clique na linha |
| `react_resist` | R: Resistir, na Reação | Clique na linha |
| `ability` | G: na Reação, passa a vez de reagir a um aliado com Salvaguarda; na magia com área, liga o Engrandecer | Clique na linha do Engrandecer, na prévia |
| `surprise` | V: pede a Ação Surpresa, que entra na próxima brecha entre turnos; de novo, desiste | — |
| `choose_1` a `choose_3` | 1 a 3 | Clique na opção |
| `swap_aspects` | Q | Clique na linha do par, na prévia |
| `split` | F | Clique na linha da divisão, na prévia |
| `menu_prev`, `menu_next` | PgUp e PgDn | Clique na aba ou no retrato: passos da criação, personagem da ficha |
| `menu_random` | Ctrl+R | Sortear, na criação |
| `menu_give` | G | "Dar para", na Mochila |
| `menu_spend` | P | Gastar 1 PE no espaço de Treino ou no Objetivo, na Evolução |
| `story` | P: no combate, refaz com PE a rolagem que falhou | Clique na linha |

## Tela de combate
```text
┌──────────────────────────────────────────────────────────┐
│ Vez: SUA   já agiram: [Iara] [Lobo]             Rodada 2 │
│                                                          │
│     ilustração, com a grade fina perto de quem age, os   │
│     quadrados alcançáveis pintados e a área do golpe     │
│ ┌──────────────┐                 ┌─────────────────────┐ │
│ │ › Cortar     │                 │ Cortar · Cruzado 3  │ │
│ │   Perfurar   │                 │ com [Colérico 2] ▾  │ │
│ │   Mirar  ... │                 │ Poder 7 · Parc.+ 93%│ │
│ └──────────────┘                 └─────────────────────┘ │
│ [Magia][Movimento][Interação] ┌Z──┐ 1  2  3  4  5  6 ┌X──┐│
│                               │ ▣ │ ▪  ▪  ·  ·  ·  · │ ▣ ││
└──────────────────────────────────────────────────────────┘
```
**Regra de ouro**: antes de confirmar, o jogador vê a chance, o Poder e **cada tag que vai reagir**, com o motivo. É assim que ele aprende o sistema. A tela também mostra **distância, alcance, cobertura e andar**, sempre antes do clique. O movimento pode ser desfeito até a próxima ação.

**Ações**: as mesmas para todos ([docs/06 §4](06-sistemas-de-jogo.md#ações)). Embaixo, as duas mãos nas pontas e seis espaços de uso rápido no meio (`QuickBar`). Z e X abrem a lista da mão: os ataques do que ela segura (com escudo, primeiro Preparar defesa), depois Preparar defesa, Mirar, Empurrar, Furtar e Magia. De 1 a 6, o item do espaço: arma ou escudo vai para a mão na hora (Trocar a arma); o resto mostra Usar, Arremessar ou Armar. Magia, Movimento, Interação e Estória ficam nas abas, em F1 a F4. Na Estória, os Rótulos para mudar o mundo com 1 PE; os que esperam outro sistema aparecem apagados, com o motivo. Em Magia, primeiro a Forma, depois o Método; o `PowerSlider` escolhe o Poder antes de rolar. **Os dois Aspectos**: o par que mais soma já vem escolhido; Q passa ao próximo par que cabe (`▾`), e F troca a divisão do Poder quando um Aspecto do par aplica Condição. Furtar mira uma pessoa colada. A armadilha do grupo aparece no chão. **Vez livre**: no seu lado, clique em qualquer aliado que ainda não agiu. O turno fecha sozinho quando as ações acabam, contando as da Rapidez.

**Habilidades de gatilho** ([docs/06 §4](06-sistemas-de-jogo.md#habilidades)): à direita da barra, sempre à vista, a Ação Surpresa diz quem a faz e os usos (V). Na magia com área, a prévia mostra o Engrandecer e a área que fica (G). Quando uma rolagem do grupo dá Falha e há Segunda Chance ou PE, o painel da Reação pergunta, numa lista: Enter faz a opção marcada (de início, a Segunda Chance, que rola de novo o menor dado), P refaz tudo com PE e +5, Esc fica. O registro conta o Contra-Ataque, a Segunda Chance, a Ação Surpresa, a Salvaguarda, o PE e a Rolagem de Morte.

**Chefes** ([docs/09](09-combate.md#chefes)): com um chefe na área do golpe, B passa pelas Características Lendárias inteiras dele, e a prévia diz em qual o dano vai. O Defeito revelado aparece na prévia como uma soma. A armadilha do Covil tem a cor própria, e o registro conta o Covil, o desgaste, a quebra e o Defeito descoberto. Ao vencer, a mensagem diz o que foi saqueado.

O cursor mira: a área do golpe e os quadrados alcançáveis aparecem pintados, e a prévia muda com ele. Os números sobem do token atingido, os dados rolam no alto, à esquerda, e o registro, em cima, diz o motivo de cada combinação. Na vez dos outros, cada passo da IA espera a animação do anterior. O combate é um modo da exploração ([docs/02](02-arquitetura.md#combate-dentro-da-exploração)): sem pausa; salva sozinho ao começar, e não no meio. No fim, o painel do resultado lista o que cada um treinou, aprendeu ou alcançou (`growth_lines`); Enter fecha, e a ficha guarda. Se alguém caiu, ou o grupo perdeu, vem a cena `death_roll`.

### Reação
Quando um personagem do jogador é alvo, o painel da Reação abre no lugar do menu de ações, à esquerda, e a barra de baixo passa a ser a de quem reage. O jogo espera o tempo que for preciso; só os dados decidem ([ADR-0023](decisoes.md#adr-0023)).

```text
┌─────────────────────────────────────────────┐
│ Iara reage a Lobo 1: Ameaça 5               │
│   Z      Bloquear   recebe 5/3/2/0 · 2% ileso│
│ › X      Aparar     recebe 5/3/2/0 · 4% ileso│
│   Shift  Esquivar   recebe 5/4/3/- · 0% ileso│
│   R      Resistir                  recebe 4 │
│ Magia: nenhuma Forma do Grimório serve       │
└─────────────────────────────────────────────┘
 ┌Z──┐ 1  2  3  4  5  6 ┌X──┐
```
- Cada linha mostra a tecla: Z ou X bloqueia com o que a mão segura (com escudo, Bloquear; com arma, Aparar), Shift esquiva, R resiste. As setas e Enter, ou o clique, escolhem na lista; clicar numa mão da barra também bloqueia com ela. Contra a Mente e o Espírito, só R. A opção que não cabe fica apagada, e o motivo aparece embaixo ([docs/09](09-combate.md#reação)).
- Cada opção diz quantos Níveis se recebem em falha, parcial, sucesso e crítico, e a chance de sair ileso; já conta o cansaço da Reação. O foco começa na última Reação, se ainda cabe, ou na sugerida, e a barra marca a mão dela.
- **Salvaguarda**: se um aliado perto tem a Habilidade, uma linha a mais oferece G. Com G, a barra e as linhas passam a ser as dele, sem Esquivar; G de novo passa a outro ou devolve.

## Catálogo de componentes
Consulte antes de criar. Componente novo entra nesta tabela no mesmo commit. A coluna "Tarefa" diz quando ele nasce; marque ✓ quando existir.

### Motor (`engine/`)
| Componente | Faz | Reutilizado em | Tarefa | ✓ |
|------------|-----|----------------|--------|---|
| `Canvas` | Única porta de desenho: abre a janela; desenha imagens com recorte, escala, giro, espelho, cor, transparência e multiplicação (névoa) pela placa de vídeo; linhas e retângulos, como as paredes e alças do editor | Todas | F0-03 | ✓ |
| `SceneManager`, `Scene` | Pilha de cenas, pedidas pelo nome, com argumentos se for o caso | Todas | F0-04 | ✓ |
| `InputMap` | Tecla, clique e roda → ação, por seção (jogo e editor); `ctrl+` só com Ctrl; o movimento do mouse vira `point` e o botão solto, `release`; `held` diz se a tecla da ação está apertada | Todas | F0-04 | ✓ |
| `Viewport` | 1920×1080 → janela, com bordas. É a opção `logical_size` do `Canvas` | Todas | F0-04 | ✓ |
| `AssetStore` | Acha imagem, animação e fonte pelo id, nas camadas `game` e `placeholder`; guarda; libera o mapa anterior (`forget`); recarrega o que mudou no disco (`--watch-assets`). Grava a máscara que o editor pintou, com a linha no `CREDITS.csv` O tamanho na tela é dado no desenho | Todas | F0-04 | ✓ |
| `Camera` | Segue, zoom, limites e conversão tela ↔ mapa por andar. O tremor entra com o `Tween` | Exploração, mapa-múndi, editor | F1-01 | ✓ |
| `FloorRenderer` | Andares com paralaxe, cor e transparência por distância ao foco (`data/rules/floors.json`) | Exploração, editor | F1-01 | ✓ |
| `FloorBaker` | Funde fundo, pinceladas e assets fixos numa imagem, pela CPU, ao abrir o mapa; no editor, só o pedaço que mudou; diz que células de 25 cm são opacas | Abrir mapa, editor, `check_content` | F1-01 | ✓ |
| `brush` | Pinta pesos na máscara de pincelada: redondo suave, redondo duro, irregular e borracha | Editor | F1-02 | ✓ |
| `AnimatedImage` | WebP animado, tocado por `dt`; imagem parada é uma animação de um quadro | Objetos vivos, efeitos | F1-02 | ✓ |
| `TokenSprite` | Retrato num círculo, sombra, borda lisa ou dentada, anel de selecionado; cinza fora de ação | Mapa, ordem de turno, ficha, diálogo | F1-03 | ✓ |
| `TokenMarks` | O quadrado branco que a cor pinta (barra do Limite, pontos das Condições) e os selos ▲ ▼ de quem está em outro andar | Combate | F2-02 | ✓ |
| `Tween` | Interpola valores com `dt` e uma curva; muda de destino sem salto | Coberturas, balanço do token; investida e tremor no combate | F1-03 | ✓ |
| `FogRenderer` | Névoa e memória de cada andar: um ponto por célula, desfocado e esticado com filtro linear (`Canvas.load(smooth=True)`), que multiplica a tela como um `Sprite` | Exploração, editor | F1-04 | ✓ |
| `GridOverlay` | Quadrados cheios ou só com borda, como `Sprite` do andar: a grade perto de quem age, onde se anda, a área do golpe, o chão em chamas | Combate, editor | F2-02 | ✓ |
| `ShapePainter` | Caminho e área de visão | Combate, editor | F3-02 | |
| `EffectPlayer` | Efeitos por tag, montados por dados (`data/ui/combat.json`): uma imagem branca pintada, que cresce e some, ou um feixe de um ponto a outro | Combate, terreno, eventos | F2-02 | ✓ |
| `DaylightTint` | Cor da hora e da estação sobre o mapa | Exploração, mapa-múndi | F3-01 | |
| `AudioPlayer` | Música, ambiente e efeitos, com volumes separados | Todas | F5-04 | |

### Interface (`ui/`)
| Componente | Faz | Reutilizado em | Tarefa | ✓ |
|------------|-----|----------------|--------|---|
| `Theme` | Cores da paleta e fontes por papel (`title`, `ui`, `reading`…) | Todos | F0-04 | ✓ |
| `Panel` | Moldura de 9 partes | Todos os menus | F0-04 | ✓ |
| `Label` | Texto com quebra e cor da paleta | Todos | F0-04 | ✓ |
| `MenuList` | Lista com foco, teclado e mouse; opção indisponível apagada, com o motivo; escolhida com • e ouro; nota à direita; colunas; fonte por papel; `move_to` muda o lugar sem refazer a lista | Título, diálogo, itens, loja, editor, criação, ficha | F0-04 | ✓ |
| `TextField` | Campo de uma linha: digita, apaga, Enter termina e Esc volta ao texto de antes; vazio, mostra a dica | Criação, nomes da Evolução | F2-03b | ✓ |
| `DialogueBox` | Retrato, nome, fala e escolhas (um `MenuList`), embaixo da tela; recebe o texto pronto e devolve a escolha | Diálogo, eventos | F1-05 | ✓ |
| `LimitBar` | Uma linha: o nome e, à direita, Corpo, Mente e Espírito, cada um com o número e uma barra fina do que resta; diz que barra está sob o cursor, e o `Tooltip` lista as Condições | Combate, ficha | F2-02 | ✓ |
| `PowerSlider` | Quanto Poder usar na magia, com a Mana gasta e o Espírito que sobra | Combate, acampamento | F2-02 | ✓ |
| `ProgressPips` | Marcos e usos de Kit, com o número ao lado | Ficha, diário, mochila | F2-03b | ✓ |
| `TagChip` | Pílula com ícone (se houver) e nome; a explicação vai no `Tooltip` (`hit`) | Combate, ficha, inspeção, criação | F2-03b | ✓ |
| `Tooltip` | Explicação sob foco, sem sair da tela | Todos | F2-02 | ✓ |
| `ConfirmDialog` | Pergunta e Sim/Não no meio da tela; foco começa no não, e Esc responde não | Saves, viagem, missões | F1-06 | ✓ |
| `GridPicker` | Grade de ícones com foco, escolha (moldura de ouro), selo de sugerido e busca por nome | Criação, inventário, loja, biblioteca de assets | F2-03b | ✓ |
| `AspectList` | Aspectos de um arquétipo, que ‹ › trocam, com o Nível, a escolha e uma nota ("par") | Ficha, criação | F2-03b | ✓ |
| `ThemeCard` | Tema: nome, Aspectos e Defeito com o Nível e, embaixo, a linha do Objetivo; diz a linha sob o cursor | Ficha, criação, combate | F2-03b | ✓ |
| `LevelDiamond` | Número do nível num losango (`ui/diamond`, pintado): dourado, vermelho ou apagado | Ficha, criação | F2-03b | ✓ |
| `TabBar` | Abas com filete dourado na ativa; fonte por papel; iguais se os nomes cabem, senão cada uma da largura do nome | Magia, Movimento e Interação no combate, ficha, opções | F2-02 | ✓ |
| `QuickBar` | Duas mãos nas pontas e seis espaços no meio: tecla, ícone, nota no canto, legenda em cima, moldura dourada no marcado, cinza com motivo | Combate, Mochila | F2-03c | ✓ |
| `DiceTray` | 2d12 e 3d6 rolando, com a conta e a faixa | Combate, eventos, Sorte, Morte | F2-02 | ✓ |
| `ChallengeBar` | Nível do Desafio caindo e o prazo | Exploração, viagem, eventos | F3-02 | |
| `ItemCard` | Carta de Item: imagem, nome, descrição, Rótulos (`TagChip`, com o modo de cada um) e usos. O Limite do item entra quando itens se estragarem | Mochila, loja, saque, criação | F2-03b | ✓ |

### Apresentação (`presentation/`)
| Componente | Faz | Reutilizado em | Tarefa | ✓ |
|------------|-----|----------------|--------|---|
| `GameContext` | Estado, portas e serviços entregues à cena, com o `InputMap` | Todas | F0-06 | ✓ |
| `CharacterView` | Personagem do domínio → `TokenSprite`, com o balanço do passo e a queda; o token sem anel é o retrato do diálogo | Exploração, ficha, criação, loja, diálogo | F1-03 | ✓ |
| `MapView` | Mapa do domínio → andares fundidos; por cima de cada um, portas, objetos vivos (usados com a outra imagem), tokens e coberturas que somem com o grupo embaixo; o chão de cada andar para o movimento e a visão; a névoa no andar em foco e nos de baixo | Exploração, editor | F1-01 | ✓ |
| `EventAnimator` | Evento do domínio → animação, em fila e por `dt`: passo, investida, tremor, queda, números, efeitos e o registro; o som entra com o `AudioPlayer` | Combate, terreno | F2-02 | ✓ |
| `item_card` | Item do domínio → `ItemCard`: Rótulos com o modo, espaço e usos (`presentation/item_view.py`) | Criação, ficha, loja, saque | F2-03b | ✓ |
| `growth_lines` | O que cresceu (`Growth`) → uma linha por personagem: Sucessos, Aspecto que subiu, Forma, Nível (`presentation/growth_view.py`) | Resultado da luta, ficha; Desafios e Acampamento | F2-04 | ✓ |
| `ActionPreview` | Prévia do domínio → linhas do painel: Poder, chances, média, distância, cobertura, andar e o motivo de cada tag que reage | Combate, testes em eventos | F2-02 | ✓ |

### Peças do mapa
Objetos do mapa são montados com peças, no editor, sem classe nova:

| Peça | Dados | Exemplos |
|------|-------|----------|
| `Picture` | imagem, giro, tamanho, andar | tudo que aparece |
| `Collider` | círculo ou polígono, com tipo de parede | tronco, mesa, pedra |
| `Cover` | cai para 17% de opacidade com alguém embaixo, aliado ou inimigo à vista | copa, telhado |
| `Interactable` | `use` e `used_image` do prop, `text_key` do objeto ([docs/14 §2](14-mapas-andares-e-visao.md#portas-baús-e-alavancas)) | baú, alavanca |
| `Tagged` | tags | barril `inflamável`, poça `água` |
| `Dialogue` | id do diálogo, no morador de `data/npcs/` | NPC |
| `Container` | tabela de itens | baú, corpo |
| `Transition` | mapa e ponto de chegada | porta, saída |
| `FloorLink` | andar e ponto de chegada, custo | escada, corda, alçapão |
| `SoundZone` | som, raio | cachoeira, taverna |
| `EncounterTrigger` | id do encontro | emboscada |
| `Conditional` | condição de existência | ponte caída, NPC de missão |

Barril que explode é `Picture` + `Collider` + `Tagged`. O comportamento vem das combinações de tags.

## Estados de cada tela
Toda tela com dados prevê **vazio** ("Nenhuma missão ainda. Converse com os moradores."), **cheio** (lista com rolagem) e **indisponível** (a opção aparece apagada, com o motivo).

## Acesso
- Foco sempre visível; tudo acessível pelo teclado.
- Nenhuma informação só por cor: tags têm ícone e nome; alvo válido tem contorno e símbolo.
- Texto em dois tamanhos; velocidade das animações em 1×, 2× e 4×; tremor de tela desligável.
