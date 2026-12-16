# 06 — Sistemas de jogo

**A regra do jogo é o sistema Estória**, do livro do Pedro (*Estória — Livro Básico de Regras*, edição revisada de 2026, 72 páginas). Este documento diz como cada regra funciona **sem Narrador**. As páginas citadas são as do livro.

**Quem manda, em ordem** (Pedro, 16/12/2026, [ADR-0015](adr/0015-estoria-como-sistema.md)):
1. o livro;
2. o que o Pedro decidiu para o jogo e o livro não trata: grade, andares, duas ações, teste de tempo, XP;
3. as adaptações do Claude, marcadas aqui como **proposta**.

O que era papel do Narrador e quem faz agora, as regras que ficam para depois e as dúvidas do próprio livro estão no [docs/17](17-estoria-no-jogo.md). **Números que não são do livro** moram em `data/rules/` e são ajustados com o simulador.

## 1. Rótulos e tags
Tudo é **Rótulo**: uma palavra que diz o que é verdade, quase sempre com Nível de 1 a 6 (p. 17). Se ajuda na ação, soma; se atrapalha, subtrai. Condições e cenário podem passar de 6; Desafios vão de 4 a 24.

Para o programa entender uma palavra, cada Rótulo tem por baixo uma ou mais **tags**: `Corte no Braço 3` é uma Condição com as tags `ferimento` e `braço`. **É a tag que decide quando o Rótulo entra numa rolagem.** No livro, quem decide é o Narrador.

| Tipo | Cor no livro e no jogo | Nível |
|------|------------------------|-------|
| Aspecto, Defeito, Espécie | azul | 1 a 6; Espécie vale sempre ±2 |
| Condição positiva | amarelo | 1 a 6, ou mais |
| Condição negativa | laranja | 1 a 6, ou mais |
| Dano | vermelho | soma no Limite |
| Item | verde | óbvio = 1; Carta de Item, 1 a 6 |
| Renome, Título e Laço | roxo | −6 a +6 |

Sempre com ícone ou sinal junto: nenhuma informação só por cor.

Uma tag é uma palavra com efeito em regra. Personagens, itens, terreno, clima e ações têm tags, todas no mesmo sistema.

| Categoria | Exemplos | Onde aparece |
|-----------|----------|--------------|
| Elemento | `fogo` `água` `gelo` `raio` `luz` `sombra` | Ações, Aspectos |
| Forma | `corte` `impacto` `perfuração` | Ações, armas |
| Material | `inflamável` `metálico` `pedra` `orgânico` | Terreno, objetos, armaduras |
| Estado | `em_chamas` `molhado` `congelado` `atordoado` `oculto` `protegido` `envenenado` `amedrontado` `inspirado` `cego` `preso` `furioso` `mirando` `acelerado` | Temporários, com duração |
| Natureza | `fera` `espírito` `corrompido` `humano` | Criaturas |
| Lugar | `alto` `escuro` `estreito` `sagrado` | Terreno, clima, período |

Ids em inglês (`fire`, `flammable`); nomes em português no `pt_br.json`. Teto da v1.0.0: **30 tags**. Tag nova precisa de ao menos duas combinações. NPCs têm ainda as **tags de costume**, que não contam nesse teto ([docs/15](15-mundo-vivo-e-npcs.md)).

### Combinações de tags
*Antes se chamavam "reações". O nome mudou para não confundir com a **Reação** de quem é atacado (§6).*

Uma combinação é uma linha de dados: **quando** uma tag encontra outra, **acontece** um efeito.

| Chega | Encontra | Efeito |
|-------|----------|--------|
| `fogo` | `inflamável` | `Em Chamas 2`, Condição Crescente: +2 por rodada até ser tratada |
| `fogo` | `Congelado` | derrete: tira o `Congelado`, deixa `Molhado` |
| `água` | `Em Chamas` | apaga |
| `água` | qualquer um | `Molhado 2` |
| `raio` | `Molhado` | **soma o Nível do `Molhado`** e salta para outros molhados a até 4 quadrados, com metade do Poder |
| `raio` | `metálico` | a armadura não soma na Reação |
| `gelo` | `Molhado` | `Congelado` do mesmo Nível |
| `impacto` | `Congelado` | soma o Nível do `Congelado` e o remove |
| `luz` | `corrompido` | uma Vantagem (+2) |
| `corte` | `pedra` | ferramenta errada: o Rótulo do item **subtrai**, em vez de somar |

É o **Poder Crescente** do livro (p. 39) escrito em dados: a faísca é do jogador; a palha faz o resto.

**Fogo no chão**: quem termina o turno numa zona em chamas recebe `Em Chamas 2`, mesmo sem ser `inflamável`. Quem está `Molhado` não pega fogo.

### Tags no espaço
- Uma **zona** é um polígono ou círculo com tags: um trecho de grama `inflamável`, um lago `água`. Quem tem o centro dentro dela recebe as tags.
- Uma zona reage **inteira**. Um campo grande é dividido no editor em várias zonas que se tocam.
- O fogo passa de uma zona para as que a tocam, uma vez por rodada.
- Formas de ação com área criam zonas temporárias, em quadrados da grade, com duração.
- Paredes cortam a área: uma explosão não atravessa a pedra. O cálculo é o mesmo da visão.

### Ordem de resolução
1. Reunir as tags da ação: Aspectos + forma de ação + item.
2. Reunir as do alvo: natureza + equipamento + estados + zonas onde está.
3. Aplicar as combinações que valem, em ordem de `priority` e depois de `id`.
4. Tags criadas agora **não** disparam outra combinação na mesma ação, exceto as marcadas com `spreads`.
5. Cada alvo, objeto ou zona reage no máximo uma vez por ação. Isso impede laço infinito.
6. A prévia roda os mesmos passos, sem alterar o estado.
7. **Um lançamento de dados por ação.** Se a área pega vários alvos, os dados são os mesmos e cada alvo tem as próprias Vantagens. Depois, **cada alvo reage por si**.

## 2. Rolagem de Poder
Usada para atacar, reagir, vencer Desafios, tratar, criar e se esconder (p. 35):

> **2d12 + Poder.** Poder é a soma de tudo o que ajuda, menos o que atrapalha.

| Entra na rolagem | Quanto | Quem escolhe no jogo |
|------------------|--------|----------------------|
| **Aspectos** | **até dois**, somando no máximo +12 | a ação traz o primeiro; o jogo sugere o segundo, e o jogador pode trocar |
| Condições suas e da Cena | o Nível | automático, pelas tags |
| Item que **ajuda a conseguir** | o Nível | automático |
| Laço com quem está na Cena | o Nível | automático |
| Espécie | ±2 | automático |
| Título | o Renome | automático, em conversas |
| Defeito | −Nível | automático; só o pior |
| Vantagens e Desvantagens | ±2 por passo | automático |

| Total | Resultado | O Poder vira |
|-------|-----------|--------------|
| 6 ou menos | Falha Crítica | negativo: você recebe uma Condição desse Nível |
| 7 a 12 | Falha | 1 |
| 13 a 18 | Sucesso Parcial | metade, para cima |
| 19 a 23 | Sucesso | inteiro |
| 24 ou mais | Sucesso Crítico | dobro. Habilidades também dobram |

> **Poder final** = esse resultado + os Rótulos de item que **só reforçam o efeito**, como o corte da espada.

Cada ponto de Poder final vira **1 Nível de Rótulo**, ou tira 1 Nível de uma Condição. É o **Aplicar Poder** (p. 38).

| Poder | Falha Crítica | Falha | Parcial | Sucesso | Crítico |
|------:|:---:|:---:|:---:|:---:|:---:|
| −2 | 19% | 42% | 31% | 7% | 0% |
| 0 | 10% | 35% | 40% | 14% | 1% |
| 2 | 4% | 27% | 44% | 21% | 4% |
| 4 | 1% | 19% | 42% | 28% | 10% |
| 6 | 0% | 10% | 35% | 35% | 19% |
| 8 | 0% | 4% | 27% | 37% | 31% |
| 10 | 0% | 1% | 19% | 35% | 46% |
| 12 | 0% | 0% | 10% | 28% | 62% |

- Com Poder 0, a Falha Crítica não faz nada. Com Poder negativo, continua negativo (p. 36).
- **Não há mais base fixa** de 4 + Aspecto. Ela existia porque só um Aspecto entrava; com dois, como no livro, o golpe inicial já tem de 5 a 7 de Poder.

### O segundo Aspecto
Cada Aspecto diz, em dados, em que situações **apoia**. A ação é Golpear com Espadas, e Comando não ajuda; Fúria, sim. O jogo já marca o melhor par, e a prévia mostra a conta. O jogador troca com um clique.

São 14 situações: golpear, atirar, magia, bloquear, esquivar, resistir, andar, esconder, perceber, falar, negociar, tratar, criar e estudar. `feras` e `oculto` filtram. A coluna "Apoia em" do §3 diz quais.

### Dividir o Poder
No livro, o jogador reparte o Poder entre vários Rótulos e alvos. O próprio livro avisa que fazer isso a todo golpe arrasta a cena (p. 39). Por isso:
- Cada ação tem uma **divisão padrão** em dados. `Enraizar`: metade em ferimento, metade em `Preso`.
- Ações com dois efeitos têm três escolhas rápidas antes da rolagem: **tudo no primeiro, metade e metade, tudo no segundo**.
- Num **Sucesso Crítico**, o jogo abre a divisão livre, ponto a ponto, entre os efeitos e alvos que a ação permite.
- Só aparecem Rótulos que combinam com a ação: sem lâmina, não há corte.

### Vantagem e Desvantagem
**+2 ou −2 para cada passo de diferença** (p. 46). Somam na rolagem, e por isso também no Poder.

| Situação | Passos |
|----------|--------|
| Tamanho, quando ele ajuda: força para o maior, esquiva para o menor | 1 por passo na escala |
| Renome, em conversas | 1 por Nível de diferença |
| Terreno alto: um andar acima, ou zona `alto`, à distância | 1 |
| Flanco: dois aliados em lados opostos do alvo | 1 |
| Atacar de surpresa quem não percebeu você | 1, e o alvo reage com −2 |
| Cobertura: parte do alvo fora da linha | −1 |
| Alcance da arma contra quem não alcança você | 1 |
| Professor ou grimório acima do seu Nível, ao estudar | 1 por Nível |

Teto proposto: ±6 por rolagem, fora o Tamanho, para o posicionamento não anular os Aspectos.

## 3. Aspectos, Temas e Defeitos
**Tema** é um dos grandes assuntos do personagem (p. 22). Todo personagem começa com **três** e chega a no máximo **cinco**. Cada Tema tem:

| Parte | No começo | Teto |
|-------|-----------|------|
| **Aspectos** | 3 | 9 por Tema |
| **Defeito** | 1, no **Nível 2** | nunca abaixo de 1 |
| **Objetivo** | 1, com 6 marcos de Avanço e 6 de Abandono (§5) | 1 |
| **Treinos** | 2 espaços | 2 |

**Aspecto** é o que ele sabe, faz ou tem. O jogador **escolhe de uma lista**, porque o programa precisa saber o que cada um faz. O nome do Tema é livre, e o tipo dele (p. 22) serve de inspiração na tela: Capacidade, Conhecimento, Classe, Povo, Devoção, História, Missão, Social, Personalidade, Natureza, Serviço ou Mistério.

| Nível | 1 | 2 | 3 | 4 | 5 | 6 |
|-------|---|---|---|---|---|---|
| Grau | Novato | Aprendiz | Adepto | Especialista | Mestre | Grão-Mestre |

**Na criação, todo Aspecto começa no Nível 1.** Depois, distribuem-se os **Pontos de Aspecto da Idade** (p. 19), até o máximo de 6 num mesmo Aspecto:

| Idade | Pontos | Defeitos a mais | No jogo |
|-------|:---:|:---:|---------|
| Criança | 2 | 1 | só NPCs, na v1.0.0 |
| Jovem | 4 | — | sim |
| **Adulto** | **6** | — | **padrão**: são os 6 pontos que o Pedro definiu |
| Velho | 8 | 1 | sim |
| Ancião | 10 | 2 | sim |
| Ancestral | 12 | 3 | só NPCs |

**Arquétipo** é só como a lista se organiza: 9 arquétipos, 8 Aspectos cada. Não é classe, que o livro evita de propósito (p. 10).

### Lista de Aspectos
72 Aspectos. Ficam como estão por enquanto (Pedro, 16/12/2026). ✦ = mágico (§14). "Só apoia" quer dizer que não tem ação própria: entra como segundo Aspecto.

#### Guerreiro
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

#### Ladrão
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

#### Arqueiro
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

#### Druida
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

#### Clérigo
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

#### Mago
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

#### Feiticeiro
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

#### Monge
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

#### Aventureiro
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

**Todo Aspecto com Reação** serve para reagir do seu jeito; os outros entram como apoio nas Reações gerais (§6).

### Defeitos
Um Aspecto negativo (p. 24). Sempre que a situação aparece, o Nível dele **subtrai** da rolagem. Quem percebe é o jogo, por condições em dados, e a prévia mostra o motivo. Se vários combinam, vale só o pior.

- **Do Tema**: Nível 2. Pode subir ou descer, nunca some. Troca-se numa Realização, e cada Ponto de Estória tira 2 Níveis.
- **Da Idade**: Nível 2 cada.
- **Voluntário** (p. 24): escolha um Defeito a mais e ganhe a mesma quantidade em Pontos de Aspecto. Não baixa com Pontos de Estória. *Proposta: até o Nível 3, e só Defeitos marcados como frequentes, para ninguém trocar "contra chefes" por 6 pontos.*
- **Acréscimo do jogo** (Pedro): quando um Defeito atrapalha, dá 1 Sucesso ao Treino mais avançado daquele Tema.

### Lista de Defeitos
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

### A ficha
Os campos são os da ficha do livro (p. 69 a 72 do PDF), com a organização do DiceTag. Retratos do grupo no topo, para trocar de personagem.

| Aba | Cartões |
|-----|---------|
| **Ficha** | Cartão (retrato, nome, Título, Espécie, Idade, Tamanho, Renome, Pratas, Nível e XP, Pontos de Estória, Alinhamento com 3 caixas + e 3 −) · **Limites** com as Condições de cada um · **uma coluna por Tema** (Aspectos, Defeito, Objetivo com marcos, 2 Treinos com SA e SN) |
| **Mochila** | itens com caixa de equipar, Carta de Item ao lado, Kits com 5 usos |
| **Laços** | Laços com Nível, Promessas com 5 marcos, Renome e Postura das facções |
| **Arquétipos** | a lista completa, para escolher o que treinar |
| **Anotações** | Diário, Histórico e Jornal |

O Nível aparece num **losango**: dourado no Aspecto, vermelho no Defeito, apagado no que falta aprender.

## 4. Formas de ação e Habilidades
**Formas** e **Habilidades** são coisas diferentes. Antes, o documento chamava as Formas de "Habilidades"; o nome passou a ser o do livro.

### Formas de ação
O jeito como um Aspecto age no mapa. Só existem porque o jogo tem grade:

| Forma | Alcance e área | Aplica |
|-------|----------------|--------|
| Golpear | 2 quadrados, 2 × 2 | ferimento |
| Projetar | 16, 2 × 2 | ferimento ou Condição |
| Espalhar | 10, 4 × 4, com metade do Poder | em todos na área; cada alvo reage |
| Impor | 10, 3 × 3 | Condição negativa |
| Proteger | aliado a até 6 | `Protegido`, que soma nas Reações |
| Deslocar | até 5 quadrados | move a si ou ao alvo |
| Tratar | 2 quadrados | tira Níveis de uma Condição |
| Perceber | raio de 10 | revela Rótulos, Limites e quem está escondido |

### Habilidades
A lista do livro (p. 26 a 29). Um Aspecto ganha uma ao chegar ao **Nível 3** e outra ao **Nível 6**. Repetir a mesma no 6 a torna **Nível 2**. O jogo só oferece as que fazem sentido para o Aspecto, por uma lista em dados: é o papel que o livro dá ao Narrador. A Habilidade se anuncia **antes** de rolar; só as de gatilho, como Salvaguarda e Ação Surpresa, aparecem na hora.

| Habilidade | No jogo |
|------------|---------|
| **Rapidez** | 1 ação a mais por turno, só com este Aspecto. Nv. 2: duas |
| **Poderoso** | conta 1 Nível acima, fora do teto de 12, e ganha ±2 por Nível de diferença contra o Aspecto do alvo, até ±6. Nv. 2: 3 Níveis |
| **Ação Surpresa** | 1 vez por Cena, age fora do turno: botão sempre à vista. Nv. 2: duas |
| **Maestria** | custo −2 em Mana ou ingredientes, nunca abaixo de 1. Nv. 2: −6. Em magia, quer dizer aplicar 5 de Poder e pagar 3 |
| **Multiplicar** | 1 vez por Cena, dobra o Poder, e a Mana gasta. Nv. 2: quadruplica |
| **Golpe Descuidado** | +3 de Poder e fica `Exposto 2`. Nv. 2: +6 e `Exposto 4` |
| **Precisão** | ignora Poder da Reação igual ao Nível do Aspecto. Nv. 2: ignora também os itens dela |
| **Defensor** | o cansaço de reagir só começa na quarta Reação. Nv. 2: nunca começa |
| **Salvaguarda** | 2 vezes por rodada, reage no lugar de um aliado próximo. Nv. 2: quatro |
| **Contra-Ataque** | se a Reação passa do ataque, a sobra mais metade do Nível volta no atacante. Nv. 2: o Nível inteiro |
| **Auto Defesa · Fortitude · Guarnecido** | soma o Nível do Aspecto ao Limite de Corpo, Mente ou Espírito. Nv. 2: o dobro |
| **Resistência** | reduz um tipo de Condição no Nível do Aspecto. Nv. 2: o dobro |
| **Recuperação** | a cada Cena nova ou Descanso, as Condições negativas caem 1 Nível. Nv. 2: 3 |
| **Curador** | ao tratar, soma o Nível da Condição depois da rolagem. Nv. 2: o dobro |
| **Furtivo** | soma metade do Nível, a mais, ao agir escondido. Nv. 2: o Nível inteiro |
| **Rastreador** | soma metade do Nível ao procurar, e revela uma informação do alvo. Nv. 2: inteiro |
| **Perceptivo** | +2 ao buscar informação, e uma a mais. Nv. 2: +4 e duas |
| **Tática** | armadilhas com +2 de Poder. Nv. 2: +6 |
| **Relicário** | itens criados com +2 de Poder. Nv. 2: +6 |
| **Duração** | os efeitos duram mais rodadas, o Nível do Aspecto. Nv. 2: o dobro |
| **Engrandecer** | a área cresce um passo: 2 × 2 → 4 × 4 → 6 × 6. Nv. 2: dois passos. Na Falha, fica `Sobrecarregado 3` |
| **Segunda Chance** | 1 vez por Cena, rola de novo o menor dado. Nv. 2: duas vezes, com +4 só na rolagem |
| **Afortunado** | numa Rolagem de Sorte ligada ao Aspecto, um Azar vira Neutro. Nv. 2: vira Sorte |
| **Berserker** | soma metade dos ferimentos de Corpo ao Poder. Nv. 2: todas as Condições negativas |
| **Gigante na Batalha** | ignora 1 passo de Desvantagem por tamanho ou número. Nv. 2: três |
| **Inabalável** | Condições da Cena que atrapalham contam metade. Nv. 2: não contam |
| **Laço Inquebrável** | o Laço soma em dobro. Nv. 2: em triplo |

São 29, contando as três de Limite. **Falha e Falha Crítica** têm o custo que o livro diz. Na v1.0.0 entram em dois lotes: 15 na F1-13 e o resto na F3-01.

## 5. Evolução
O livro tem cinco caminhos, e "ninguém sobe de nível" (p. 44). O jogo usa **quatro deles** e guarda a barra de XP, que o Pedro decidiu, como **medida** por cima. O quinto, a Guilda, fica para depois.

| Caminho | Como avança | Recompensa |
|---------|-------------|------------|
| **Treino** | Sucessos nas rolagens com o Aspecto | o Aspecto sobe 1 Nível |
| **Objetivo** | 6 marcos | **Realização**: o Tema muda, ou nasce outro; 1 PE |
| **Promessa** | 5 marcos | Laço +2, 1 PE e uma recompensa à escolha |
| **Quase Morte** | sobreviver à Rolagem de Morte | Cicatriz, algo que fortalece e 1 PE (§15) |

### Treino
**Dois espaços por Tema**, com um Aspecto que já se tem ou um da lista que se quer aprender (p. 25). Todos treinam ao mesmo tempo.

| Resultado | Sucessos (SA) |
|-----------|:---:|
| Sucesso Crítico | +2 |
| Sucesso ou Parcial | +1 |
| Falha | 0 |
| Falha Crítica | −1 |

| Para chegar a | 1 (novo) | 2 | 3 | 4 | 5 | 6 |
|---------------|:---:|:---:|:---:|:---:|:---:|:---:|
| Sucessos necessários (SN) | **3** | 6 | 12 | 18 | 24 | 30 |

- Conta **toda** rolagem em que o Aspecto entrou, como primeiro ou segundo, inclusive Reações. Com dois Aspectos por rolagem, um golpe treina dois.
- Para um Aspecto novo, contam as rolagens em que ele **apoiaria**.
- **Precisa haver risco**: alvo hostil, Desafio aberto ou ação de Acampamento. Bater numa parede não treina. *Proposta de trava: até 6 Sucessos por Aspecto em cada Cena.*
- Sucessos necessários = Nível **atual** × 6.
- **Pré-requisito** (p. 25): um Aspecto novo de magia, veneno ou saber pede professor, grimório ou Laço com quem saiba. Os outros aprendem-se fazendo.
- **Professor ou grimório**: uma Vantagem por Nível que ele tem acima do seu.

### Objetivo e Realização
Cada Tema tem um Objetivo, escolhido de **modelos** que o jogo sabe acompanhar e que o jogador batiza:

| Modelo | Marca Avanço | Marca Abandono |
|--------|--------------|----------------|
| Ser alguém em `lugar` | subir a Postura ou o Renome ali, cumprir missão dali | crime ali, missão perdida ali |
| Proteger `pessoa` | Laço que sobe, perigo afastado | deixar em perigo, quebrar Promessa |
| Derrotar `inimigo` | pista, servo vencido, confronto | pacto ou trégua com ele |
| Dominar `Aspecto` | cada Nível ganho, professor achado | abandonar o Treino |
| Descobrir `segredo` | cada pista | mentir sobre ele, vender a pista |
| Possuir `casa, loja ou item` | juntar, negociar, comprar | gastar com outra coisa grande |
| Pagar `dívida de honra` | cada reparação | repetir o erro |

- São 6 marcos. O jogo marca sozinho, com aviso na tela, quando o evento acontece. **O último só vem com o fato**, nunca com Ponto de Estória.
- **Completar, por Avanço ou por Abandono, é uma Realização.** Escolha:
  - **Alterar o Tema**: um Aspecto novo no Nível 2, **ou** 1 Ponto de Aspecto nele. Pode trocar ou tirar o Defeito. Novo Objetivo.
  - **Criar um Tema**, até cinco: 3 Aspectos no Nível 1 e de 2 a 9 pontos, conforme a grandeza, que vem nos dados do Objetivo. Na v1.0.0, de 2 a 5.
- Dos dois jeitos, dá **1 PE**: desistir também muda alguém (p. 24). Por Avanço, mais 5 de XP.

### Pontos de Estória
**No máximo 2 por personagem** (p. 45). Com dois guardados, o próximo se perde: o jogo avisa antes.

| Para evoluir, fora de combate | Cada PE |
|-------------------------------|---------|
| Treino | +4 Sucessos |
| Objetivo ou Promessa | 1 marco, nunca o último |
| Aspecto novo | Nível 1, na hora |
| Defeito que não seja voluntário | −2 Níveis, mínimo 1 |

**Para mudar o mundo, 1 vez por Cena, inclusive em combate**: escolhe-se um Rótulo da lista que caiba ali, faz-se uma Rolagem de Poder com o que o personagem tem de seu, e o **Poder final vira o Nível** dele.
- A lista: `Neblina`, `Chuva`, `Escuro`, `Vento Forte`, `Chão Escorregadio`, `Distraído`, `Rota de Fuga`, `Esconderijo`, `Testemunha Amiga`, `Objeto Inflamável`, `Corda à Mão`, `Armadilha Pronta` ("eu plantei uma aqui").
- Se algo protege o alvo, vira um **Desafio** de 4 a 24, e o Poder desconta dele.

**Acréscimo do jogo** (Pedro): 1 vez por Cena, gastar 1 PE para refazer uma rolagem com **+5 no Poder final**, se acertar.

### Alinhamento
O mantra do personagem, com 3 caixas positivas e 3 negativas (p. 20). Escolhe-se de 12 frases, como "Ajuda sempre os necessitados". Cada uma tem tags do que a confirma e do que a contraria, e as escolhas de diálogo, evento e missão têm as mesmas tags.
- A "sessão" do livro vira **o dia**: ao dormir, o jogo confere o que aconteceu e marca no máximo uma caixa.
- Três positivas: 1 PE, e recomeça. Três negativas: pode trocar de mantra.

### Nível e XP
Não é do livro. É a **medida** que o Pedro quis na ficha, e o jogo precisa dela para calibrar chefes, regiões e companheiros.

> Sobe ao juntar **XP = Nível × 10**. O que sobra passa adiante.

| Conquista | XP | Quem ganha |
|-----------|:---:|-----------|
| Completar um Treino | o Nível que o Aspecto alcançou | quem treinou |
| Realização por Avanço, Promessa, missão, Questline ou Ato | 5 | quem cumpriu, ou o grupo presente |

| Do Nível | 1 → 2 | 2 → 3 | 3 → 4 | 4 → 5 | 5 → 6 | 6 → 7 |
|----------|:---:|:---:|:---:|:---:|:---:|:---:|
| XP somado | 10 | 30 | 60 | 100 | 150 | 210 |

- **Cada Nível dá 1 Ponto de Estória e 2 pontos para as barras**: +2 em uma, ou +1 em duas (Pedro, 16/12/2026). É uma diferença do jogo: no livro, o Limite não cresce com a evolução (p. 30).
- No Nível 7, são 12 pontos a mais, somando os três Limites. Quem usa magia tende ao Espírito; quem fica na frente, ao Corpo.
- Uma partida termina perto do **Nível 6 ou 7**.
- Vencer uma luta não dá XP, como no livro.
- **Nível da party**: média do grupo, arredondada.

## 6. Combate
Uma Cena de combate acontece no mapa da exploração, numa **grade dinâmica** ([ADR-0003](adr/0003-grade-dinamica-e-hexagonos.md)). De **2 a 5 personagens** contra até 8 inimigos.

### Turnos
| Regra | De onde vem |
|-------|-------------|
| **Os lados se alternam**: um seu, um deles, um seu… Quem sobra age em sequência no fim | livro, p. 35 |
| **Você começa**, a não ser que tenha sido surpreendido. Surpreendido, fica `Pego de Surpresa 2` na primeira rodada | livro |
| **Você escolhe qual personagem age** em cada vez, e pode passar | livro |
| Cada um age **uma vez por rodada** | livro |
| No turno, **duas ações**: andar até 10 quadrados, atacar, usar item, interagir, esconder-se, perceber. Pode repetir | Pedro |
| **Reagir não gasta ação** | livro |
| Uma rodada vale **20 segundos** do relógio | Pedro |

- A iniciativa por 2d12 saiu: era minha, e a do livro é mais simples e mais tática.
- **Por que duas ações, se o livro dá uma**: no livro não há mapa, e andar não custa nada. Aqui, andar é uma ação. A Habilidade **Rapidez** dá uma terceira.
- O andar pode ser dividido e desfeito até a próxima ação de outro tipo. Na grade, uma e duas ações têm cores diferentes.
- **Fugir**: levar todos a uma saída do mapa. Sempre permitido, até de chefes (p. 62), que se recuperam em parte.

### Grade dinâmica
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
- Formas: quadrado, linha, cone em degraus e anel em volta de si.
- Criatura maior é mais fácil de acertar com áreas e ocupa mais passagem; em troca, tem mais alcance e força.
- A diagonal custa 1. Aliados se atravessam, mas não param no mesmo espaço; inimigos bloqueiam.

### Posição
| Situação | Regra |
|----------|-------|
| Terreno difícil (`água`, lama) | cada quadrado custa 2 |
| Vizinho de um inimigo | cada quadrado a até 2 dele custa 2. Assim, quem está na frente protege quem está atrás |
| Cobertura, flanco, altura | uma Vantagem ou Desvantagem (§2) |
| Todo o alvo fora da linha | sem ataque |
| Entre andares | só à distância, com a linha passando por uma abertura. Cada andar soma 4 quadrados |
| **Empurrar para baixo** | o Deslocar precisa sobrar com **6 de Poder ou mais** depois da Reação |
| Queda | Ameaça de 4 de Poder por andar, e o alvo perde 1 ação ([docs/14 §3](14-mapas-andares-e-visao.md#3-andares)) |

### Ataque
1. Escolher ação, área e o par de Aspectos. A prévia mostra chance, Poder e cada tag que vai reagir.
2. Rolar 2d12 + Poder e aplicar a tabela do §2.
3. Somar os itens que reforçam: é o **Poder final** da **Ameaça**.
4. Cada alvo **reage**.
5. O que sobra vira **Condição** no Limite que a ação atinge.

> **Condição recebida = Poder final do ataque − Poder final da Reação.** Pode chegar a 0.

É a conta que o Pedro definiu para o jogo, e é a do livro (p. 43).

- **Um lançamento por ação.** Na área, cada alvo reage por si: é a "forma detalhada" (p. 39).
- O dano tem **nome e lugar**: `Corte no Braço 3`. O nome sai de uma tabela por tipo de golpe e parte do corpo, sorteada. O lugar tem tag: `perna` pesa para andar, `braço` para golpear.

### Reação
**Todo alvo pode reagir, sempre**, mesmo fora do turno (p. 43). É uma Rolagem de Poder comum: cada ponto anula 1 Nível da Ameaça.

| Jeito de reagir | Soma na rolagem | Soma no Poder final | Se anular tudo |
|-----------------|-----------------|---------------------|----------------|
| **Resistir** | não rola | armadura | — |
| **Bloquear** | Aspectos que apoiam bloquear; **escudo** | armadura | fica onde está |
| **Esquivar** | Aspectos que apoiam esquivar; Tamanho menor | nada | **sai da área**, até 3 quadrados, e escapa do empurrão |
| **Reação de Aspecto** | aquele Aspecto e um apoio | armadura, se for bloqueio | conforme o Aspecto (§3) |

- **Armadura reforça** (`Resistente` soma no Poder final). **Escudo ajuda a conseguir** (soma na rolagem). É a separação do livro (p. 37).
- Contra ataques à **Mente** e ao **Espírito**, valem os Aspectos que apoiam *resistir*; a armadura não.
- **Falha Crítica**: não anula nada e ainda recebe uma Condição.
- **Esquivar precisa de saída.** Sem espaço livre fora da área, a Reação vale só como bloqueio sem armadura.
- Se a armadura já segura tudo, o jogo resolve sozinho.

**Reagir cansa** (p. 44). Cada Reação depois da primeira na mesma rodada:

| Reação na rodada | 1ª | 2ª | 3ª | 4ª | 5ª | 6ª em diante |
|------------------|:---:|:---:|:---:|:---:|:---:|:---:|
| Modificador | — | −2 | −4 | −6 | −8 | −10 |

Vale para todos. **Cercar e atacar em sequência** é a melhor forma de furar uma defesa forte. A tela mostra o cansaço em cada token. `Resistir` não rola e não cansa.

### Teste de tempo
Ao reagir com rolagem, um marcador atravessa uma barra, e o jogador o para na faixa clara (Pedro, 16/12/2026). Soma **só na rolagem**, como o +4 da Segunda Chance do livro: muda a chance, não o Poder.

| Acerto | Na rolagem |
|--------|:---:|
| No centro | +5 |
| Na faixa | +2 |
| Fora | −1 |

- Só o jogador tem. Inimigos reagem só com os dados.
- **Acessibilidade**: `Normal`, 1,2 s; `Calmo`, 2,3 s e faixa maior; `Desligado`, +1 fixo. Trocável no meio da luta.
- O tempo nunca pressiona a **escolha**, só o teste. Código no [ADR-0014](adr/0014-reacao-com-teste-de-tempo.md).

### Limites e Condições
**Não há pontos de vida** (p. 30). Cada personagem tem três **Limites**, e as Condições negativas se acumulam **de zero até o teto**:

| Limite | Base | O que soma |
|--------|:---:|------------|
| **Corpo** | 12 | ferimentos, veneno, cansaço, fome |
| **Mente** | 12 | medo, confusão, loucura, sentimentos fortes |
| **Espírito** | 12 | maldições, corrupção, `Drenado` (a Mana gasta) |

- O teto muda por Espécie, item, pelas três Habilidades de Limite e pelos **2 pontos de cada Nível** (§5).
- Condição positiva ligada a um Limite, como `Abençoado`, aumenta o teto enquanto dura.
- **Na tela**, a barra mostra **quanto ainda resta**: começa em 12 e desce. Com 8 Níveis de Condição, restam 4. Passar o cursor lista cada Condição pelo nome.
- **Chegar a 0** é o mesmo que o livro chama de alcançar o Limite: leva à Rolagem de Morte (§15).

**Quando uma Condição pesa na rolagem**: no livro, o Narrador decide. No jogo, a tag decide. Um `Corte no Braço 3` tira 3 ao golpear, mas não ao falar. Ferimento sem lugar não atrapalha nada, só ocupa o Limite. Vale apenas **a pior** de cada grupo, para os feridos não entrarem numa espiral.

**Duração** (p. 41), em dados:

| Tipo | Some | Exemplos |
|------|------|----------|
| De rodada | depois de tantas rodadas quanto o Nível | `Cego`, `Preso`, `Amedrontado`, `Protegido` |
| De Cena | no fim da Cena | `Pego de Surpresa`, `Distraído`, `Furioso` |
| De Descanso | ao dormir | `Cansado`, `Com Sono` |
| A tratar | só com tratamento | ferimentos, maldições |
| **Crescente** | só com tratamento, e **piora** a cada rodada ou período | `Em Chamas`, `Envenenado`, `Sangrando` |

`Preso` e `Congelado` não deixam andar; gastar uma ação faz uma Rolagem de Poder contra o Nível. `Atordoado` tira uma ação.

### Recuperação
**Tratar é Aplicar Poder** sobre a Condição: cada ponto tira 1 Nível (p. 41). O Aspecto precisa combinar: medicina não cura medo.

- **Cada personagem trata a mesma Condição uma vez por Cena.** Por isso, quem tem menos Poder começa.
- Um Acampamento ou uma Estadia é uma Cena nova: pode-se tentar de novo.

| Como | Efeito |
|------|--------|
| Aspecto de tratar, ou Primeiros socorros | Poder final contra a Condição |
| Poção e remédio | a Carta de Item diz o Poder: `Cura 4` tira 4, sem rolar |
| Curandeiro da vila | trata por Pratas: 10 por Nível |
| Comer | acaba com a `Fome` |
| Dormir | acaba com `Cansado` e `Com Sono`; pode dar `Descansado 2` |
| **Mana** | `Drenado` cai 1 por período, 3 ao comer, 4 ao acampar, 8 ao dormir numa cama |

- **Dormir não fecha ferimento.** É a mudança que mais pesa em relação à versão anterior: agora o grupo precisa de quem cure, de remédio ou de um curandeiro.
- **Fome** voltou, leve: um dia inteiro de viagem sem comida dá `Fome 1`, que cresce 1 por dia.
- Os números de recuperação do `Drenado` são propostas. O custo das magias está no §14.

### IA dos inimigos
- Usam as mesmas regras: dois Aspectos, Condições e Reações, com o cansaço.
- **Quem não alcança ninguém se esconde**, fora da linha de visão.
- **Quem é atingido entra na luta**, mesmo sendo de outro bando, e age na rodada seguinte.
- Cada um tem um **comportamento** em dados. A IA avalia a prévia das ações em até 24 posições e escolhe entre as melhores. Lobos cercam, para cansar a Reação; saqueadores fogem quando passam da metade do Limite.

### Força dos inimigos
Um inimigo comum tem Limites baixos: o goblin do livro tem 3 em cada (p. 30).

| Nível de referência | Limites | Ataque | Item | Reação | Armadura | Exemplo |
|:---:|:---:|:---:|:---:|:---:|:---:|---------|
| 1 | 3 | 3 | +2 | 2 | 0 | goblin, rato |
| 2 | 4 | 4 | +1 | 3 | 0 | lobo |
| 3 | 6 | 5 | +1 | 4 | 1 | saqueador |
| 5 | 8 | 7 | +2 | 6 | 1 | soldado, urso |
| 7 | 12 | 9 | +3 | 8 | 2 | elite da Terra Corrompida |

"Ataque" e "Reação" já somam os dois Aspectos. Um dos três Limites costuma ser menor: é o **Defeito escondido** em escala pequena.

| Quem | De onde vem a força |
|------|---------------------|
| **Comuns e criaturas** | próprios e fixos. Um lobo da Floresta é sempre o mesmo lobo |
| **Chefes e tenentes** | acompanham o Nível da party, com piso da região |

### Chefes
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
- **Características Lendárias são itens**: podem ser quebradas na luta e **saqueadas** depois.
- **Defeitos escondidos**: quem explora um soma o Nível dele à rolagem. Descobrem-se com Perceber, Reconhecimento ou Reunir informações.
- **Covil**: o chefe gasta Poder para criar Rótulos no mapa, como `Teto Instável`.

### Metas de balanceamento
Simulação de 16/12/2026, de 600 a 2.000 lutas por caso, com as regras deste documento: dois Aspectos, duas ações, cansaço da Reação, sem tática, sem cura e sem Habilidades. Na primeira rodada, uma ação vai para se aproximar; depois, 70% atacam duas vezes. Teste de tempo neutro.

| Grupo | Inimigos | 2 contra 3 | 3 contra 4 | 5 contra 7 | Rodadas | Golpe médio |
|-------|----------|:---:|:---:|:---:|:---:|:---:|
| começo: ataque 6, Reação 4 | Limite 3 | 100% | 100% | 100% | 2 | 5,4 |
| começo | Limite 6 | 80% | 92% | 95% | 3 | 3,8 |
| meio: ataque 8, Reação 6 | Limite 6 | 100% | 100% | 100% | 2 | 7,7 |
| meio | Limite 8 | 69% | 84% | 84% | 3 | 6,2 |
| fim: ataque 11, Reação 9 | Limite 8 | 100% | 100% | 100% | 2 | 13 |
| fim | Limite 12 | 72% | 86% | 86% | 2–3 | 10 |

Essas lutas usam Corpo 12. Com os pontos de barra dos Níveis todos no Corpo (16 no meio, 22 no fim), as difíceis sobem para 85% a 97% no meio e 94% a 100% no fim.

| Chefe | Corpo do grupo | Ações por turno | 2 | 3 | 4 | 5 | Rodadas |
|-------|:---:|:---:|:---:|:---:|:---:|:---:|:---:|
| Menor, grupo no começo | 12 | 1 | 92% | 90% | 99% | 99% | 2–3 |
| Chefe, grupo no meio | 14 | 1 | 94% | 94% | 99% | 99% | 2–3 |
| Chefe, grupo no meio | 14 | 2 | 49% | 50% | 75% | 73% | 2–3 |
| Lendário, grupo no fim | 18 | 1 | 100% | 100% | 100% | 100% | 2 |
| Lendário, grupo no fim | 18 | 2 | 84% | 87% | 98% | 97% | 2–3 |

- **As regras do livro funcionam sem base fixa.** O golpe inicial causa de 3 a 5 Níveis, porque dois Aspectos entram na rolagem. Isso resolve o "sempre 1" do protótipo.
- **As categorias de chefe do livro casam com os atos**: Menor no 1, Chefe no 2, Lendário no final. Um Lendário contra um grupo de começo vence quase sempre.
- **As barras que crescem pedem um final mais forte**: com uma ação, o Lendário perdia sempre. Com duas, volta a ameaçar. Para o Chefe do meio, duas ações são demais e uma é pouco: o Covil e as Habilidades dele fecham a diferença, na F1-08.
- **As lutas estão curtas**: 2 a 3 rodadas, e a meta era 3 a 5. No mapa, com distância e cobertura, devem crescer. Se não, a F1-08 sobe a Reação e a quantidade dos inimigos, não o Limite.
- Um grupo com só um Aspecto bom por rolagem sofre: com ataque 4, vence 20% contra inimigos de Limite 6. A criação deve sugerir pares.

**Metas**: combate comum em 3 a 5 rodadas; 85% ou mais para quem usa o terreno, 60% a 85% para quem o ignora. Chefe em 4 a 8 rodadas.

## 7. Itens e equipamento
Todo item é um conjunto de Rótulos (p. 36). Cada Rótulo entra de **um** jeito, escrito nos dados:

| O Rótulo… | Entra | Exemplos |
|-----------|-------|----------|
| **ajuda a conseguir** | na rolagem | escudo ao bloquear, corda ao escalar, lamparina ao procurar |
| **reforça o efeito** | no Poder final | `Cortante` da espada, `Resistente` da armadura |
| **só permite** | não soma | `Retornável`, `Voador` |

- **Rótulo óbvio vale 1**: toda espada é `Cortante 1`. A Carta de Item traz os outros, de 1 a 6: `Afiada 2`, `Flamejante 2`.
- **Arma e Aspecto precisam combinar.** Espada não ajuda quem atira flechas.
- **Lendário**: um Rótulo de Nível 5 ou mais, ou uma habilidade única.
- **Três espaços** em uso por personagem: arma, armadura e amuleto. Escudo ocupa a mão livre. *(do jogo)*
- **Itens se quebram** com 6 Níveis de Rótulos negativos. Só estragam por Falha Crítica, por golpe que mire o item ou por Característica de chefe: não há desgaste por uso.
- **Kits** têm 5 usos e um ofício: Aventureiro, Caçador, Curandeiro, Herbalista, Ferreiro. Gastar um uso dá um item da lista daquele Kit, ou serve de ferramenta.
- **Mochila por personagem**; as Pratas são do grupo. No combate, usar item é 1 ação. "Dar para" passa a outro.
- Começa-se com **três itens e um Kit** (p. 20).

**Itens achados** (p. 56): o jogo rola a Qualidade, que diz quantos Rótulos o item tem. Depois, 1d6 para o Nível de cada um.

| 2d12 | Qualidade | Rótulos |
|:---:|-----------|:---:|
| 2–4 | Lixo | 0 |
| 5–8 | Ruim | 1 |
| 9–12 | Comum | 2 |
| 13–16 | Bom | 3 |
| 17–20 | Poderoso | 4 |
| 21–24 | Excepcional | 5 |

Itens ruins tendem a Rótulos negativos. Na v1.0.0, o Nível é limitado pela região, para uma espada de Nível 6 não sair de um baú da vila. *(proposta)*

### Criar e consertar
Uma Rolagem de Poder com Aspectos que apoiam *criar*, no Acampamento ou numa oficina (p. 54). O Poder final vira Rótulos na Carta de Item, escolhidos de uma lista que combina com os Aspectos usados.

| | Ingredientes | | Ingredientes |
|---|:---:|---|:---:|
| Consumível | 2 a 6 | Armadura leve | 4 |
| Arma pequena | 3 | Armadura marcial | 6 |
| Arma média | 5 | Armadura pesada | 8 |
| Arma grande | 7 | Aprimorar ou consertar | metade |

Ingredientes são contados por tipo, não por receita: `metal`, `couro`, `madeira`, `erva`, `essência`. Um ingrediente raro passa o próprio Rótulo: `Escama de Dragão` dá resistência a fogo.

## 8. Companheiros
O grupo vai de 2 a 5 personagens, contando o protagonista. O jogador controla todos no combate. A opção "agir sozinho", por personagem, usa a mesma IA dos inimigos. Há dois tipos, e dá para misturar (Pedro, 16/12/2026):

| | **Criado pelo jogador** | **NPC pronto** |
|---|---|---|
| Quem é | o jogador monta tudo | morador do mundo, com nome, rotina e história |
| Nível | **sempre o mesmo do protagonista** | o **próprio**, maior ou menor |
| Como entra | no começo do jogo ou numa taverna | conversa, Quest ou Promessa cumprida |
| Laço, opiniões e missão pessoal | Laço, sem opiniões | sim |
| Pode discutir, partir ou trair | não | sim |

### Laços
São a relação entre dois personagens, de **−6 a +6** (p. 21). **Substituem a Confiança** de 0 a 5.

- Laço novo começa no 1; os que vêm do Histórico, no 2 ou 3.
- **Soma na rolagem** quando o outro está na Cena e a ação é por ele ou com ele: proteger, flanquear junto, tratar. Pode atrapalhar: com um Laço alto, ver o outro cair dá `Abalado` do mesmo Nível.
- **Sobe ou desce** por fatos, com aviso: escolhas que o outro aprova, salvar, conversar no Acampamento. No máximo 1 por dia, fora Promessas.
- **Cada lado tem o seu**: o que você sente e o que ele sente podem ser diferentes.

| Laço do NPC com você | Efeito |
|:---:|--------|
| +3 | abre a missão pessoal |
| +5 | ação conjunta: um reage pelo outro 1 vez por Cena |
| 0 ou menos | avisa; se cair mais, vai embora |
| abaixo de 0 | vira **Inimigo** |
| −6 | vira **Nêmesis** e caça você |

### Criados
- Sobem de Nível com o protagonista, pela barra de XP dele. Treinos, Objetivos e Pontos de Estória são próprios.
- Criado no meio do jogo, entra com os pontos da Idade e mais **6 Sucessos de Treino e 2 pontos de barra por Nível acima do 1**.
- Máximo de 4, o que cabe no grupo.

### NPCs prontos
São **4 na v1.0.0**, cada um com uma Questline pessoal e barra de XP própria.

| Nível ao entrar | Onde vive | O que pede |
|:---:|-----------|------------|
| 1–2 | vila inicial | uma conversa |
| 3 | Planície | uma Quest |
| 4–5 | Montanha | uma Quest difícil ou Postura +2 |
| 6 | borda da Terra Corrompida | uma **Promessa cumprida** e chegar até lá vivo |

- Quem é forte não obedece a qualquer um: com Laço baixo, pode recusar uma ordem arriscada **fora** do combate, nunca dentro.
- Todos têm 3 Temas, Alinhamento e **3 opiniões** em dados: o que aprovam, o que reprovam e do que têm medo.
- Quem fica de fora volta para casa e segue a própria rotina.

## 9. Fora do combate
### Desafios
Um obstáculo que nenhum golpe resolve é um **Desafio de Nível 4 a 24** (p. 42). **Substitui a Oposição** de 0 a 6. O grupo soma Poder até alcançar o Nível.

| Nível | Tamanho | Exemplos |
|:---:|---------|----------|
| 4–6 | simples | porta trancada 5, tronco na estrada 4, guarda desconfiado 6 |
| 7–12 | sério | penhasco 8, rio cheio 9, fechadura mágica 12 |
| 13–16 | grande, ocupa a Cena | atravessar a montanha 14 |
| 17–20 | épico | tempestade 18 |
| 21–24 | lendário | muda a história |

1. O jogo mostra o Nível e o **prazo**, se houver, em rodadas ou períodos.
2. Cada personagem escolhe **um jeito**: qualquer Aspecto cujas tags combinem com as do obstáculo.
3. O Poder final desconta do Nível. Numa Falha, 1. Numa Falha Crítica, nada, e vem uma Condição.
4. Fora de combate, cada rodada gasta tempo do relógio: insistir é possível, e custa.
5. Prazo vencido: acontece o que estava escrito. Nunca é "nada".

**Quando não há rolagem**: se não há risco nem prazo, a ação só acontece (p. 35). Uma porta trancada numa casa vazia abre, e o tempo passa.

**Regra de produção**: todo Desafio obrigatório tem ao menos 3 jeitos, e um deles não exige Aspecto.

### Conversa
Convencer, mentir ou intimidar é uma Ameaça à Mente do outro, e ele **reage** com os próprios Aspectos. O que passa vira `Convencido`, `Enganado` ou `Amedrontado`, e a fala muda conforme o Nível. Entram Título, Laço e Postura.

### Rolagem de Sorte
**3d6, cada dado lido sozinho** (p. 40): 1–2 vale −2, 3–4 vale 0, 5–6 vale +2. O total vai de −6 a +6 e vira **Pontos de Sorte**, gastos em Rótulos.

| Total | −6 | −4 | −2 | 0 | +2 | +4 | +6 |
|-------|:---:|:---:|:---:|:---:|:---:|:---:|:---:|
| Chance | 4% | 11% | 22% | 26% | 22% | 11% | 4% |

| Onde o jogo usa | O que decide |
|-----------------|--------------|
| Clima, a cada dia | Azar traz `Chuva`, `Nevoeiro`; Sorte, `Céu Aberto` |
| Trecho de viagem | se vem evento bom, ruim ou nenhum |
| Baús, saque e estoque de loja | quantidade e qualidade |
| Regiões, a cada estação | `Seca`, `Colheita Farta` ([docs/15](15-mundo-vivo-e-npcs.md)) |
| Rolagem de Morte | §15 |

O jogo sorteia quais Rótulos, de uma tabela por região, e o jogador vê os dados.

### Armadilhas
São uma Ameaça escondida (p. 39). O Poder de quem monta vira o Poder dela. O gatilho é pisar na área. Para notar, é preciso Poder igual ou maior. Quem cai **reage com −2**.

## 10. Furtividade
Estar escondido é uma **Condição** (p. 40).

1. **Esconder-se** é uma Rolagem de Poder com os Aspectos que apoiam *esconder* e as Condições da Cena. O Poder final vira `Furtivo N`.
2. Quem pode ver ou ouvir **rola para perceber**. A escuridão subtrai dele.
3. **Poder igual ou maior que N**: achou, e avisa os outros. **Menor**: não achou, mas N **cai** esse tanto.
4. **Manter-se escondido** pede rolar de novo a cada rodada, ou a cada 5 segundos na exploração. O novo Poder **substitui** o anterior, sem somar.

| Condição da Cena | Na rolagem de quem se esconde |
|------------------|:---:|
| `Breu 5`, sem luz | +5 |
| `Escuro 3`, noite | +3 |
| `Penumbra 2`, mato alto, multidão | +2 |
| `Chuva 2`, cachoeira, taverna cheia | +2 |
| Dia claro ou tocha por perto | −2 |
| Andar normal | −2 |
| Correr (`Shift`), lutar, quebrar algo | encerra |

- A visão dos outros usa as mesmas regras do jogador: paredes, portas, luz e andares. Olhar para cima é uma Desvantagem.
- Atacar escondido é uma Vantagem, o alvo reage com −2, e encerra.
- Inimigos também se escondem. **Quando um inimigo escondido passa no teste, o jogo não avisa**: é o "rolar em segredo" do Narrador.
- **Na tela**: o número sobre o token e a área de visão de quem está perto. Quem desconfia mostra um `?`; quem notou, um `!`.

Para não rolar a cada 5 segundos na frente do jogador, a rolagem de manter aparece como uma barra que oscila; os dados só surgem quando alguém está por perto.

## 11. Renome e Postura
O livro separa duas coisas, e o jogo também:

**Renome** é **até onde vai a sua fama** (p. 19). Um número só, de 1 a 6, por personagem:

| 1 | 2 | 3 | 4 | 5 | 6 |
|---|---|---|---|---|---|
| Grupo | Vila | Cidade | Reino | Continente | Mundo |

Na v1.0.0, vai-se de 1 a 4. Diferença de Renome é Vantagem em conversas.

**Título** é o nome que a fama tem: `O Matador de Feras`. Conquista-se por atos. Invocado, vale o Renome, positivo ou negativo, conforme quem ouve.

**Postura** é **como cada cidade, facção e espécie vê você**, de **−6 a +6**. Diz o sinal. É o que o Pedro pediu como Renome positivo e negativo por grupo; a escala caiu de 12 para 6, a mesma dos Laços.

| Postura | Como o tratam |
|---------|---------------|
| +5 e +6 | presentes, abrigo, gente que luta ao seu lado |
| +4 | portas abertas, segredos, grandes descontos |
| +2 e +3 | preços melhores, missões de confiança |
| +1 | simpatia |
| 0 | desconhecido |
| −1 | frieza, preços piores |
| −2 e −3 | recusam serviço; guardas vigiam |
| −4 | hostis: tentam expulsar ou **prender** |
| −5 e −6 | **caçam**: grupos viajam atrás de você |

| Ato | Postura |
|-----|:---:|
| Cumprir missão ali | +1 |
| Salvar alguém importante ou a cidade | +2 |
| Roubar, mentir e ser pego, ferir um morador | −1 |
| Matar um morador | −2 |
| Matar criaturas da espécie | −1 a cada 6 |

**O Renome sobe** quando um feito corre longe: chefe vencido, cidade salva, crime grande. No livro, quem decide é o Narrador; aqui, cada feito traz nos dados o alcance que tem.

- **Só conta o que alguém viu** ou soube por rumor ([docs/15](15-mundo-vivo-e-npcs.md)). Um crime sem testemunhas não existe.
- O mesmo ato agrada a uns e irrita outros.
- **Espécies** também lembram. Quem mata lobos demais é caçado por matilhas.
- Conversa usa o Renome e a Postura de **quem fala**. Caçadores procuram **quem fez**.
- **Preso**: pagar multa, cumprir alguns dias, ou fugir.
- Os caçadores são grupos do mundo vivo, com o costume `caçador`: dá para vê-los no mapa e despistá-los.

## 12. Protagonista e criação
O protagonista é **um camponês comum de Zehenya**. Não vem de outro mundo, nem de uma profecia.

**Passos**, na ordem do livro (p. 13):

| Passo | No jogo |
|-------|---------|
| Cartão | nome, retrato, borda, cor, **Idade** (padrão Adulto), Tamanho (Médio) |
| Espécie | **Humano** na v1.0.0. O capítulo de Espécies não veio no PDF; as outras entram como dados |
| Histórico | **3 Rótulos de Background** e uma frase livre para cada |
| Alinhamento | um mantra, de 12 |
| Três Temas | nome livre, 3 Aspectos, 1 Defeito e 1 Objetivo cada |
| Pontos de Aspecto | os da Idade: **6 para Adulto** |
| Defeito voluntário | opcional |
| Mochila | 3 itens e 1 Kit, sugeridos pelos Aspectos; Pratas: 3d6, o segundo menor × 100 |
| Laços | com o companheiro criado, se houver: Nível 2 |

Um botão **Sortear** preenche tudo, e a tela **sugere pares** de Aspectos que se apoiam.

### Background
| Rótulo (exemplos) | Efeito |
|-------------------|--------|
| `filho de ferreiro` | apoia *criar* com metal; começa com uma arma `Afiada 1` |
| `desertor` | conhece soldados; Postura −1 com a guarda |
| `criado entre lobos` | Postura +2 com lobos, −1 com a vila |
| `órfão do templo` | lê escritos antigos |
| `contrabandista` | sabe caminhos; Postura +1 com bandos |

- Cada um dá **uma** vantagem de regra e abre falas e escolhas. O Rótulo vale +2 quando combina, como os de Espécie.
- São de 18 a 24 na v1.0.0. O Pedro escreve a lista antes da F1-10.

## 13. Dinheiro e posses
A moeda é a **Prata** (p. 20), no lugar do Eiro.

**Preço de item** (p. 56), que resolve boa parte da tabela:

> **Pratas = Níveis dos Rótulos positivos × 30 − Níveis dos negativos × 10**

Uma espada `Afiada 2`, `Flamejante 2` e `Lascada 2` custa 100. Postura, Laço com o lojista, estoque e *Barganha* mudam o valor final.

| Compra | Para que serve |
|--------|----------------|
| **Itens** | pela fórmula |
| **Montarias** | viajam 2 hexágonos de estrada por período; carregam mais |
| **Casas** | cama própria, baú, companheiros moram lá; Postura +1 na cidade |
| **Lojas** | renda por semana, que depende das caravanas que chegam |

> **Montarias, casas e lojas**: o livro não dá preço. Continuam decisão do Pedro, antes da F2-06.

## 14. Magia
Basta ter um **Aspecto Mágico** (p. 65). O livro permite dois tipos:

| Tipo | Como funciona | No jogo |
|------|---------------|---------|
| Com nome de **Forma** (`Magia de Fogo`) | mais fundo, uma coisa só | **é como os nossos funcionam**: Fogo, Raio, Cura… |
| Com nome de **Escola** (`Elementarista`) | uma Forma nova a cada Nível | depois da v1.0.0 |

**Os quatro Métodos da Mana** (p. 63) dizem como a Forma chega ao mapa:

| Método | O que é | Formas de ação |
|--------|---------|----------------|
| **Assimilar** | a Mana dentro de si | tratar a si, transformar-se |
| **Envolver** | em volta do corpo | proteger, reagir, arma encantada |
| **Projetar** | para longe | Projetar, Espalhar |
| **Injetar** | em outro ser ou objeto | tratar outro, encantar item |

**Injetar num ser vivo sem ele querer é crime** em quase todos os reinos: com testemunha, Postura −2.

| Escola | Aspectos do jogo, proposta |
|--------|----------------------------|
| Elementarística | Fogo, Raio, Gelo, Vento, Chuva |
| Ilusão | Ilusão, Sombra |
| Taumaturgia | Cura, Luz, Bênção, Exorcismo, Santuário, Barreira, Runas |
| Conjuração | Conjurar, Companheiro animal, Passo |
| Arcanismo | Arcano, Telecinese, Tempo, Drenar |
| Druidas, fora das Escolas | Raízes, Ervas, Espinhos, Enxame, Forma de fera |

### Custo da magia
**A magia custa o Poder que você põe nela** (Pedro, 16/12/2026). Cada ponto de Poder gasto vira 1 Nível de `Drenado`, que desconta do Espírito.

1. Escolher a magia e rolar, como em qualquer ação. O resultado diz o **Poder disponível**.
2. **Decidir quanto usar**, de 1 até esse total. Mais Poder: mais Mana, e mais Níveis de Condição para criar.
3. Dividir esse Poder entre os efeitos e alvos que a magia permite.

| Exemplo: 9 de Poder disponível, 10 de Espírito restando | Gasta | Espírito fica em |
|------------------------------------|:---:|:---:|
| `Queimadura 9` | 9 | 1 |
| `Queimadura 4` e `Cego 2` | 6 | 4 |
| só `Queimadura 3`, para acabar com um ferido | 3 | 7 |

- A escolha vem **depois** da rolagem (Pedro, 16/12/2026): combina com *Multiplicar*, que no livro dobra o Poder e a Mana após a rolagem (p. 27), e ninguém paga por um Poder que não saiu.
- **Falha**: o resultado é 1, mais o bônus de magia abaixo. **Crítico**: o dobro fica disponível, mas usá-lo também custa.
- **Em área**, paga-se uma vez, não por alvo.
- **Reação mágica** segue a mesma conta: anular 5 Níveis custa 5.
- **Curar com magia** também: tirar 4 Níveis de um ferimento custa 4 de Espírito.
- **Itens que reforçam**, como um cajado, somam de graça, mas no máximo o mesmo tanto de Poder gasto *(proposta)*. Sem isso, gastar 1 ponto com um bom cajado seria sempre a melhor magia.
- **Um Aspecto mágico que só apoia** uma ação comum não gasta Mana.
- **Gastar tudo é possível.** Se o Espírito chegar a 0, vem a Rolagem de Morte. O jogo pede confirmação antes.
- Inimigos pagam igual. Os que usam magia têm o Espírito mais alto, escrito nos dados.

Com 12 de Espírito, isso dá de 2 a 3 magias cheias por luta, ou várias pequenas. Subir o Espírito ao passar de Nível, *Guarnecido*, *Maestria*, *Meditação* e *Drenar* são os jeitos de durar mais.

- Em troca do custo, magia tem **+2 no Poder disponível** e **altera o terreno** (Pedro): a área vira zona com a tag do elemento por 2 rodadas.
- **Falha Crítica**: a magia volta em quem a fez, como no card do Fogo.

## 15. Morte e Cicatrizes
**Quando um Limite chega a 0**, o personagem faz a **Rolagem de Morte**, e pode morrer de vez (Pedro, 16/12/2026). É a regra do livro (p. 48): uma Rolagem de Sorte, na frente do jogador.

| 3d6 | Chance | Personagem do grupo | Inimigo ou NPC |
|-----|:---:|---------------------|----------------|
| −6 a −2 | 37% | **Morte** | morre |
| 0 | 26% | **Por um fio**: fora da Cena. Cicatriz grave, ou aposentar | fora de ação até o fim da Cena |
| +2 a +6 | 37% | **Quase Morte**: fora da Cena. Cicatriz comum | foge, e o mundo vivo se lembra dele |

**Cicatriz** traz sempre três coisas: uma marca, algo que fortalece e 1 PE. O jogo sorteia de uma tabela por Limite e tipo de golpe, e o jogador escolhe entre duas.

| Limite | Marca comum | Fortalece |
|--------|-------------|-----------|
| Corpo | `Mancando 2`, `Dor Crônica 2` | `Resistência a Venenos`, Auto Defesa |
| Mente | `Medo de Fogo 2`, `Pesadelos 2` | Fortitude, um Título |
| Espírito | `Vazio de Mana 2`, `Voz que Sussurra 2` | Guarnecido, saber mágico |

A **grave** é uma marca de Nível 6, ou a perda de um Tema. O **Agouro**, que o livro também permite, fica para depois.

**O que muda por não haver Narrador:**
- **Companheiro morto** sai do jogo. Quem fica recebe `Luto`, do Nível do Laço. Um novo companheiro criado pode ser **herdeiro**: um Bônus e um Ônus do anterior (p. 50).
- **Protagonista morto**: a história passa a um companheiro, com a mesma Herança. Se não houver ninguém, volta-se ao último save.
- **Todos fora de ação, e algum vivo**: acordam no último assentamento, 4 períodos depois, com a Influência 2 pontos maior.
- O jogo **salva sozinho no começo de cada luta**.
- **Aposentar**: o personagem vira NPC do mundo, com rotina, e pode reaparecer.

| Opção de mortalidade | Regra |
|----------------------|-------|
| **Normal** (padrão) | como acima |
| **Branda** | Azar conta como "Por um fio": ninguém morre, mas as marcas ficam |
| **Implacável** | sem save no meio da luta |

Cada queda tem 37% de chance de ser a última. Uma luta difícil derruba cerca de 1 personagem; sem tática, isso dá uma morte a cada três lutas difíceis. **É o ponto que mais muda a sensação do jogo.**

## 16. Acampamento e Estadia
| | Acampamento (p. 52) | Estadia (p. 55) |
|---|---|---|
| Onde | no caminho, 1 período | vila ou cidade |
| Ações por personagem | 2; ou 1, se for só dormir | **3 por dia**: uma por período, de manhã à noite |
| Madrugada | dorme | dorme |

| Ação | O Poder final vira |
|------|--------------------|
| Reconhecer | informações sobre hexágonos vizinhos: quem está lá, perigo, caminho |
| Armadilhas | defesa do acampamento, numa das direções |
| Treinar | Sucessos de Treino. Até 2 vezes; a segunda dá `Cansado 1` |
| Tratar | Níveis de Condição removidos |
| Criar e consertar | Rótulos no item (§7) |
| Conversar | o Laço muda, sem rolagem; pode nascer uma Promessa |
| Feitiço | Rótulo de proteção no acampamento |
| **Só na Estadia**: reunir informações | um Desafio: acumula Poder até saber |
| **Só na Estadia**: lojas | comprar, vender, encomendar |
| **Só na Estadia**: Contato | NPC com Laço positivo: vende, ensina, conta |

Na Estadia, o mapa da vila continua aberto: a ação é feita **indo até o lugar e a pessoa**, com a rotina dela valendo.

- Ao acampar, os efeitos passageiros somem, e uma Rolagem de Sorte decide se vem uma Ameaça à noite e **de que lado**. O jogo avisa o lado antes, como o livro pede.
