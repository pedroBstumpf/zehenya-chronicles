# 12 — Aspectos e Defeitos

As listas que viram `data/aspects/` na F2-03. Depois disso, **valem os dados**, e este arquivo é apagado. As regras estão no [docs/06 §3](06-sistemas-de-jogo.md#3-aspectos-temas-e-defeitos).

## Lista de Aspectos
72 Aspectos. ✦ = mágico (§14). **Nenhum dá ação nem muda regra** ([docs/06 §3–4](06-sistemas-de-jogo.md#3-aspectos-temas-e-defeitos)): as ações são as mesmas para todos. O Aspecto **soma** o Nível nas situações de "Soma em" e pode **aplicar** as Condições de "Além de somar", quando o Poder se divide ([docs/06 §2](06-sistemas-de-jogo.md#dividir-o-poder)). As Reações também somam por "Soma em": bloquear, esquivar e resistir.

### Guerreiro
| Aspecto | Soma em | Além de somar |
|---------|---------|---------------|
| **Espadas** | golpear e bloquear, com espada | — |
| **Machados** | golpear com machado | — |
| **Lanças** | golpear e esquivar, com lança | — |
| **Escudos** | golpear e bloquear, com escudo | — |
| **Armadura** | bloquear e resistir, com armadura | — |
| **Sobrevivência** | tratar, perceber | — |
| **Comando** | falar, resistir | `Inspirado`, nos aliados em volta |
| **Fúria** | golpear, resistir | `Furioso`, em si: soma ao atacar e subtrai ao reagir |

### Ladrão
| Aspecto | Soma em | Além de somar |
|---------|---------|---------------|
| **Adagas** | golpear e esquivar, com adaga | — |
| **Venenos** | golpear, atirar, criar | `Envenenado`: Condição Crescente, +1 Nível por rodada até ser tratada |
| **Acrobacia** | esquivar, andar | — |
| **Furtar** | esconder | — |
| **Furtividade** | esconder, golpear oculto | — |
| **Lábia** | falar | `Distraído`, que pesa na Mente |
| **Armadilhas** | criar, perceber | `Preso`, em quem cai na armadilha |
| **Disfarce** | esconder, falar | — |

### Arqueiro
| Aspecto | Soma em | Além de somar |
|---------|---------|---------------|
| **Arco** | atirar com arco | — |
| **Besta** | atirar com besta | — |
| **Arremesso** | atirar, ao arremessar | — |
| **Mira** | atirar, perceber | — |
| **Falcoaria** | perceber, feras | `Cego`: o falcão ataca os olhos |
| **Flecha incendiária** | atirar | tag `fogo`, sem gastar Mana |
| **Rastreio** | perceber, feras | — |
| **Emboscada** | golpear oculto, atirar oculto | — |

### Druida
| Aspecto | Soma em | Além de somar |
|---------|---------|---------------|
| **Raízes** ✦ | magia, bloquear | `Preso`: não anda até vencer o Nível |
| **Ervas** ✦ | tratar, criar | — |
| **Espinhos** ✦ | magia | chão com espinhos, que fere quem termina o turno nele |
| **Chuva** ✦ | magia | `Molhado`, numa área; apaga o fogo |
| **Enxame** ✦ | magia | `Cego`; atinge a Mente |
| **Companheiro animal** ✦ | feras | ensina Formas de Magia ([docs/06 §14](06-sistemas-de-jogo.md#14-magia)) |
| **Forma de fera** ✦ | magia, golpear, andar | `Transformado`, em si: soma ao golpear e ao andar |
| **Voz das feras** | falar, feras | — |

### Clérigo
| Aspecto | Soma em | Além de somar |
|---------|---------|---------------|
| **Cura** ✦ | tratar, magia | — |
| **Luz** ✦ | magia, perceber | `Cego` |
| **Bênção** ✦ | magia, resistir | `Abençoado`, nos aliados |
| **Exorcismo** ✦ | magia, resistir | atinge o Espírito |
| **Martelo sagrado** | golpear com martelo ou maça | tag `luz` |
| **Santuário** ✦ | magia, bloquear | `Protegido`, numa área |
| **Consolo** | tratar a Mente, falar | — |
| **Fé** | resistir, magia | — |

### Mago
| Aspecto | Soma em | Além de somar |
|---------|---------|---------------|
| **Arcano** ✦ | magia | — |
| **Telecinese** ✦ | magia, esquivar | — |
| **Barreira** ✦ | magia, bloquear | `Protegido`, num aliado |
| **Tempo** ✦ | magia | `Acelerado`, num aliado: soma ao andar e ao esquivar |
| **Passo** ✦ | magia, esquivar | — |
| **Runas** ✦ | magia, criar | — |
| **Drenar** | magia | atinge o Espírito; parte do Poder pode tratar o seu `Drenado` |
| **Erudição** | estudar, perceber | — |

### Feiticeiro
| Aspecto | Soma em | Além de somar |
|---------|---------|---------------|
| **Raio** ✦ | magia | tag `raio` |
| **Fogo** ✦ | magia | `Queimadura`; tag `fogo` |
| **Gelo** ✦ | magia, bloquear | `Congelado`, em quem está `Molhado` |
| **Vento** ✦ | magia, esquivar | — |
| **Ilusão** ✦ | magia, esconder | `Amedrontado`, que pesa na Mente |
| **Conjurar** ✦ | magia | ensina Formas de Magia ([docs/06 §14](06-sistemas-de-jogo.md#14-magia)) |
| **Sombra** ✦ | magia, esconder | `Cego`; atinge o Espírito |
| **Alquimista** | criar, estudar | — |

### Monge
| Aspecto | Soma em | Além de somar |
|---------|---------|---------------|
| **Punhos** | golpear e bloquear, sem arma | — |
| **Chute voador** | golpear sem arma, andar | — |
| **Ponto vital** | golpear sem arma | `Atordoado` |
| **Esquiva** | esquivar | — |
| **Meditação** | resistir | trata o seu `Drenado` |
| **Fôlego** | resistir, andar | trata o seu `Cansado` |
| **Corrida** | andar, esquivar | — |
| **Serenidade** | resistir, tratar a Mente | — |

### Aventureiro
| Aspecto | Soma em | Além de somar |
|---------|---------|---------------|
| **Improviso** | golpear, bloquear e criar, com o que houver na Cena | — |
| **Chicote** | golpear com chicote | — |
| **Bombas** | atirar bombas, criar | tag `fogo` |
| **Primeiros socorros** | tratar | — |
| **Histórias** | falar, tratar a Mente | — |
| **Exploração** | andar, perceber, em Desafios de viagem | — |
| **Barganha** | negociar | — |
| **Sortudo** | bloquear, esquivar, resistir, Desafios do cenário, como pular um penhasco ou escapar de um perigo. Nunca ao atacar | — |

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
