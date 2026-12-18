# 12 — Aspectos e Defeitos

As listas que viram `data/aspects/` na F2-03 e os efeitos da Taumaturgia, que viram `data/magic/` na F3-09. Depois disso, **valem os dados**, e cada lista sai daqui. As Formas de Magia já estão em `data/magic/`. As regras estão no [docs/06 §3](06-sistemas-de-jogo.md#3-aspectos-temas-e-defeitos).

## Lista de Aspectos
74 Aspectos. ✦ = mágico ([docs/06 §14](06-sistemas-de-jogo.md#14-magia)). "Magia de fogo" quer dizer: nas Formas com a tag `fire` (F2-00). **Nenhum dá ação nem muda regra** ([docs/06 §3–4](06-sistemas-de-jogo.md#3-aspectos-temas-e-defeitos)): as ações são as mesmas para todos. O Aspecto **soma** o Nível nas situações de "Soma em" e pode **aplicar** as Condições de "Além de somar", quando o Poder se divide ([docs/06 §2](06-sistemas-de-jogo.md#dividir-o-poder)). As Reações também somam por "Soma em": bloquear, esquivar e resistir.

### Guerreiro
| Aspecto | Soma em | Além de somar |
|---------|---------|---------------|
| **Espadachim** | golpear e bloquear, com espada | — |
| **Machadeiro** | golpear com machado | — |
| **Lanceiro** | golpear e esquivar, com lança | — |
| **Escudeiro** | golpear e bloquear, com escudo | — |
| **Blindado** | bloquear e resistir, com armadura | — |
| **Sobrevivente** | tratar, perceber | — |
| **Comandante** | falar, resistir | `Inspirado`, nos aliados em volta |
| **Colérico** | golpear, resistir | `Furioso`, em si: soma ao atacar e subtrai ao reagir |

### Ladrão
| Aspecto | Soma em | Além de somar |
|---------|---------|---------------|
| **Apunhalador** | golpear e esquivar, com adaga | — |
| **Envenenador** | golpear, atirar, criar | `Envenenado`: Condição Crescente, +1 Nível por rodada até ser tratada |
| **Acrobata** | esquivar, andar | — |
| **Gatuno** | esconder | — |
| **Sorrateiro** | esconder, golpear oculto | — |
| **Trapaceiro** | falar | `Distraído`, que pesa na Mente |
| **Armadilheiro** | criar, perceber | `Preso`, em quem cai na armadilha |
| **Impostor** | esconder, falar | — |

### Caçador
| Aspecto | Soma em | Além de somar |
|---------|---------|---------------|
| **Arqueiro** | atirar com arco | — |
| **Besteiro** | atirar com besta | — |
| **Arremessador** | atirar, ao arremessar | — |
| **Certeiro** | atirar, perceber | — |
| **Falcoeiro** | perceber, feras | `Cego`: o falcão ataca os olhos |
| **Incendiário** | atirar | tag `fogo`, sem gastar Mana |
| **Batedor** | perceber, feras | — |
| **Emboscador** | golpear oculto, atirar oculto | — |

### Druida
| Aspecto | Soma em | Além de somar |
|---------|---------|---------------|
| **Enraizador** ✦ | magia de terra e de planta, bloquear | `Preso`: não anda até vencer o Nível |
| **Herbalista** ✦ | tratar, criar | — |
| **Semeador** ✦ | magia de terra e de planta | chão com espinhos, que fere quem termina o turno nele |
| **Chamador da chuva** ✦ | magia de água e de ar | `Molhado`, numa área; apaga o fogo |
| **Enxameador** ✦ | magia com feras | `Cego`; atinge a Mente |
| **Domador** ✦ | feras, magia com feras | — |
| **Metamorfo** ✦ | magia por En, golpear, andar | `Transformado`, em si: soma ao golpear e ao andar |
| **Amigo das feras** | falar, feras | — |

### Clérigo
| Aspecto | Soma em | Além de somar |
|---------|---------|---------------|
| **Curandeiro** ✦ | tratar, magia de cura | — |
| **Iluminado** ✦ | magia de luz, perceber | `Cego` |
| **Abençoador** ✦ | Taumaturgia, resistir | `Abençoado`, nos aliados |
| **Exorcista** ✦ | magia de luz, resistir | atinge o Espírito |
| **Cruzado** | golpear com martelo ou maça | tag `luz` |
| **Protetor** ✦ | magia de barreira, bloquear | `Protegido`, numa área |
| **Confessor** | tratar a Mente, falar | — |
| **Devoto** | resistir, Taumaturgia | — |

### Mago
| Aspecto | Soma em | Além de somar |
|---------|---------|---------------|
| **Telecinético** ✦ | magia de telecinese, esquivar | — |
| **Abjurador** ✦ | magia de barreira, bloquear | `Protegido`, num aliado |
| **Cronomante** ✦ | magia do tempo | `Acelerado`, num aliado: soma ao andar e ao esquivar |
| **Teleportador** ✦ | magia do espaço, esquivar | — |
| **Runista** ✦ | Conjuração, criar | — |
| **Drenador** | Arcanismo | atinge o Espírito; parte do Poder pode tratar o seu `Drenado` |
| **Erudito** | estudar, perceber | — |

### Feiticeiro
| Aspecto | Soma em | Além de somar |
|---------|---------|---------------|
| **Eletromante** ✦ | magia de raio | tag `raio` |
| **Piromante** ✦ | magia de fogo | `Queimadura`; tag `fogo` |
| **Criomante** ✦ | magia de gelo, bloquear | `Congelado`, em quem está `Molhado` |
| **Aeromante** ✦ | magia de ar, esquivar | — |
| **Sombrio** ✦ | magia de sombra, esconder | `Cego`; atinge o Espírito |
| **Alquimista** | criar, estudar | — |

### Monge
| Aspecto | Soma em | Além de somar |
|---------|---------|---------------|
| **Pugilista** | golpear e bloquear, sem arma | — |
| **Chutador** | golpear sem arma, andar | — |
| **Anatomista** | golpear sem arma | `Atordoado` |
| **Esquivo** | esquivar | — |
| **Asceta** | resistir | trata o seu `Drenado` |
| **Incansável** | resistir, andar | trata o seu `Cansado` |
| **Corredor** | andar, esquivar | — |
| **Sereno** | resistir, tratar a Mente | — |

### Aventureiro
| Aspecto | Soma em | Além de somar |
|---------|---------|---------------|
| **Improvisador** | golpear, bloquear e criar, com o que houver na Cena | — |
| **Chicoteiro** | golpear com chicote | — |
| **Granadeiro** | atirar bombas, criar | tag `fogo` |
| **Socorrista** | tratar | — |
| **Contador de histórias** | falar, tratar a Mente | — |
| **Explorador** | andar, perceber, em Desafios de viagem | — |
| **Negociante** | negociar | — |
| **Sortudo** | bloquear, esquivar, resistir, Desafios do cenário, como pular um penhasco ou escapar de um perigo. Nunca ao atacar | — |

### Escolas de Magia
Ensinam as Formas de Magia, uma por Nível ([docs/06 §14](06-sistemas-de-jogo.md#grimório)). Qualquer arquétipo pode aprendê-las.

| Aspecto | Soma em | Além de somar |
|---------|---------|---------------|
| **Elementarística** ✦ | as Formas dela | — |
| **Ilusão** ✦ | as Formas dela | — |
| **Arcanismo** ✦ | as Formas dela | — |
| **Conjuração** ✦ | as Formas dela | — |
| **Taumaturgia** ✦ | as Formas dela | — |

## Lista de Defeitos
30 Defeitos gerais.

| Defeito | Atrapalha |
|---------|-----------|
| Medo de altura | perto de um abismo ou na ponte |
| Pavor de fogo | com fogo a até 4 quadrados |
| Medo de água | molhado ou dentro da água |
| Medo do escuro | de noite, longe de uma luz |
| Trauma de feras | contra feras |
| Coração mole | contra pessoas |
| Intimidado | contra alvos maiores que você |
| Nojo de bicho miúdo | contra alvos menores que você |
| Fatalista | contra chefes |
| Piedoso | contra quem está com menos de metade de uma barra |
| Vingativo | atacando alguém que não foi o último a ferir você |
| Mãos trêmulas | atacando a mais de 8 quadrados |
| Evita contato | atacando um alvo colado em você |
| Orgulhoso | com um aliado colado em você |
| Dependente | sem aliado a até 6 quadrados |
| Pânico de cerco | com 3 inimigos ou mais a até 6 quadrados |
| Covarde | com o Corpo abaixo da metade |
| Confiante demais | com todas as barras cheias |
| Previsível | repetindo a mesma ação no turno |
| Ofegante | atacando depois de andar no turno |
| Inquieto | atacando sem ter andado no turno |
| Lento para reagir | na primeira rodada |
| Sem fôlego | da quinta rodada em diante |
| Magia instável | usando Aspectos mágicos |
| Brusco | atacando a Mente ou o Espírito |
| Dorminhoco | de manhã |
| Sonolento | de madrugada |
| Desajeitado com metal | com algo metálico equipado |
| Inseguro sem arma | sem arma equipada |
| Sensível | com medo, cego ou envenenado |

## Taumaturgia
Aprovada pelo Pedro em 18/12/2026; vira dados na F3-09. **En protege você, Po cuida do grupo de longe, In cura fundo ao toque.** Tratar tira Níveis de Condições, como o Kit, e custa o Poder escolhido ([docs/06 §14](06-sistemas-de-jogo.md#custo-da-magia)).

| Grau | Forma | En | Po | In |
|:---:|-------|----|----|----|
| 1 | **Cura Vital** | trata um ferimento seu | trata um ferimento de um aliado a até 12 quadrados | trata ferimentos e Condições Crescentes (`Em Chamas`, `Envenenado`, `Sangrando`) |
| 1 | **Cura Material** | conserta a arma ou a armadura que usa | — | conserta um objeto ou item ao toque: devolve o Limite dele |
| 2 | **Barreira** | `Protegido` em si; serve também de **Reação**, como bloquear | parede de luz por 2 rodadas: bloqueia passagem e disparos | `Protegido` num aliado |
| 2 | **Alinhamento** | — | fere os de um Alinhamento e trata os de outro, na área: fere os Maus e cura os Bons | o mesmo, num alvo ao toque |
| 3 | **Presença** | `Abençoado` em si | `Corajoso` nos aliados e `Amedrontado` nos inimigos da área | — |
| 3 | **Chamado** | — | provoca os inimigos da área: atacam quem chamou. Fora do combate, chama a atenção de todos em volta | provoca um alvo |
| 4 | **Purificar** | trata qualquer Condição negativa sua | zona `sagrado` por 2 rodadas: fere o que é `corrompido` | trata qualquer Condição negativa de alguém |
| 4 | **Território** | — | zona `sagrado` grande, a Cena inteira: os aliados dentro somam na Reação | — |
| 5 | **Cura Divina** | — | — | tira alguém da Rolagem de Morte, ou trata todas as Condições de um Limite |
| 5 | **Profecia** | ainda não disponível (v1.1.0) | | |
| 6 | **Maestria da Magia de Milagre ou Intervenção** | ainda não disponível (v1.1.0) | | |

- **Ação Extra**: a cura (Cura Vital e Purificar, em qualquer Método), e Barreira e Presença por En. A cura não fica infinita porque gasta Mana (Pedro).
- **Alinhamento** depende do Alinhamento dos personagens ([docs/06 §5](06-sistemas-de-jogo.md#alinhamento), na `v1.2.0`). Até lá, fica "ainda não disponível".
- **Chamado** precisa da Condição `Provocado`, que a IA dos inimigos lê ([docs/09](09-combate.md#ia-dos-inimigos)), e a parte fora do combate, da furtividade (F3-02).

