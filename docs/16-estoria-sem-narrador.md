# 16 — O Estória sem Narrador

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
| cobra Defeitos e Condições | a condição de cada Defeito; a tag de cada Condição | soma as Condições e os Defeitos que pesam | — |
| dá Vantagem e Desvantagem | a lista do [docs/06 §2](06-sistemas-de-jogo.md#vantagem-e-desvantagem) | mede tamanho, altura, flanco, Renome | a posição |
| fixa o Nível do Desafio | o Nível e o prazo | a soma do Poder do grupo | quem tenta, e como |
| aprova os Rótulos criados | o que cada ação pode aplicar | a divisão padrão | a divisão, num Crítico |
| rola em segredo | — | escondidos, armadilhas e procuras não aparecem | — |

### Na luta
| No livro, o Narrador… | O jogo define | Automático | O jogador escolhe |
|---|---|---|---|
| joga os inimigos | Rótulos e comportamento | IA: alvo, posição, ação e Reação | — |
| diz que Condição o golpe deixa | tabela por tipo de golpe e parte do corpo | sorteia o nome; o Nível é a sobra da Reação | — |
| diz quanto ela dura e se piora | tipo de duração de cada Condição | conta rodadas e períodos | quando e como tratar |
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

## 2. Onde o jogo difere do livro
O que não está aqui é igual ao livro; o [docs/06](06-sistemas-de-jogo.md) e o [docs/09](09-combate.md) citam a página de cada regra.

| Assunto | Livro | No jogo | Motivo |
|---------|-------|---------|--------|
| Ações por turno | uma (p. 35) | **duas** (Pedro) | na grade, andar custa uma |
| Nível e XP | "ninguém sobe de nível" (p. 44) | barra de Nível × 10 (Pedro) | calibra regiões, chefes e companheiros |
| Limites | fixos em 12 (p. 30) | +2 pontos por Nível; a tela mostra o que resta (Pedro) | sensação de crescer; o Chefe Lendário ganhou uma ação para acompanhar |
| Reação | só dados | com teste de tempo (Pedro) | o turno do inimigo vira jogo |
| Aspectos | escritos pelo jogador (p. 23) | lista de 74 | o computador não julga texto |
| Ações | o jogador descreve, o Narrador interpreta | cinco grupos fixos, iguais para todos (Pedro) | o computador precisa de uma lista; o mapa tem alcance e área |
| Dividir o Poder | livre (p. 38) | padrão por ação; livre no Crítico e na magia | ritmo da luta |
| Custo da magia | só no Long Shot (p. 59) | o Poder escolhido antes de rolar, até a Escola + outro Aspecto mágico, em toda luta (Pedro) | o livro deixa em aberto (p. 68) |
| Aspectos mágicos | com nome de Forma ou de Escola (p. 65) | as 5 Escolas ensinam as Formas, uma por Nível; os outros Aspectos mágicos só somam (Pedro) | o jogo precisa de uma lista de Formas |
| Métodos da Mana | quatro (p. 63) | três: En, Po e In; Assimilar entra no En (Pedro) | simplicidade |
| Nível na criação | até 6 (p. 19) | até 4 (Pedro) | os Níveis 5 e 6 chegam jogando |
| Poder Crescente | o Narrador decide (p. 39) | tabela de combinações de tags | — |
| Objetivos | livres (p. 24) | 7 modelos que o jogo acompanha | — |
| Alinhamento | por sessão (p. 20) | por dia. *Na v1.2.0* | não há sessão |
| Refazer uma rolagem com PE | não há | 1 vez por Cena, +5 (Pedro) | — |
| Renome | alcance de 1 a 6 (p. 19) | igual, mais **Postura** de −6 a +6 por grupo (Pedro) | o livro deixa o sinal ao Narrador |
| Promessa e Realização | 1 PE | 1 PE e 5 de XP | liga os dois sistemas |
| Morte | Rolagem de Morte (p. 48) | igual, com opções Branda e Implacável | — |
| Cicatriz | marca, força e PE, a critério do Narrador (p. 48) | a marca é um Defeito Nv. 2 da lista; a força, +2 no Limite que chegou a 0 (Pedro) | sem Narrador, a força precisa ser uma regra só |
| Herança | um Bônus e um Ônus do anterior (p. 50) | um Aspecto do morto no Nv. 1 e um Defeito dele no Nv. 2, escolhidos entre dois pares (Pedro) | — |

## 3. Fora da v1.0.0
| Regra | Página | Motivo |
|-------|:---:|--------|
| Criação de itens e Alinhamento | 54, 20 | saíram para o jogo chegar antes: `v1.2.0` |
| Guilda | 57 | é um sistema inteiro; primeiro candidato a update |
| Hordas e exércitos | 47 | o teto é de 8 inimigos por luta |
| Time-Skip | 58 | a partida dura um ano do mundo |
| Long Shot | 58–59 | é outro modo de jogar, sem dados |
| Agouro | 18, 49 | depende do capítulo do Mundo |
| Outras Espécies | 18 | o capítulo 4 não veio no PDF |
| Círculos | 65–67 | o custo e as listas ainda não estão no livro |
| Aspecto, Defeito ou Rótulo escrito à mão | 23 | o computador não julga |

## 4. Trechos do livro que não batem entre si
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
