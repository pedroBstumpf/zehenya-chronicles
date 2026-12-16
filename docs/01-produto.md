# 01 — Produto

Base: o GDD "Crônicas de Zehenia" (16/10/2026), o brief em Pygame e a mudança de direção visual (ambos de 15/12/2026). Onde divergem, vale este documento.

## Proposta
Você é um camponês comum, sem profecia nem sangue nobre. Conta a própria história, reúne companheiros, viaja por um mapa de hexágonos e decide como enfrentar o mal que dorme dentro do planeta. O combate é por turnos, no mesmo mapa em que se explora, numa grade que só aparece na luta. Parece uma mesa virtual de RPG que ganhou vida: cenários ilustrados em andares sobrepostos, névoa de guerra e tokens. Não há classes: cada personagem é a soma de seus **Aspectos**, e o cenário também tem tags que reagem ao que você faz.

**Público**: fãs de RPG tático que sentem falta, nos videogames, da liberdade de uma mesa de RPG.

**Fantasia central**: qualquer pessoa, com vontade suficiente, pode vencer um mal absurdo, do jeito que escolher.

## Pilares
Toda decisão reforça ao menos um pilar. Se não reforça nenhum, fica de fora.

1. **Liberdade de mesa**: o jogador define o objetivo e o mundo responde.
2. **Tags que se combinam**: poucas regras, muitas soluções. Fogo queima grama, água apaga fogo, raio corre pela água.
3. **Um mundo vivo**: pessoas, animais e caravanas têm rotina e se encontram, com ou sem o jogador. Dia, noite e estações mudam o que cada um faz.
4. **Tática no próprio mapa**: o terreno que você explora é o campo de batalha, com andares acima e abaixo.
5. **Aventura em grupo**: companheiros com personalidade, sempre juntos.

**Tom**: fantasia confortável e bonita, com uma ameaça silenciosa por baixo.

## Ciclo de jogo
```mermaid
flowchart LR
  A[Definir um objetivo] --> B[Viajar no mapa-múndi]
  B --> C[Explorar, conversar, lutar]
  C --> D[Evoluir Aspectos e grupo]
  D --> A
  E((Mundo vivo:<br/>eventos, prazos, Influência)) -.interrompe.-> B
  E -.interrompe.-> C
```

## Escopo da v1.0.0
Um jogo completo, com começo, meio e finais, de **5 a 8 horas** por partida. Em 16/12/2026 o conteúdo foi cortado pela metade, a pedido do Pedro, para o jogo sair antes. As quantidades são o teto de produção: aumentar uma exige diminuir outra.

| Conteúdo | Quantidade | Como a produção fica viável |
|----------|-----------:|------------------------------|
| Hexágonos no mapa-múndi | 19 (raio 2) | 3 regiões abertas e a Terra Corrompida |
| Locais feitos à mão | 8 | 2 por região, com 1 a 3 andares cada |
| Andares de mapa | cerca de 22 | 16 nos locais e 6 nos mapas de encontro. Montados no editor; cerca de 4 têm ilustração própria |
| Mapas de encontro | 6 modelos | 2 por região aberta, com variação de objetos, inimigos e clima |
| Companheiros prontos | 4 | NPCs com Nível, história e Questline próprios. O jogador também pode **criar** os seus. Grupo de 2 a 5, contando o protagonista |
| Aspectos | 72, oito por arquétipo | Lista no [docs/06 §3](06-sistemas-de-jogo.md#lista-de-aspectos); mais 30 Defeitos |
| Formas de ação | 8 | Genéricas: mudam conforme o Aspecto |
| Habilidades | 29 | As do livro, nos Níveis 3 e 6 do Aspecto |
| Inimigos | 12 | 4 por região aberta. A tag `corrompido` cria as versões do fim do jogo |
| Chefes | 4, e 1 menor | 3 tenentes com 2 Fases, o final com 3, e o Minotauro |
| NPCs com nome | 30 | Rotina por tags de costume ([docs/15](15-mundo-vivo-e-npcs.md)) |
| Grupos que viajam | 20 | Caravanas, rebanhos, matilhas, bandos e patrulhas |
| Regras de encontro entre grupos | 12 | Geram situações sem escrever cada uma |
| Eventos escritos | 16 | 4 por região aberta e 4 gerais |
| Eventos de mundo | 5 | Alteram regiões, preços e caminhos |
| Missões secundárias | 10 | Formam 7 Questlines: 3 de região, com 2 missões cada, e 4 pessoais |
| Promessas | 8 | Escolhas de diálogo, com consequência |
| Rótulos que o jogador aplica | 12 | Usam o mesmo motor de tags |
| Rótulos de Background | 18 a 24 | Uma vantagem de regra cada |
| Posses | 2 montarias, 3 casas, 3 lojas | Uma casa e uma loja por assentamento aberto |
| Caminhos para o final | 3 | Herói, Guardião e Nêmesis, sobre a mesma espinha ([docs/08](08-mundo-e-narrativa.md#estrutura-da-história)) |

**Mundo semiaberto** quer dizer: depois da introdução, três regiões podem ser visitadas em qualquer ordem. As missões e o Nível dos inimigos, visível no mapa, orientam o jogador. A quarta região, a Terra Corrompida, abre quando um dos caminhos avança.

### Fora da v1.0.0
| Item do GDD | Motivo | Situação |
|-------------|--------|----------|
| Multiplayer | Dobra o custo de quase todo sistema | Depois da v1.0.0 ([ADR-0007](adr/0007-um-jogador.md)), decidido pelo Pedro em 15/12/2026 |
| Caminhos Governante, Mercador e Clérigo | Cada um pede sistemas próprios (exército, economia, divindades) | Candidatos a updates |
| Voo, mergulho e parkour livre | Exigem física de altura | A v1 tem até 3 andares, escadas, escalada, pulo e queda |
| Mapas criados por jogadores | Pedem tutorial, proteção e suporte | Primeiro update, `v1.1.0` ([docs/14 §12](14-mapas-andares-e-visao.md#12-mapas-fixos-e-mapas-dos-jogadores)) |
| Dublagem | Custo | Sem previsão |
| Escolha livre de qualquer hexágono inicial | Cada início pede introdução própria | A v1 oferece 3 pontos de partida |

## Glossário
| Termo | Significado |
|-------|-------------|
| Tag | Palavra com efeito em regra: `fogo`, `inflamável`, `molhado` |
| Aspecto | O que um personagem sabe, faz ou tem. Vem de uma lista. Nível de 1 a 6. Até dois entram em cada rolagem |
| Defeito | Aspecto negativo de um Tema. Começa no Nível 2 e subtrai sozinho quando a situação o chama |
| Costume | Tag só de NPC que define o que ele faz em cada hora e estação |
| Grupo | Caravana, rebanho, matilha, bando ou patrulha: um token que viaja pelo mundo |
| Renome | Até onde vai a fama de alguém, de 1 (Grupo) a 6 (Mundo) |
| Postura | Como cada cidade, facção e espécie vê um personagem, de −6 a +6 |
| Laço | Relação entre dois personagens, de −6 a +6. Soma na rolagem |
| Furtividade | Condição com o Poder de quem se escondeu. Para achar, é preciso Poder igual ou maior |
| Background | 3 Rótulos que contam o passado do protagonista |
| Grade dinâmica | Quadrados de 75 cm que aparecem no combate. Um token comum ocupa 2 × 2 |
| Marca | Herói, Guardião ou Nêmesis: o que a forma de vencer cada região deixa na história |
| Rumor | Notícia de algo que aconteceu longe do jogador |
| Tema | Um dos grandes assuntos do personagem: **3 Aspectos, 1 Defeito, 1 Objetivo e 2 Treinos**. Começa com 3, até 5 |
| Treino | Evolução de um Aspecto por Sucessos (SA) até o necessário (SN = Nível atual × 6). Dois por Tema |
| Marco | Passo de um Objetivo (6) ou de uma Promessa (5) |
| Realização | Completar um Objetivo: o Tema muda ou nasce outro |
| Limite | Quantos Níveis de Condição negativa se aguenta: 12 em Corpo, Mente e Espírito no começo, e mais 2 pontos por Nível. Quando um chega a 0, vem a Rolagem de Morte |
| Condição | Rótulo temporário com Nível, positivo ou negativo: `Corte no Braço 3`, `Abençoado 2` |
| Mana | Energia da magia. Cada ponto de Poder usado numa magia vira 1 de `Drenado`, que desconta do Espírito |
| Nível do personagem | Medida do jogo, não do livro. Começa em 1 e termina perto do 6 ou 7. Sobe com XP = Nível × 10. O da party é a média |
| XP | Ganha-se 5 por missão, Realização, Promessa, Questline ou Ato, e, por Treino, o Nível que o Aspecto alcançou |
| Reação | Resposta de quem é atacado. Cada ponto de Poder anula 1 Nível da Ameaça. Cada Reação a mais na rodada perde 2 |
| Teste de tempo | Marcador que o jogador para na faixa clara ao reagir. Muda a chance da Reação. Pode ser desligado |
| Combinação de tags | Regra em dados: uma tag encontra outra e algo acontece, como `fogo` e `inflamável` |
| Ponto de Estória (PE) | No máximo 2. Acelera a evolução, cria um Rótulo no mundo ou refaz uma rolagem |
| Promessa | Palavra dada a alguém, com 5 marcos. Cumprir: Laço +2, 1 PE, 5 de XP e uma recompensa. Abandonar: Laço −2 |
| Questline | Sequência de missões com começo, meio e fim |
| Poder | Soma dos modificadores de uma rolagem |
| Poder final | O Poder depois do resultado dos dados, mais os itens que reforçam. Cada ponto é 1 Nível de Rótulo |
| Desafio | Obstáculo de Nível 4 a 24, vencido pela soma do Poder do grupo |
| Rolagem de Sorte | 3d6, cada um valendo −2, 0 ou +2. Para o que depende do acaso |
| Cicatriz | Marca de quem quase morreu: um preço, uma força e 1 PE |
| Forma de ação | Como um Aspecto age no mapa: golpear, projetar, espalhar… |
| Habilidade | Talento do livro ligado a um Aspecto nos Níveis 3 e 6: Rapidez, Precisão, Contra-Ataque… |
| Vantagem | +2 por passo de diferença; Desvantagem, −2 |
| Região | Grupo de hexágonos com um bioma |
| Andar | Uma das imagens sobrepostas de um mapa. Há 3 m entre dois andares |
| Abertura | Parte transparente de um andar, por onde se vê e se cai |
| Token | Peça redonda que representa personagem, criatura ou objeto |
| Arquétipo | Uma das 9 listas de Aspectos (Guerreiro, Mago…). Organiza a escolha; não é classe |
| Caminho | Objetivo final escolhido na história (Herói, Guardião, Nêmesis). Diz **como o jogador quer resolver a ameaça**. Não é classe e não depende do arquétipo |
| Local | Lugar feito à mão dentro de um hexágono |
| Período | Um quarto do dia: manhã, tarde, noite, madrugada |
| Influência | Força do vilão no mundo, de 0 a 100 |

## Jornada principal
1. Criar o personagem: aparência, Background, 3 Temas com 3 Aspectos, 1 Defeito e 1 Objetivo cada, pontos da Idade e ponto de partida.
2. Viver a introdução na região inicial e recrutar o primeiro companheiro.
3. Abrir o mapa-múndi, escolher um destino e viajar, com eventos no caminho.
4. Chegar a um local, conversar, aceitar uma missão com prazo e lutar usando o terreno.
5. Evoluir Aspectos, equipar o grupo e ver o mundo mudar.
6. Seguir um dos três caminhos até a Terra Corrompida e o final.

## Requisitos funcionais
| ID | Requisito | Fase |
|----|-----------|:----:|
| RF-01 | Explorar mapas com movimento livre, colisão, andares, campo de visão e névoa | 1 |
| RF-02 | Interagir com objetos e conversar com NPCs, com escolhas condicionais | 1 |
| RF-03 | Lutar por turnos, em grade dinâmica, no mapa da exploração | 1 |
| RF-04 | Combinar tags de personagens, itens e terreno, com a prévia do resultado | 1 |
| RF-05 | Criar o protagonista por Aspectos, com retrato, borda e cor | 1 |
| RF-06 | Evoluir por Treinos, Objetivos, Promessas e Quase Morte | 1 |
| RF-07 | Salvar e carregar em 3 espaços, mais salvamento automático | 1 |
| RF-16 | Ver moradores seguirem a própria rotina conforme a hora | 1 |
| RF-18 | Esconder-se e ser percebido, conforme luz, som e visão | 1 |
| RF-19 | Ganhar e perder Renome e Postura com cidades, facções e espécies, com consequências | 1 |
| RF-20 | Criar o passado do protagonista com Rótulos de Background | 1 |
| RF-21 | Marcar Objetivos próprios e fazer Promessas, no diário | 2 |
| RF-23 | Subir de Nível, aumentar as barras e gastar Pontos de Estória | 1 |
| RF-24 | Alcançar um Limite, passar pela Rolagem de Morte e carregar Cicatrizes e Heranças | 1 |
| RF-25 | Acampar e passar dias na cidade com ações por personagem: treinar, tratar, criar, reunir informações | 2 |
| RF-22 | Comprar montarias, casas e lojas | 2 |
| RF-08 | Viajar pelo mapa-múndi, gastando períodos do dia | 2 |
| RF-09 | Encontrar eventos aleatórios com escolhas e consequências | 2 |
| RF-10 | Aceitar, cumprir, falhar e perder missões com prazo | 2 |
| RF-11 | Criar companheiros ou recrutar NPCs prontos, e controlá-los no combate | 2 |
| RF-12 | Usar itens, equipamentos e lojas | 2 |
| RF-13 | Ver dia, noite, estação, clima e Influência alterarem o mundo | 2 |
| RF-17 | Encontrar caravanas, animais e criaturas que viajam e interagem sozinhos, e ouvir rumores do que houve longe | 2 |
| RF-14 | Chegar ao final por três caminhos | 3 |
| RF-15 | Configurar volume, tela, teclas, tamanho do texto e velocidade | 4 |

## Requisitos não funcionais
| ID | Requisito | Meta | Como medir |
|----|-----------|------|------------|
| RNF-01 | Fluidez | 60 fps; 95% dos quadros em até 16,7 ms, a 1920×1080, com 3 andares, névoa e 40 tokens | `tools/perf.py` |
| RNF-02 | Abrir o jogo | Tela de título em até 5 s | `tools/perf.py` |
| RNF-03 | Trocar de mapa | Até 1 s | `tools/perf.py` |
| RNF-04 | Salvar | Até 200 ms, sem perder o save se o jogo fechar no meio | Teste automático |
| RNF-05 | Compatibilidade | Saves desde a v0.2.0 abrem na v1.0.0 | Teste com saves guardados |
| RNF-06 | Legibilidade | Tokens, textos e ícones legíveis em 720p, 1080p e 1440p, em qualquer zoom | Conferência visual |
| RNF-09 | Memória | Até 1 GB com o maior mapa aberto | `tools/perf.py` |
| RNF-07 | Acesso | Tudo jogável só com teclado; nenhuma informação só por cor | Checklist da F4-02 |
| RNF-08 | Distribuição | Um `.zip` para Windows, até 300 MB, sem instalar Python | Build da F0-02 e da F4-03 |

**Alerta** (15/12/2026): no experimento com andares, o desenho pela CPU levou 25,2 ms em 1080p com 3 andares, acima da meta. Por isso a forma de desenhar é a primeira prova técnica do projeto, na F0-03 ([docs/14 §8](14-mapas-andares-e-visao.md#8-medições-do-experimento)).

## Decisões em aberto
Cada uma tem prazo. As do mapa estão no [docs/14](14-mapas-andares-e-visao.md#10-perguntas-em-aberto).

**Já decididas pelo Pedro em 15/12/2026**: o nome é Zehenya; o repositório é público; o multiplayer fica para depois da v1.0.0; cenários com tokens e andares; regras do VTT adaptadas, com Aspectos de lista em 9 Árvores de Habilidades; mapa-múndi hexagonal; caminhos Herói, Guardião e Nêmesis; mapas montados com pincel, assets e ilustrações pontuais; mapas de jogadores na `v1.1.0`. **Em 16/12/2026**: NPCs com rotina por tags de costume; um Defeito por Tema; um Aspecto evoluído por vez; escopo reduzido; grade dinâmica no combate; Renome; Furtividade; protagonista camponês com Background; posses; começar com Guerreiro, Ladrão e Feiticeiro (depois, os 9); Nêmesis fica na v1.0.0; **o livro Estória é a referência das regras** ([docs/17](17-estoria-no-jogo.md)).

| Pergunta | Recomendação | Decidir até |
|----------|--------------|-------------|
| Revisar a lista de 72 Aspectos e 30 Defeitos; escrever os Backgrounds | O Pedro. Listas no [docs/06 §3](06-sistemas-de-jogo.md#3-aspectos-temas-e-defeitos) | **F1-10** |
| **Quanto custam montarias, casas e lojas?** Itens já têm fórmula | O Pedro decide, com a conta de ganho por hora em mãos | **F2-06** |
| `madrugador` é quem fica acordado até tarde ou quem acorda cedo? | Dois costumes: `notívago` e `madrugador` ([docs/15 §2](15-mundo-vivo-e-npcs.md#2-tags-de-costume)) | F1-06 |
| Quem é o vilão e por que está preso? | Definir em uma página, com o segredo que o jogador descobre | F2-07 |
| Por que o camponês sai de casa? | Um acontecimento na vila inicial, igual para todos, com reações ao Background | F1-12 |
| Quem são os 4 companheiros prontos? | Um por faixa de Nível ([docs/06 §8](06-sistemas-de-jogo.md#8-companheiros)), cada um com uma Questline pessoal | F2-05 |
