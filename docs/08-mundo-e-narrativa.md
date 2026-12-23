# 08 — Mundo e narrativa

## Premissa (do GDD)
Zehenya é um mundo medieval em que todos usam alguma magia. Os deuses sumiram e deixaram poucos escritos. Uma entidade presa no interior do planeta usa sua influência para espalhar guerra e corrupção enquanto tenta se erguer. O povo não sabe; sábios reclusos e a elite guardam o segredo.

**O protagonista** é um camponês comum, com o passado que o jogador escolher ([docs/06 §12](06-sistemas-de-jogo.md#12-protagonista-e-criação)).

**Tema**: uma pessoa qualquer, com vontade verdadeira, pode mudar o mundo. Para o bem ou para o mal.

Estes documentos ficam num repositório público. Detalhes que seriam spoiler para os jogadores podem ficar fora dele ([ADR-0008](decisoes.md#adr-0008)).

## Mapa-múndi
19 hexágonos: um centro e dois anéis (1 + 6 + 12). Coordenadas axiais (`q`, `r`). Os hexágonos aparecem como linhas discretas sobre uma ilustração do mundo. Nos mapas locais, a grade só aparece no combate ([ADR-0003](decisoes.md#adr-0003)).

| Região | Hexágonos | Nível dos inimigos | Acesso | Locais feitos à mão |
|--------|----------:|:------:|--------|---------------------|
| Floresta | 6 | 1–2 | aberta | vila, bosque sagrado |
| Planície | 6 | 2–4 | aberta | cidade, forte em ruínas |
| Montanha | 5 | 3–5 | aberta; passagens fecham no inverno | aldeia mineira, mina |
| Terra Corrompida | 2 | 6–7 | abre com um caminho no ato 3 | cratera, descida ao interior |

Cada hexágono tem: região, terreno, Nível, local **ou** modelo de encontro, caminhos bloqueados e o que já se descobriu. Os 11 hexágonos sem local usam os modelos de mapa (`docs/07`).

**Pontos de partida**: vila da Floresta, cidade da Planície ou aldeia da Montanha.

**As regiões têm dificuldade própria, e a ordem é livre.** O que guia o jogador são as **missões e os rumores**, que levam aos poucos da Floresta à Planície e à Montanha. Nada impede ir antes: o mapa avisa, e o risco é do jogador. Os tenentes acompanham a party, então a história funciona em qualquer ordem.

### Viajar
1. O jogador escolhe o destino e vê a rota, os períodos que ela gasta e o Nível dos inimigos, comparado ao da party.
2. Estrada custa 1 período por hexágono; terreno difícil, 2. O clima pode somar 1.
3. Ao entrar num hexágono, vem primeiro **quem está lá**: caravana, rebanho, bando ([docs/15 §6](15-mundo-vivo-e-npcs.md#6-encontros-que-acontecem-sozinhos)). Se não houver ninguém, uma **Rolagem de Sorte** decide: −4 ou −6 traz um evento ruim (15%); +4 ou +6, um bom (15%); no meio, nada.
4. Hexágono vizinho fica visível; os demais mostram só o terreno até serem visitados ou citados por alguém.
5. **Obstáculo no caminho é um Desafio** ([docs/06 §9](06-sistemas-de-jogo.md#desafios)): Nível pelo terreno, mais 1 ou 2 por clima ruim. Perder o prazo custa 1 período e uma Condição, como `Cansado 2`.
6. **Acampar** custa 1 período e dá 2 ações por personagem. **Estadia** em vila ou cidade dá 3 por dia. As duas estão no [docs/06 §16](06-sistemas-de-jogo.md#16-acampamento-e-estadia).

## Tempo
| Unidade | Valor |
|---------|-------|
| Período | manhã, tarde, noite, madrugada |
| Dia | 4 períodos |
| Estação | 10 dias: primavera, verão, outono, inverno |
| Ano | 40 dias, cerca de uma partida |

Na exploração, 1 período dura 4 minutos. O tempo também passa no combate. Só diálogo e menus param o relógio. Viajar, descansar e Esperar gastam períodos inteiros. O efeito nos moradores e animais está em [docs/15](15-mundo-vivo-e-npcs.md).

| Fonte | Tags que adiciona ao lugar |
|-------|----------------------------|
| Noite e madrugada | `escuro` |
| Chuva | `molhado` no chão aberto; `fogo` tem uma Desvantagem |
| Tempestade | chuva, e `raio` tem uma Vantagem |
| Neve (inverno) | terreno aberto vira difícil; `gelo` tem uma Vantagem |
| Seca (verão) | terreno `orgânico` vira `inflamável` |

Clima e estação são **só Rótulos**: nenhum sistema especial. O clima do dia sai de uma **Rolagem de Sorte** ([docs/06 §9](06-sistemas-de-jogo.md#rolagem-de-sorte)), com a estação dizendo quais entram na tabela.

## Influência
Mede a força do vilão, de 0 a 100. Começa em 10.

| Causa | Mudança |
|-------|---------|
| A cada dia | +2 |
| Missão importante perdida | +3 |
| Grupo inteiro fora de ação | +2 |
| Passagem selada ou tenente derrotado | −8 |
| Missão contra a corrupção concluída | −2 |

| Faixa | O mundo |
|-------|---------|
| 0–24 | Rumores, animais estranhos |
| 25–49 | Estradas perigosas, preços sobem, refugiados |
| 50–74 | Guerra entre vizinhos; `corrompido` aparece em todas as regiões |
| 75–99 | Um assentamento cai; céu roxo |
| 100 | O vilão desperta: o final começa, com o grupo como estiver |

Chegar a 100 **não é fim de jogo**, e sim um final mais difícil. Só com a passagem do tempo, isso leva 45 dias, pouco mais que uma partida: **o tempo é um inimigo**. Vencendo os três tenentes, termina-se perto de 30 a 45.

## Eventos aleatórios
A maior parte do que acontece surge da **simulação** ([docs/15](15-mundo-vivo-e-npcs.md)). Os eventos escritos completam, com o que só um autor faria. São três baralhos no mesmo formato:

| Baralho | Quando | Quantidade | Exemplo |
|---------|--------|-----------:|---------|
| Viagem | hexágono sem ninguém, pela Sorte | 16 | duelo de honra, duelo na ponte, santuário esquecido |
| Mundo | no começo de cada estação e em faixas da Influência | 5 | nevasca, caravana rica, revolta, eclipse |
| Companheiros | ao acampar, se houver um disponível | parte das 10 missões | conversa, conflito, lembrança |

**Como se sorteia**: filtrar por região e condições → tirar os que estão em espera → sortear pelo peso, com a semente do jogo.

**Um bom evento de viagem** tem:
- uma situação clara, em até 60 palavras;
- 2 a 4 escolhas, e ao menos uma sem teste;
- uma opção que premia um Aspecto incomum ou uma tag do grupo;
- consequência que às vezes volta depois (`set_flag`);
- falha interessante, que complica em vez de só punir.

Distribuição dos 16: 4 por região aberta e 4 para qualquer uma. Cerca de um terço combate, um terço escolha e um terço descoberta.

## Missões
- **Estados**: desconhecida → oferecida → ativa → concluída, falhada ou perdida por prazo.
- **Objetivos reutilizáveis**: chegar a um lugar, vencer um encontro, entregar ou achar um item, falar com alguém, proteger, escolher um lado, vencer um Desafio.
- **Recompensa**: 5 de XP para o grupo presente, além do que a missão pagar. A Questline dá mais 5 ao terminar.
- **Nível sugerido** visível. As missões de cada assentamento apontam para lugares um pouco mais difíceis que os anteriores.
- **Prazo** em dias, sempre visível no diário. O jogo avisa em 3 dias e no último.
- Perder o prazo **muda algo no mundo**; não apaga a missão do diário.
- Missões da história principal não têm prazo: a Influência já pressiona.

## Estrutura da história
Três finais **desde a primeira hora**, sem escrever três jogos.

**A ideia**: uma só espinha, os mesmos lugares e as mesmas lutas. O que muda é **como se resolve cada região**. Em cada uma, um **tenente** do vilão guarda uma **passagem** para o interior do planeta, e há sempre três saídas.

| | Herói | Guardião | Nêmesis |
|---|-------|----------|---------|
| O que faz com o tenente | derrota | prende ou expulsa | faz um pacto |
| O que faz com a passagem | destrói | **sela** | **abre** |
| O que ganha | a arma ou o aliado da região | um selo, e a região fica mais segura | um poder sombrio |
| O que perde | a região fica ferida: Postura e comércio demoram a voltar | o tenente continua vivo | Postura na cidade; Influência +10 |
| Deixa | 1 marca de Herói | 1 marca de Guardião | 1 marca de Nêmesis |

### Os atos
| Ato | Acontece | Cada caminho já aparece como |
|-----|----------|------------------------------|
| 1 · Raízes | A vida de camponês se quebra. Primeiro companheiro, criado ou recrutado | **a voz**: o vilão fala num sonho e oferece algo. Aceitar, recusar ou mentir já conta |
| 2 · Três portas | Três regiões, em qualquer ordem, cada uma com seu tenente | três saídas em cada região |
| 3 · Escolha | Com duas marcas iguais, o caminho se firma. Marcas misturadas: o jogador escolhe | uma missão própria de cada caminho |
| 4 · Descida | Terra Corrompida e final | três finais |

**O começo do ato 1** é igual para todos, na Vila Nascente (`data/maps/village.json`): a nascente apodrece e fica roxa, e o ancião manda o protagonista ao santuário em ruínas, que o Minotauro guarda (Pedro). Os moradores reagem ao Background; o ancião e o caçador contam os Defeitos do Minotauro, o ferreiro e a curandeira dão um item. Vencido o Minotauro, o ancião fecha a primeira parte. A voz do vilão entra com a F3-08.

**Uma ideia por vez**: a vila ensina a andar e conversar; os lobos, a luta; os goblins, as tags, com grama seca e barris no campo; os saqueadores, o andar de cima, com o arqueiro na torre; o fim de cada luta mostra o Aspecto que treinou. **Todo mapa tem 1 segredo em outro andar e 1 atalho**: na vila, o baú do sótão do moinho e a alavanca de fora que abre o portão norte.

A voz volta a cada marca e reage ao que você fez. Assim, Nêmesis não é um botão no fim, e o vilão tem **presença, opinião e rosto** desde o começo.

### Os finais
| Caminho | Última batalha | Final |
|---------|----------------|-------|
| **Herói** | contra o vilão, no interior do planeta | o mal acaba, e o mundo perde a magia que vinha dele |
| **Guardião** | defender o último selo, onda após onda | o mal dorme; alguém precisa ficar de guarda |
| **Nêmesis** | contra **quem você salvou ou traiu**: os de maior Laço e Postura do outro lado, e talvez seus companheiros | o vilão se ergue, e você governa ao lado dele, ou tenta tomar o lugar dele |

Os textos dos finais são propostas, a fechar com o Pedro na F3-08.

**O que muda dentro de cada final**: Influência, Postura, Laços e companheiros que ficaram. São trechos trocados por condições, não finais novos.

### Quanto isso custa
| Peça | Quantidade |
|------|-----------:|
| Desfechos de região: 3 regiões × 3 saídas | 9 |
| Falas da voz, por momento da história | 6 |
| Missões do ato 3, uma por caminho | 3 |
| Finais | 3 |

Os mapas, tenentes e lutas são os mesmos nos três caminhos. **Nada pode existir em um só caminho** fora desta tabela.

### Nêmesis, com cuidado
- A Influência passa a ser **objetivo**: subir é bom para você.
- Companheiros prontos têm limite. Os criados pelo jogador seguem sempre com ele. Conforme as opiniões deles, discutem, partem ou se voltam contra o grupo. Ao menos um pode ficar.
- A Postura cai com cidades e sobe com corrompidos, que deixam de atacar.
- Há saída: até a Descida, quebrar o pacto custa caro e leva a outro caminho.

### Caminho não é arquétipo
O arquétipo diz o que o personagem **sabe fazer**; o caminho, **como o jogador resolve a ameaça**. Qualquer grupo pode seguir qualquer caminho. Governante, Mercador e Clérigo, do GDD, ficam para updates.

## Diário, Objetivos e Promessas
O primeiro pilar diz que o jogador define o objetivo. O diário é onde ele faz isso. Há dois tamanhos:

- **Objetivo de Tema**: o grande, um por Tema, com 6 marcos e Realização. Regra no [docs/06 §5](06-sistemas-de-jogo.md#objetivo-e-realização).
- **Objetivo Secundário** (livro, p. 57): o do dia a dia, de 2 a 6 marcos, marcado no diário. É o que está abaixo.

- Qualquer **rumor, lugar, pessoa, item ou Postura** pode ser marcado como objetivo: "comprar o cavalo do moleiro", "ser amigo dos lobos", "achar quem queimou a ponte".
- O jogo reconhece quando se cumpre, porque cada objetivo é uma condição do vocabulário comum ([docs/07](07-dados-e-conteudo.md#condições-e-efeitos-compartilhados)).
- Até 3 ao mesmo tempo. Cumprir dá uma linha na crônica da partida e a recompensa do porte dele. Muitas vezes também marca um Objetivo de Tema:

| Porte | Exemplo | Recompensa |
|-------|---------|------------|
| Pequeno, 2 marcos | comprar uma espada, visitar o moinho | 2 Sucessos num Treino |
| **Grande**, 4 a 6 marcos | ter uma montaria, chegar a +4 de Postura, achar quem queimou a ponte | **5 de XP** |

O porte vem nos dados de cada alvo, e o jogo o mostra antes de marcar. Sem essa diferença, bastaria marcar metas bobas para subir sem parar.

### Promessas
Uma Promessa é a **palavra dada a alguém**: "volto antes do inverno", "não vou contar a ninguém", "vou cuidar do seu irmão". Nasce numa escolha de diálogo marcada como promessa.

- Fica no diário, com **quem** prometeu, **a quem**, e o prazo, se houver.
- Tem **5 marcos** (livro, p. 21), escritos nos dados: procurar, achar a pista, chegar, resolver, voltar. O último é sempre o fato.
- **Cumprir**: Laço +2, 1 Ponto de Estória, 5 de XP e **uma recompensa** à escolha entre as que couberem: uma Habilidade, um item lendário, 6 Sucessos em um ou dois Treinos, ou 1 marco de um Objetivo.
- **Abandonar ou quebrar**: Laço −2 e uma marca, como `Palavra Quebrada 2`, que pesa em conversas com quem souber. Os companheiros reagem. Ninguém é obrigado a prometer.
- Na v1.0.0, são 8 Promessas escritas. Entre companheiros criados não há Promessa.
- Duas promessas podem se contradizer. É aí que elas rendem as melhores histórias, e é o terreno natural do caminho Nêmesis.

### Questlines
Uma Questline é uma sequência de missões com começo, meio e fim. As 10 missões secundárias formam **7**: 3 de região, com 2 missões cada, e 4 pessoais, uma por companheiro.

As missões aparecem na mesma tela, separadas das suas metas.

## Diálogo
- Falas de até 30 palavras; até 4 escolhas.
- Escolha que exige rolagem mostra os Aspectos que entram, o Laço, a Postura e a chance.
- Escolha indisponível aparece só quando ensina algo ("Precisa de alguém que seja Runista").
- Todo NPC com nome quer alguma coisa.
- A fala muda com a hora, a estação e os rumores, por condições, sem diálogo próprio para cada caso.

## Falta escrever
Cada item tem uma tarefa no [docs/10](10-plano.md): nome, natureza e voz do vilão, os 3 tenentes, o mapa exato dos 19 hexágonos, os 4 companheiros e os textos dos finais.
