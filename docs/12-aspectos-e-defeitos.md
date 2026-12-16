# 12 — Aspectos e Defeitos

As listas que viram `data/aspects/` na F2-03. Depois disso, **valem os dados**, e este arquivo é apagado. As regras estão no [docs/06 §3](06-sistemas-de-jogo.md#3-aspectos-temas-e-defeitos).

## Lista de Aspectos
72 Aspectos. Ficam como estão por enquanto (Pedro, 16/12/2026). ✦ = mágico (§14). "Só apoia" quer dizer que não tem ação própria: entra como segundo Aspecto.

### Guerreiro
| Aspecto | O que faz | Ação | Reação | Apoia em |
|---------|-----------|------|--------|----------|
| **Espadas** | Golpe de corte. No Nível 3, Arco amplo em volta de si. | Golpear, Arco amplo (Nível 3) | Aparar (bloqueio; só corpo a corpo) | golpear, bloquear |
| **Machados** | Golpe pesado: +1 no Poder final, −1 na rolagem. | Rachar | — | golpear |
| **Lanças** | Alcance de 4 quadrados. | Estocar | Manter distância (esquiva; só corpo a corpo) | golpear |
| **Escudos** | Empurra inimigos. Dá `Protegido` a aliados. | Empurrar, Proteger | Erguer o escudo (bloqueio) | bloquear |
| **Armadura** | Soma nas Reações com armadura equipada. Permite firmar-se. | Firmar-se | — | bloquear |
| **Sobrevivência** | Trata feridos. Gasta 1 uso do Kit. | Cuidar | — | tratar, perceber |
| **Comando** | Aliados em volta ganham `Inspirado`. | Brado | — | falar, resistir |
| **Fúria** | Fica `Furioso`: soma ao atacar e subtrai ao reagir. | Enfurecer | Engolir a dor (bloqueio; só Corpo) | golpear, resistir |

### Ladrão
| Aspecto | O que faz | Ação | Reação | Apoia em |
|---------|-----------|------|--------|----------|
| **Adagas** | Golpe preciso, em área pequena. | Punhalada | Contragolpe (esquiva; só corpo a corpo) | golpear |
| **Venenos** | `Envenenado`: Condição Crescente, +1 Nível por rodada até ser tratada. | Envenenar | — | golpear, criar |
| **Acrobacia** | 15 quadrados com uma ação só. | Disparada | Cambalhota (esquiva) | esquivar, andar |
| **Furtar** | Tira Pratas de moradores e de inimigos. | Bater carteira | — | esconder |
| **Furtividade** | Soma para se esconder. | só apoia | Sumir de vista (esquiva; só à distância) | esconder, golpear oculto |
| **Lábia** | Provoca: pesa na Mente. Soma em conversas. | Provocar | Distrair (esquiva; só contra pessoas) | falar |
| **Armadilhas** | Arma no chão: fere e prende o primeiro inimigo que passar. | Armar | — | criar, perceber |
| **Disfarce** | Soma para passar por quem não é. | só apoia | — | esconder, falar |

### Arqueiro
| Aspecto | O que faz | Ação | Reação | Apoia em |
|---------|-----------|------|--------|----------|
| **Arco** | Flechas a 16 quadrados. | Flecha | — | atirar |
| **Besta** | Alcance 12, +1 de Poder, −1 de chance. | Virote pesado | — | atirar |
| **Arremesso** | Facas a 7 quadrados, em área pequena. | Arremessar | — | atirar |
| **Mira** | `Mirando`: soma no próximo tiro. | Mirar | — | atirar, perceber |
| **Falcoaria** | O falcão alcança longe e deixa `Cego`. | Falcão | — | perceber, feras |
| **Flecha incendiária** | Põe fogo no que for inflamável, sem gastar Mana. | Incendiar | — | atirar |
| **Rastreio** | Soma contra feras e para achar rastros. | só apoia | — | perceber, feras |
| **Emboscada** | Soma quando ataca oculto, com qualquer arma. | só apoia | — | golpear oculto, atirar oculto |

### Druida
| Aspecto | O que faz | Ação | Reação | Apoia em |
|---------|-----------|------|--------|----------|
| **Raízes** ✦ | O alvo fica `Preso`: não anda até vencer o Nível. | Enraizar | Parede de raízes (bloqueio; Mana) | magia, bloquear |
| **Ervas** ✦ | Trata Corpo e veneno. | Cataplasma | — | tratar, criar |
| **Espinhos** ✦ | O chão fere quem terminar o turno nele. | Espinheiro | — | magia |
| **Chuva** ✦ | Molha uma área grande e apaga o fogo. | Chover | — | magia |
| **Enxame** ✦ | Atinge a Mente numa área e deixa `Cego`. | Enxame | — | magia |
| **Companheiro animal** ✦ | Chama um javali até o fim da luta. | Chamar javali | — | feras |
| **Forma de fera** ✦ | Vira fera: Vantagem ao golpear e ao andar. | Virar fera | — | golpear, andar |
| **Voz das feras** | Soma para falar com feras e acalmá-las. | só apoia | — | feras, falar |

### Clérigo
| Aspecto | O que faz | Ação | Reação | Apoia em |
|---------|-----------|------|--------|----------|
| **Cura** ✦ | Trata Condições de Corpo. | Curar | — | tratar, magia |
| **Luz** ✦ | Fere à distância e deixa `Cego`. | Clarão | Ofuscar (esquiva; só corpo a corpo, Mana) | magia, perceber |
| **Bênção** ✦ | `Abençoado` a todos numa área, de longe. | Abençoar | — | magia, resistir |
| **Exorcismo** ✦ | Atinge o Espírito. | Exorcizar | — | magia, resistir |
| **Martelo sagrado** | Golpe de impacto e luz. | Martelar | — | golpear |
| **Santuário** ✦ | `Protegido` a todos numa área. | Santuário | Escudo de luz (bloqueio; Mana) | magia, bloquear |
| **Consolo** | Trata Condições de Mente. | Consolar | — | tratar a Mente, falar |
| **Fé** | Soma contra ataques à Mente e ao Espírito. | só apoia | Firmar a fé (bloqueio; Mente e Espírito) | resistir, magia |

### Mago
| Aspecto | O que faz | Ação | Reação | Apoia em |
|---------|-----------|------|--------|----------|
| **Arcano** ✦ | Projétil que ignora armadura. | Projétil arcano | — | magia |
| **Telecinese** ✦ | Empurra um alvo 6 quadrados, de longe. | Mover | Desviar no ar (esquiva; só à distância, Mana) | magia, esquivar |
| **Barreira** ✦ | `Protegido` em um aliado, à distância. | Barreira | Barreira instantânea (bloqueio; Mana) | magia, bloquear |
| **Tempo** ✦ | Um aliado ganha 1 ação a mais no próximo turno. | Acelerar | — | magia |
| **Passo** ✦ | Some e aparece a até 10 quadrados, à vista. | Passo | Sumir no ar (esquiva; Mana) | magia, esquivar |
| **Runas** ✦ | Runa no chão: explode no primeiro inimigo. | Gravar runa | — | magia, criar |
| **Drenar** | Atinge o Espírito e tira 1 de `Drenado` de você. | Drenar | — | magia |
| **Erudição** | Soma ao treinar com livros e em rolagens de saber. | só apoia | — | estudar, perceber |

### Feiticeiro
| Aspecto | O que faz | Ação | Reação | Apoia em |
|---------|-----------|------|--------|----------|
| **Raio** ✦ | Salta entre alvos molhados. | Relâmpago | — | magia |
| **Fogo** ✦ | Queima o chão. No nível 3, Explosão. | Bola de fogo, Explosão (Nível 3) | — | magia |
| **Gelo** ✦ | Em quem está `Molhado`, deixa `Congelado`. | Estilhaço | Muro de gelo (bloqueio; Mana) | magia, bloquear |
| **Vento** ✦ | Empurra todos numa área. | Rajada | Soprar para longe (esquiva; só à distância, Mana) | magia, esquivar |
| **Ilusão** ✦ | Assusta: `Amedrontado`, que pesa na Mente. | Pavor | Imagem falsa (esquiva; Mana) | magia, esconder |
| **Conjurar** ✦ | Chama um lobo espectral até o fim da luta. | Chamar lobo | — | magia |
| **Sombra** ✦ | Atinge o Espírito e deixa `Cego`. | Sombra | — | magia, esconder |
| **Sangue** | O custo vira ferimento no Corpo, em vez de Mana. +2 no Poder disponível. | Lança de sangue | — | magia |

### Monge
| Aspecto | O que faz | Ação | Reação | Apoia em |
|---------|-----------|------|--------|----------|
| **Punhos** | +1 no Poder final sem arma equipada. | Golpe de punho | Aparar com a mão (bloqueio; só corpo a corpo) | golpear, bloquear |
| **Chute voador** | Alcance 4 e empurra 2. | Chute voador | — | golpear, andar |
| **Ponto vital** | Com Sucesso, o alvo perde 1 ação. | Ponto vital | — | golpear |
| **Esquiva** | Soma ao esquivar. | só apoia | Esquivar | esquivar |
| **Meditação** | Trata `Drenado` em combate. | Meditar | — | resistir |
| **Fôlego** | Trata `Cansado` e metade de um ferimento seu. | Respirar | — | resistir, andar |
| **Corrida** | +1 quadrado por Nível em cada ação de andar. | só apoia | — | andar, esquivar |
| **Serenidade** | Trata medo, confusão e cegueira de um aliado. | Acalmar | Centrar-se (bloqueio; Mente e Espírito) | resistir, tratar a Mente |

### Aventureiro
| Aspecto | O que faz | Ação | Reação | Apoia em |
|---------|-----------|------|--------|----------|
| **Improviso** | Luta com o que houver na Cena. Na Falha, o Poder é 2, não 1. | Improvisar | Usar o que houver (bloqueio) | golpear, bloquear, criar |
| **Chicote** | Alcance 5 e puxa o alvo para perto. | Laçar | — | golpear |
| **Bombas** | Explosão de fogo. Gasta 1 frasco de óleo. | Bomba | — | atirar, criar |
| **Primeiros socorros** | Trata, e põe de pé quem ficou fora de ação. | Socorrer | — | tratar |
| **Histórias** | Trata a Mente de todos em volta, pela metade. | Contar história | — | falar |
| **Exploração** | Terreno difícil custa 1. Soma em Desafios de viagem. | só apoia | — | andar, perceber |
| **Barganha** | Soma ao negociar preço. | só apoia | — | negociar |
| **Sorte** | Um dado de Azar por Cena vira Neutro. | só apoia | — | Rolagens de Sorte |

**Todo Aspecto com Reação** serve para reagir do seu jeito; os outros entram como apoio nas Reações gerais ([docs/09](09-combate.md#reação)).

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
