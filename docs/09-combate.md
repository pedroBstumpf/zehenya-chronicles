# 09 — Combate

As regras de rolagem, Aspectos e Habilidades estão no [docs/06](06-sistemas-de-jogo.md); aqui, o que só existe na luta.

Uma Cena de combate acontece no mapa da exploração, numa **grade dinâmica** ([ADR-0003](decisoes.md#adr-0003)). De **2 a 5 personagens** contra até 8 inimigos.

## Turnos
| Regra | De onde vem |
|-------|-------------|
| **Os lados se alternam**: um seu, um deles, um seu… Quem sobra age em sequência no fim | livro, p. 35 |
| **Você começa**, a não ser que tenha sido surpreendido. Surpreendido, fica `Pego de Surpresa 2` na primeira rodada | livro |
| **Você escolhe qual personagem age** em cada vez, e pode passar | livro |
| Cada um age **uma vez por rodada** | livro |
| No turno, **duas ações**, de qualquer grupo: Itens, Combate, Magia, Movimento ou Interação ([docs/06 §4](06-sistemas-de-jogo.md#ações)). Pode repetir | Pedro |
| **Ação Extra**: uma vez por rodada, uma Magia marcada nos dados, além das duas | Pedro |
| **Reagir não gasta ação** | livro |
| Uma rodada vale **20 segundos** do relógio | Pedro |

- **Por que duas ações, se o livro dá uma**: no livro não há mapa, e andar não custa nada. Aqui, andar é uma ação. A Habilidade **Rapidez** dá uma terceira.
- O andar pode ser dividido e desfeito até a próxima ação de outro tipo. Na grade, uma e duas ações têm cores diferentes.
- **Fugir**: levar todos a uma saída do mapa. Sempre permitido, até de chefes (p. 62), que se recuperam em parte.
- **A luta começa** quando o grupo vê alguém de um bando hostil, posto no mapa em `data/encounters/` ([docs/07](07-dados-e-conteudo.md#bandos)). Cada token se encaixa no espaço livre mais perto da grade. Os outros bandos do mesmo mapa ficam **de fora**: não agem, barram o caminho como inimigos e não contam para o fim da luta.
- **Depois da luta**: o bando vencido não volta, e o objeto que explodiu também não. Quem ainda está à vista fica calmo até sair da vista *(proposta)*. Quem caiu faz a Rolagem de Morte, e a derrota segue o docs/06 §15.

## Grade dinâmica
Quadrados de 75 cm, que só aparecem no combate.

| Passo | Tamanho (p. 19) | Espaço | Exemplos |
|:---:|---------|:---:|----------|
| 1 | Ínfimo | 1 × 1, pode dividir o quadrado | inseto, fada |
| 2 | Pequeno | 1 × 1 | rato, corvo, criança, goblin |
| 3 | **Médio** | **2 × 2** | pessoas, lobo |
| 4 | Grande | 3 × 3 | urso, cavalo, ogro, minotauro |
| 5 | Gigante | 4 × 4 | gigante |
| 6 | Enorme | 6 × 6 | dragão jovem |
| 7 | Colossal | 8 × 8 ou mais | dragão ancestral |

```text
 . . . . . . . .      H = humano, 2 × 2
 . H H . . L L .      L = lobo, 2 × 2
 . H H x x L L .      x = golpe: 2 × 2, a até 2 quadrados
 . . . x x . r .      r = rato, 1 × 1
```

- **Todo ataque atinge uma área de quadrados**, que o jogador posiciona antes de confirmar. Quem tiver **qualquer** quadrado dentro dela é atingido, aliados inclusive.
- Formatos: quadrado, linha, cone em degraus e anel em volta de si.
- Criatura maior é mais fácil de acertar com áreas e ocupa mais passagem; em troca, tem mais alcance e força.
- A diagonal custa 1. Aliados se atravessam, mas não param no mesmo espaço; inimigos bloqueiam.

## Posição
| Situação | Regra |
|----------|-------|
| Terreno difícil (`água`, lama) | cada quadrado custa 2 |
| Vizinho de um inimigo | cada quadrado a até 2 dele custa 2. Assim, quem está na frente protege quem está atrás |
| Cobertura, flanco, altura | uma Vantagem ou Desvantagem (docs/06 §2) |
| Todo o alvo fora da linha | sem ataque |
| Entre andares | só à distância, com a linha passando por uma abertura. Cada andar soma 4 quadrados |
| **Empurrar para baixo** | o Empurrar precisa sobrar com **6 de Poder ou mais** depois da Reação |
| Queda | Ameaça de 4 de Poder por andar, e o alvo perde 1 ação ([docs/14 §3](14-mapas-andares-e-visao.md#3-andares)) |

## Ataque
1. Escolher o ataque que a arma permite (cortar, perfurar, esmagar ou disparar), a área e o par de Aspectos. A prévia mostra chance, Poder e cada tag que vai reagir.
2. Rolar 2d12 + Poder e aplicar a tabela do docs/06 §2.
3. Somar os itens que reforçam: é o **Poder final** da **Ameaça**.
4. Cada alvo **reage**.
5. O que sobra vira **Condição** no Limite que a ação atinge.

> **Condição recebida = Poder final do ataque − Poder final da Reação.** Pode chegar a 0.

É a conta que o Pedro definiu para o jogo, e é a do livro (p. 43).

- **Um lançamento por ação.** Na área, cada alvo reage por si: é a "forma detalhada" (p. 39).
- O dano tem **nome e lugar**: `Corte no Braço 3`. O nome sai de uma tabela por tipo de ataque e parte do corpo, sorteada. O lugar tem tag: `perna` pesa para andar, `braço` para golpear.

## Reação
**Todo alvo pode reagir, sempre**, mesmo fora do turno (p. 43). É uma Rolagem de Poder comum: cada ponto anula 1 Nível da Ameaça. Os três jeitos são **os mesmos para todos** (Pedro, 17/12/2026); os Aspectos só somam.

| Jeito de reagir | Soma na rolagem | Soma no Poder final | Se anular tudo |
|-----------------|-----------------|---------------------|----------------|
| **Resistir** | não rola | armadura; contra golpe físico, só com armadura | — |
| **Bloquear**, com uma das mãos | Aspectos que somam ao bloquear; **escudo**, se a mão o segura | armadura | fica onde está |
| **Esquivar** | Aspectos que somam ao esquivar; Tamanho menor | nada | **sai da área**, até 3 quadrados, e escapa do empurrão |

- **Armadura reforça** (`Resistente` soma no Poder final). **Escudo ajuda a conseguir** (soma na rolagem). É a separação do livro (p. 37).
- **Aparar** é Bloquear com a mão que segura uma arma: sem o escudo, só a armadura e os Aspectos que combinam com aquela arma.
- Contra ataques à **Mente** e ao **Espírito**, só Resistir, com os Aspectos que somam ao *resistir*; a armadura não.
- **Magia** reage só com as Formas cujo Método está marcado `reaction` nos dados, como a Barreira por En (F3-09). Sem nenhuma, a tela diz o motivo.
- **Contra-ataque** não se escolhe: acontece sozinho quando o Poder da Reação passa do Poder do ataque, e só para quem tem a Habilidade Contra-Ataque ([docs/06 §4](06-sistemas-de-jogo.md#habilidades)).
- **Salvaguarda**: um aliado com a Habilidade, perto, pode reagir no lugar do alvo, com os Aspectos e as mãos dele, e recebe o que sobra.
- **Precisão** de quem ataca tira Poder da Reação, e no Nv. 2 também o dos itens dela; a prévia já conta.
- As teclas estão no [docs/04](04-cenas-e-componentes.md#reação).
- **Falha Crítica**: não anula nada e ainda recebe uma Condição, `Distraído` *(proposta, em `data/rules/combat.json`)*.
- **Esquivar precisa de saída.** Sem espaço livre fora da área, a Reação vale só como bloqueio sem armadura.
- Se a armadura já segura tudo, o jogo resolve sozinho.

**Reagir cansa** (p. 44). Cada Reação depois da primeira na mesma rodada:

| Reação na rodada | 1ª | 2ª | 3ª | 4ª | 5ª | 6ª em diante |
|------------------|:---:|:---:|:---:|:---:|:---:|:---:|
| Modificador | — | −2 | −4 | −6 | −8 | −10 |

Vale para todos, menos para quem tem **Defensor**, em que o cansaço começa mais tarde. **Cercar e atacar em sequência** é a melhor forma de furar uma defesa forte. A tela mostra o cansaço em cada token. `Resistir` não rola e não cansa.

## Teste de tempo
Ao reagir com rolagem, um marcador atravessa uma barra, e o jogador o para na faixa clara (Pedro, 16/12/2026). Soma **só na rolagem**, como o +4 da Segunda Chance do livro: muda a chance, não o Poder.

| Acerto | Na rolagem |
|--------|:---:|
| No centro | +5 |
| Na faixa | +2 |
| Fora | −1 |

- Só o jogador tem. Inimigos reagem só com os dados.
- **Acessibilidade**: `Normal`, 1,2 s; `Calmo`, 2,3 s e faixa maior; `Desligado`, +1 fixo. Trocável no meio da luta.
- O tempo nunca pressiona a **escolha**, só o teste. Código no [ADR-0014](decisoes.md#adr-0014).

## Limites e Condições
**Não há pontos de vida** (p. 30). Cada personagem tem três **Limites**, e as Condições que **danificam** um deles se acumulam **de zero até o teto**:

| Limite | Base | O que soma |
|--------|:---:|------------|
| **Corpo** | 12 | ferimentos, veneno, cansaço, fome |
| **Mente** | 12 | medo, confusão, loucura, sentimentos fortes |
| **Espírito** | 12 | maldições, corrupção, `Drenado` (a Mana gasta) |

- O teto muda por Espécie, item, pelas três Habilidades de Limite e pelos **2 pontos de cada Nível** (docs/06 §5).
- **Só ocupa a barra a Condição que danifica aquele Limite**: um ferimento tira saúde do Corpo; o medo, da Mente. As outras só descrevem o personagem: `Molhado` e `Congelado` são do Corpo e não ocupam nada dele (Pedro, 17/12/2026). Em dados, `affects_bar: false`.
- Condição positiva ligada a um Limite, como `Abençoado`, aumenta o teto enquanto dura, mesmo além do máximo. **Só a maior conta**: as positivas não se somam (Pedro, 17/12/2026).
- **Condições opostas se consomem** ao chegar (Pedro, 17/12/2026): os Níveis da menor saem da maior, e só a sobra fica. `Corajoso 3` e `Amedrontado 2` viram `Corajoso 1`; `Amedrontado 3` e `Corajoso 2` viram `Amedrontado 1`. Assim a lista sobre o personagem e a conta da rolagem ficam curtas. Os pares ficam em `data/conditions/`, no campo `opposite`.
- **Na tela**, a barra mostra **quanto ainda resta**: começa em 12 e desce. Com 8 Níveis de Condição, restam 4. Passar o cursor lista cada Condição pelo nome.
- **Chegar a 0** é o mesmo que o livro chama de alcançar o Limite: leva à Rolagem de Morte (docs/06 §15).

**Quando uma Condição pesa na rolagem**: no livro, o Narrador decide. No jogo, a tag decide. Um `Corte no Braço 3` tira 3 ao golpear, mas não ao falar. Ferimento sem lugar não atrapalha nada, só ocupa o Limite. **Todas as que pesam somam**, positivas e negativas (Pedro, 16/12/2026). As opostas já se consumiram ao chegar: `Corajoso 3` e `Amedrontado 2` entram na rolagem como `Corajoso 1`, +1. A mesma Condição recebida de novo é outra, à parte: dois cortes no braço, de 3 e de 2, tiram 5. A **positiva** repetida não soma: fica a de Nível maior *(proposta)*. Assim, Preparar defesa duas vezes não empilha `Protegido`.

**Nível e duração** (p. 41, onde fica subentendido; confirmado por Pedro em 17/12/2026): uma Condição vai do **Nível 1 ao 12**; Poder acima de 12 aplica 12. O tipo de cada uma fica em dados:

| Tipo | Como muda | Exemplos |
|------|-----------|----------|
| **Passageira** | perde 1 Nível por rodada e, fora do combate, 1 por período do dia; some no zero. Com o Nível, cai o quanto pesa e o quanto ocupa do Limite | `Cego`, `Preso`, `Amedrontado`, `Protegido`, `Distraído`, `Furioso`, `Cansado`, `Inspirado` |
| A tratar | só sai com tratamento | ferimentos, maldições |
| **Crescente** | só sai com tratamento, e **piora** a cada rodada ou período, até o 12 | `Em Chamas`, `Envenenado`, `Sangrando` |

`Preso` e `Congelado` não deixam andar; gastar uma ação faz uma Rolagem de Poder contra o Nível. `Atordoado` tira uma ação.

## Recuperação
**Tratar é Aplicar Poder** sobre a Condição: cada ponto tira 1 Nível (p. 41). O Aspecto precisa combinar: medicina não cura medo.

- **Cada personagem trata a mesma Condição uma vez por Cena.** Por isso, quem tem menos Poder começa.
- **Depois da luta**, as Condições do grupo voltam à ficha. Até a F3-01 (períodos do dia), as Passageiras somem ao fim da luta. Quem chegou a 0 e sobreviveu à Rolagem de Morte levanta com 1 no Limite que alcançou.
- Na luta, **Usar item** trata a pior Condição que o item trata: a poção tira um valor fixo sem rolar; o Kit rola *tratar* e gasta um uso ([docs/06 §4](06-sistemas-de-jogo.md#ações)).
- Um Acampamento ou uma Estadia é uma Cena nova: pode-se tentar de novo.

| Como | Efeito |
|------|--------|
| Usar um Kit, ou uma Forma de Magia que trate, somando os Aspectos de tratar | Poder final contra a Condição |
| Poção e remédio | a Carta de Item diz o Poder: `Cura 4` tira 4, sem rolar |
| Curandeiro da vila | trata por Pratas: 10 por Nível |
| Comer | acaba com a `Fome` |
| Dormir | acaba com `Cansado` e `Com Sono`; pode dar `Descansado 2` |
| **Mana** | `Drenado` cai 1 por período, 3 ao comer, 4 ao acampar, 8 ao dormir numa cama |

- **Dormir não fecha ferimento.** O grupo precisa de quem cure, de remédio ou de um curandeiro.
- **Fome** voltou, leve: um dia inteiro de viagem sem comida dá `Fome 1`, que cresce 1 por dia.
- Os números de recuperação do `Drenado` são propostas. O custo das magias está no docs/06 §14.

## IA dos inimigos
- Usam as mesmas regras: dois Aspectos, Condições e Reações, com o cansaço.
- **Quem não alcança ninguém se esconde**, fora da linha de visão.
- **Quem é atingido entra na luta**, mesmo sendo de outro bando: **contra quem o atingiu** (Pedro, 21/12/2026), com o bando inteiro *(proposta)*, e age na rodada seguinte. A IA não mira quem está de fora.
- Cada um tem um **comportamento** em dados. A IA avalia a prévia das ações em até 24 posições e escolhe entre as melhores. Lobos caçam o alvo que rende mais e cercam, para cansar a Reação; soldados seguram a linha e batem em quem está mais perto; saqueadores fogem quando passam da metade do Limite. Contra alvo grande, a IA mira a borda que alcança.

## Força dos inimigos
Um inimigo comum tem Limites baixos: o goblin do livro tem 3 em cada (p. 30).

| Nível de referência | Limites | Ataque | Item | Reação | Armadura | Exemplo |
|:---:|:---:|:---:|:---:|:---:|:---:|---------|
| 1 | 3 | 3 | +2 | 2 | 0 | goblin, rato |
| 2 | 4 | 4 | +1 | 3 | 0 | lobo |
| 3 | 6 | 5 | +1 | 4 | 1 | saqueador |
| 5 | 8 | 7 | +2 | 6 | 1 | soldado, urso |
| 7 | 12 | 9 | +3 | 8 | 2 | elite da Terra Corrompida |

"Ataque" e "Reação" já somam os dois Aspectos. Um dos três Limites costuma ser menor: é o **Defeito escondido** em escala pequena. As criaturas prontas estão em `data/creatures/`, com o comportamento de cada uma em `data/behaviors/`. O soldado tem item +1: com +2, o grupo do meio vencia só metade das lutas.

| Quem | De onde vem a força |
|------|---------------------|
| **Comuns e criaturas** | próprios e fixos. Um lobo da Floresta é sempre o mesmo lobo |
| **Chefes e tenentes** | acompanham o Nível da party, com piso da região |

## Chefes
Jogam com as regras próprias do livro (p. 59 a 62):

| | Chefe Menor | Chefe | Chefe Lendário |
|---|:---:|:---:|:---:|
| Rolagem | 2d12 | 3d12, os 2 maiores | 4d12, os 2 maiores |
| Aspecto na rolagem | o melhor, até +6 | até +6 | até +6 |
| Características Lendárias | até 8 | até 10 | até 12 |
| **Fases** | 2 | 2 | 3 |
| **Limite de Fase** (até 24) | 3 × personagens | 4 × personagens | 5 × personagens |
| Ação Lendária, fora do turno | — | — | 1 por rodada |
| Na v1.0.0 | Minotauro e afins | 3 tenentes | o final |

- **Turnos**: um para cada dois personagens, arredondando para cima. Cada turno do Chefe Menor e do Chefe é **andar e uma ação**. O Lendário tem **duas ações**, como os personagens.
- **Cada Fase diz o que conta** para o Limite dela: só golpes na ferida, só luz, destruir os cristais. O resto atrapalha o chefe, mas não aproxima da vitória. O texto aparece na tela quando alguém descobre.
- Ao vencer uma Fase, ele perde parte das Condições e ganha Rótulos novos. O Limite seguinte é igual ou menor.
- **Características Lendárias são itens**: cada uma soma na arma ou na armadura do chefe e tem uma resistência. Quem ataca pode **mirar** numa delas (B na prévia): o dano gasta a resistência em vez do Corpo, e a quebrada deixa de somar. Depois da vitória, as **inteiras** viram o item do campo `loot`; as quebradas se perdem.
- **Defeitos escondidos**: quem explora um soma o Nível dele ao ataque. Explora quem ataca com uma tag do Defeito (`fear_of_fire` com fogo) ou pelo flanco (`flank`). Escondido, não soma. Revela-se de dois jeitos: **conversando** com quem conhece o chefe (o diálogo marca a flag `<criatura>.flaw.<id>`) ou no **primeiro acerto** que por acaso o explora; daí em diante, soma e aparece na prévia.
- **Covil**: uma vez por rodada, na vez do chefe e sem gastar ação, ele rola com o melhor Aspecto (até +6), e o Poder final vira o Nível do próximo Rótulo da lista `lair`, como na aba Estória: Condição num alvo, zona ou armadilha. A armadilha do Covil cai na hora em quem está embaixo, e a tela a pinta de outra cor.

## Metas de balanceamento
`tools/simulate_combat.py`, 21/12/2026, 150 lutas por caso: as regras do domínio na grade de 26 × 18, a IA nos dois lados, sem cura e sem Habilidades. O grupo segue os perfis de referência, com Corpo 12 e espada; as criaturas são as de `data/creatures/`. "Muretas" põe trechos de mureta no meio; a IA não procura cobertura, então o caso mede só o terreno no caminho.

| Grupo | Inimigo | Terreno | 2 contra 3 | 3 contra 4 | 5 contra 7 | Rodadas | Golpe médio |
|-------|---------|---------|:---:|:---:|:---:|:---:|:---:|
| começo: ataque 6, Reação 4, espada 1 | Goblin | aberto | 99% | 99% | 99% | 2,3 | 8,2 |
| começo | Goblin | muretas | 100% | 100% | 100% | 2,4 | 8,4 |
| começo | Saqueador | aberto | 78% | 85% | 81% | 3,2 | 5,3 |
| começo | Saqueador | muretas | 75% | 63% | 81% | 4,0 | 4,8 |
| meio: ataque 8, Reação 6, espada 2, armadura 1 | Saqueador | aberto | 98% | 100% | 100% | 2,6 | 8,8 |
| meio | Saqueador | muretas | 99% | 100% | 100% | 3,1 | 7,7 |
| meio | Soldado | aberto | 65% | 73% | 61% | 3,2 | 7,9 |
| meio | Soldado | muretas | 54% | 69% | 59% | 3,9 | 7,3 |
| fim: ataque 11, Reação 9, espada 3, armadura 2 | Soldado | aberto | 100% | 100% | 100% | 2,6 | 13,5 |
| fim | Soldado | muretas | 99% | 100% | 100% | 3,1 | 12,7 |
| fim | Elite da Terra Corrompida | aberto | 62% | 72% | 69% | 3,2 | 12,0 |
| fim | Elite da Terra Corrompida | muretas | 73% | 89% | 75% | 3,9 | 11,9 |

| Chefe sem Covil, Características nem Defeitos | Grupo | 2 | 3 | 4 | 5 | Rodadas |
|-------|-------|:---:|:---:|:---:|:---:|:---:|
| Menor: ataque 6, Reação 5, espada 2, armadura 1 | começo | 91% | 94% | 96% | 99% | 2,4 |
| Chefe: ataque 6, Reação 6, espada 3, armadura 2 | meio | 95% | 93% | 99% | 100% | 2,3 |
| Lendário: ataque 6, Reação 6, espada 4, armadura 3 | fim | 87% | 91% | 96% | 97% | 2,5 |

| Chefe de `data/` (23/12/2026) | Grupo | 2 | 3 | 4 | 5 | Rodadas |
|-------|-------|:---:|:---:|:---:|:---:|:---:|
| Minotauro, Defeitos escondidos | começo | 68% em 4,0 | 83% em 3,8 | 93% em 3,0 | 98% em 2,8 | 3,4 |
| Minotauro, Defeitos conhecidos | começo | 69% em 3,9 | 84% em 3,7 | 93% em 2,9 | 99% em 2,6 | 3,3 |

| Bando de `data/` (23/12/2026), contra o começo | 1 | 2 | 3 | Rodadas |
|-------|:---:|:---:|:---:|:---:|
| Lobos da vila (2) | 81% em 2,1 | 99% em 2,1 | 100% em 2,0 | 2,1 |
| Goblins da vila (3) | 68% em 2,2 | 96% em 2,2 | 99% em 2,0 | 2,2 |
| Saqueador e arqueiro da vila | 17% em 1,9 | 76% em 2,9 | 97% em 3,0 | 2,6 |

- **As lutas difíceis estão na faixa de quem ignora o terreno**, de 60% a 85%, em 3 a 4 rodadas. Uma IA que não usa o cenário é o jogador que o ignora; quem cerca, protege e usa o terreno deve passar dos 85%.
- **As fáceis acabam em 2 a 3 rodadas.** É o esperado para inimigos de Nível abaixo do grupo.
- **O Minotauro dura 4 rodadas contra 2 ou 3 personagens**, dentro da meta, com a armadura da Couraça e o Covil. Contra 4 ou 5, cai em 3: o cansaço das Reações dele pesa com tantos atacantes. A IA do grupo não mira nas Características nem procura o Defeito; quem faz isso luta mais e ganha o saque.
- **A vila é medida para 1 ou 2 personagens**, o grupo do novo jogo. A terceira luta, com o arqueiro na torre, é para dois. As fichas sorteadas (Ctrl+R) espalham os pontos e lutam pior que o perfil do começo, com par de ataque perto de 4: contra os lobos, 20% sozinhas e 62% em dupla; contra os goblins, 10% e 51%.
- Um grupo com só um Aspecto bom por rolagem sofre. A criação deve sugerir pares.

**Metas**: combate comum em 3 a 5 rodadas; 85% ou mais para quem usa o terreno, 60% a 85% para quem o ignora. Chefe em 4 a 8 rodadas.
