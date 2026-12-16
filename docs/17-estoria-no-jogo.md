# 17 — O Estória no jogo, sem Narrador

O livro *Estória — Livro Básico de Regras* (Pedro Bianchi, edição revisada de 2026) é a **referência principal das regras** (Pedro, 16/12/2026). O [docs/06](06-sistemas-de-jogo.md) diz como cada regra funciona no jogo. Este documento diz **quem faz o papel do Narrador**, onde o jogo difere do livro e o que ficou em dúvida.

O PDF cobre a criação, as rolagens, a jornada, os chefes e o começo da magia. Os capítulos 4 a 7 (Espécies, Mundo, Guia do Narrador e Exemplos) são citados nele, mas **ainda não existem** (Pedro, 16/12/2026). Por agora, o foco são as regras. O PDF não vai para o repositório, que é público.

## 1. Quem faz o papel do Narrador
Na mesa, o Narrador faz três trabalhos: **inventa**, **julga** e **conduz**. No jogo, eles se separam:

| Quem | Faz o quê | Onde mora |
|------|-----------|-----------|
| **O jogo define** | o que o Narrador inventaria antes da sessão | `data/`, escrito pelo Pedro e pelo Claude |
| **Automático** | o que o Narrador julgaria na hora, sempre igual | regras em `domain/`, por tags |
| **O jogador escolhe** | o que o livro dá ao jogador | telas, com opções fechadas |

### Antes da Cena
| No livro, o Narrador… | O jogo define | Automático | O jogador escolhe |
|---|---|---|---|
| descreve o lugar e o que existe nele | mapa, zonas e objetos com Rótulos | hora, clima e estação somam os deles | — |
| diz o objetivo e o risco | missão, encontro, Desafio | aviso de Nível e de prazo | entrar ou não |
| põe pessoas e criaturas | quem mora onde, e os costumes | onde cada um está agora ([docs/15](15-mundo-vivo-e-npcs.md)) | — |
| rola a Sorte de regiões, clima e encontros | tabelas por região | 3d6 e sorteio do Rótulo | — |

### Na rolagem
| No livro, o Narrador… | O jogo define | Automático | O jogador escolhe |
|---|---|---|---|
| decide se precisa rolar | quais ações têm risco | sem risco nem prazo, acontece direto | — |
| aceita ou não cada Aspecto | em que cada Aspecto **apoia** | filtra e sugere o melhor par | o par, entre os que cabem |
| cobra Defeitos e Condições | a condição de cada Defeito; a tag de cada Condição | soma a pior de cada grupo | — |
| dá Vantagem e Desvantagem | a lista do [docs/06 §2](06-sistemas-de-jogo.md#vantagem-e-desvantagem) | mede tamanho, altura, flanco, Renome | a posição |
| fixa o Nível do Desafio | o Nível e o prazo | a soma do Poder do grupo | quem tenta, e como |
| aprova os Rótulos criados | o que cada ação pode aplicar | a divisão padrão | a divisão, num Crítico |
| rola em segredo | — | escondidos, armadilhas e procuras não aparecem | — |

### Na luta
| No livro, o Narrador… | O jogo define | Automático | O jogador escolhe |
|---|---|---|---|
| joga os inimigos | Rótulos e comportamento | IA: alvo, posição, ação e Reação | — |
| diz que Condição o golpe deixa | tabela por tipo de golpe e parte do corpo | sorteia o nome; o Nível é a sobra da Reação | — |
| diz quanto ela dura e se piora | tipo de duração de cada Condição | conta rodadas, Cenas e períodos | quando e como tratar |
| cria Fases, Covil e Defeitos do chefe | tudo, um a um | troca de Fase, turnos por tamanho do grupo | como descobrir e explorar |
| decide se o derrotado morre ou foge | quem não pode morrer | Rolagem de Morte dos NPCs | poupar, prender ou matar o rendido |

### Entre Cenas
| No livro, o Narrador… | O jogo define | Automático | O jogador escolhe |
|---|---|---|---|
| conta Sucessos de Treino | o que pede professor | SA e SN, com aviso | o que treinar |
| marca Avanço e Abandono | os modelos de Objetivo e o que os marca | marca quando o fato acontece | o modelo, o alvo e o nome |
| aprova a Realização | o que cada Objetivo pode render | oferece as opções | mudar o Tema ou criar outro |
| muda Laços, Renome e Postura | quanto vale cada ato, e o que cada um aprova | só se alguém viu | os atos |
| confere o Alinhamento | 12 mantras e suas tags | confere ao dormir | o mantra |
| distribui tesouro | tabelas, lendários feitos à mão | Sorte para quantidade e Qualidade | — |
| define preços | montarias, casas e lojas | a fórmula, com Postura e estoque | — |
| cria Cicatrizes e Heranças | listas por Limite | sorteia duas | uma das duas |

### O que se perde, e como compensar
- **Inventar uma solução fora da lista.** É a maior perda. Compensa-se com muitas tags: cada Desafio obrigatório aceita ao menos 3 jeitos, e o Ponto de Estória cria um Rótulo que não existia.
- **Escrever Aspectos livres.** O computador não os entenderia. O nome do Tema, do Objetivo, dos itens e do passado continuam livres.
- **O bom senso.** Um Narrador vê que a regra ficou boba e muda. O jogo não vê: por isso há tetos, simulador e teste com pessoas.

## 2. Regra por regra
**Igual** = a do livro. **Adaptada** = a mesma ideia, fechada para o computador. **Do jogo** = não está no livro.

| Regra | Página | Situação | [docs/06](06-sistemas-de-jogo.md) |
|-------|:---:|----------|:---:|
| Tudo é Rótulo com Nível | 17 | Igual, com tags por baixo | §1 |
| Rolagem de Poder e as cinco faixas | 35–36 | **Igual** | §2 |
| Até dois Aspectos, máximo +12 | 35 | **Igual** | §2 |
| Itens que ajudam e itens que reforçam | 36–37 | **Igual** | §7 |
| Aplicar Poder | 38–39 | Adaptada: divisão padrão, livre no Crítico | §2 |
| Vantagem e Desvantagem de ±2 | 46 | Igual, com lista fechada | §2 |
| Poder Crescente | 39 | Adaptada: virou a tabela de combinações | §1 |
| Três Temas, Defeito Nível 2, 2 Treinos | 22–25 | **Igual** | §3 |
| Aspectos escritos pelo jogador | 23 | Adaptada: lista de 72 | §3 |
| Pontos de Aspecto pela Idade | 19 | Igual. Adulto = os 6 pontos já decididos | §3 |
| Habilidades nos Níveis 3 e 6 | 26–29 | **Igual**: as 29, com as ofertas por Aspecto | §4 |
| Formas de ação no mapa | — | Do jogo | §4 |
| Treino: SA e SN | 25 | Igual; limite por Cena é proposta | §5 |
| Objetivo, marcos e Realização | 23–24 | Adaptada: 7 modelos | §5 |
| Promessas com 5 marcos | 21 | Adaptada: marcos por fato | [docs/08](08-mundo-e-narrativa.md#promessas) |
| Pontos de Estória, máximo 2 | 45 | Igual; Rótulos de uma lista | §5 |
| Alinhamento | 20 | Adaptada: 12 mantras, conferidos por dia | §5 |
| Nível e XP | — | Do jogo (Pedro) | §5 |
| Turnos alternados | 35 | **Igual** | §6 |
| Uma ação por turno | 35 | **Difere**: duas (Pedro) | §6 |
| Poder contra Poder | 43 | **Igual**: é a conta do dano | §6 |
| Cansaço da Reação | 44 | **Igual** | §6 |
| Teste de tempo | — | Do jogo (Pedro) | §6 |
| Limites de 12, com Condições que se acumulam | 30 | Igual na conta; a tela mostra o que resta, e o teto cresce com o Nível (Pedro) | §5–6 |
| Duração das Condições | 41–42 | Igual, com tipo em dados | §6 |
| Tratar, uma vez por Cena | 41 | **Igual** | §6 |
| Chefes: categorias, Fases, Limite de Fase | 59–62 | Igual; o chefe anda e faz uma ação | §6 |
| Criação de itens | 54 | Igual, com ingredientes por tipo | §7 |
| Laços de −6 a +6, Nêmesis | 21 | Igual. Substitui a Confiança | §8 |
| Desafios de 4 a 24 | 42 | Igual. Substitui a Oposição | §9 |
| Rolagem de Sorte | 40 | **Igual** | §9 |
| Furtividade e armadilhas | 39–40 | **Igual** | §10 |
| Renome de 1 a 6 e Título | 19 | Igual | §11 |
| Postura por cidade, facção e espécie | — | Do jogo (Pedro): o sinal que o livro deixa ao Narrador | §11 |
| Pratas e preço por Rótulo | 20, 56 | Igual. Substitui o Eiro | §13 |
| Métodos e Escolas da Mana | 63–67 | Adaptada | §14 |
| Custo da magia igual ao Poder usado | 59 | Igual ao Long Shot, agora em toda luta (Pedro) | §14 |
| Morte, Cicatriz e Herança | 48–50 | Igual, com três opções de mortalidade | §15 |
| Acampamento e Estadia | 52–57 | Igual, ligados ao relógio | §16 |

## 3. Onde o livro e as decisões do Pedro se chocam
O livro manda. Nestes pontos havia uma decisão anterior do Pedro, e por isso cada escolha está à vista:

| Assunto | Decisão anterior | Livro | Ficou | Por quê |
|---------|------------------|-------|-------|---------|
| Ações por turno | duas | uma | **duas** | a grade faz andar custar uma; no livro, andar é de graça |
| Nível e XP | barra de Nível × 10 | "ninguém sobe de nível" | **barra mantida, como medida** | calibra regiões, chefes e companheiros |
| Prêmio por Nível | 1 PE e 2 pontos de barra | o Limite não cresce | **1 PE e 2 pontos** | confirmado pelo Pedro; o Chefe Lendário ganhou uma segunda ação para acompanhar |
| Aspectos na rolagem | um | dois | **dois** | é o que dá força ao golpe; a base fixa "4 +" saiu |
| Treinar | um Estudo por vez | 2 por Tema, todos juntos | **livro** | e "Estudo" passou a se chamar **Treino** |
| Custo de Aspecto novo | 6 × (quantos tem − 6) | 3 Sucessos | **livro**, até 9 por Tema | o teto por Tema já segura |
| Defeito | começa em 1 | começa em 2 | **livro** | — |
| Promessas, Objetivos | só 5 de XP | marcos, Laço e 1 PE | **os dois** | o XP fica por cima |
| PE para refazer rolagem, +5 | sim | não existe | **mantido** | pedido do Pedro; divide o uso "por Cena" |
| Renome | positivo e negativo por grupo | alcance de 1 a 6 | **os dois**: Renome e Postura | respondem a perguntas diferentes |
| Furtividade | de 1 a 12 | o Poder da rolagem, sem teto | **livro** | no meio do jogo já passa de 12 num Crítico |
| Vida | barras que esvaziam | Limites que enchem | **os dois** | a regra é a do livro, com Condições que têm nome; a barra desce até 0 |
| Caído | volta com 1 no fim | Rolagem de Morte | **livro** | confirmado pelo Pedro; há opção Branda |
| Moeda | Eiro | Prata | **livro** | — |

## 4. Fora da v1.0.0
| Regra | Página | Motivo |
|-------|:---:|--------|
| Guilda | 57 | é um sistema inteiro; primeiro candidato a update |
| Hordas e exércitos | 47 | o teto é de 8 inimigos por luta |
| Time-Skip | 58 | a partida dura um ano do mundo |
| Long Shot | 58–59 | é outro modo de jogar, sem dados |
| Agouro | 18, 49 | depende do capítulo do Mundo |
| Outras Espécies | 18 | o capítulo 4 não veio no PDF |
| Aspecto com nome de Escola e Círculos | 65–67 | o custo e as listas ainda não estão no livro |
| Aspecto, Defeito ou Rótulo escrito à mão | 23 | o computador não julga |

## 5. Para o Pedro decidir
**Respondidas em 16/12/2026**: personagens podem morrer de vez, pela Rolagem de Morte; o Nível aumenta as barras; a magia custa o Poder usado; o mundo se chama Zehenya; os capítulos 4 a 7 ainda não existem.

O Poder de uma magia é escolhido **depois** de rolar (Pedro, 16/12/2026). As **duas ações** por turno, decididas antes do livro, continuam.

**Nenhuma pergunta de regra em aberto.** As que surgirem entram aqui.

## 6. Trechos do livro que não batem entre si
Achados ao transformar o texto em regra. Vale corrigir na próxima edição.

| Assunto | Um trecho | Outro | O jogo usa |
|---------|-----------|-------|------------|
| Pratas iniciais | menor dado de 3d6 (p. 6 e 13) | segundo menor (p. 20) | segundo menor |
| Limite do cansaço da Reação | −10 (p. 6, 12 e 44) | −12 (p. 43 e 48) | −10 |
| Espaços de Treino por Tema | 2 (p. 25) | 3 (resumo da p. 13 e desenho da ficha) | 2 |
| Realização | 1 ponto ou um Aspecto Nível 2 (p. 24) | 2 Aspectos no Nível 1 (Escudo do Mestre) | p. 24 |
| Qualidade de item | 3d6, mas a tabela vai de 1 a 6 (p. 56) | 2d12 (Escudo do Mestre) | 2d12 |
| Custo da Mana | igual ao Poder, no Long Shot (p. 59) | "a definir" (p. 68) | igual ao Poder usado, sempre (Pedro) |
| Nome do mundo | Éo'Dris (p. 5, 10, 18, 19, 49 e 62) | Zehenya (p. 4 e 63 a 65) | **Zehenya** (Pedro) |
