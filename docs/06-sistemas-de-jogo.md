# 06 — Sistemas de jogo

**A regra do jogo é o sistema Estória**, do livro do Pedro (*Estória — Livro Básico de Regras*, edição revisada de 2026, 72 páginas). Este documento diz como cada regra funciona **sem Narrador**. As páginas citadas são as do livro.

**Quem manda, em ordem** (Pedro, 16/12/2026, [ADR-0015](decisoes.md#adr-0015)):
1. o livro;
2. o que o Pedro decidiu para o jogo ([docs/16 §2](16-estoria-sem-narrador.md#2-onde-o-jogo-difere-do-livro));
3. as adaptações do Claude, marcadas aqui como **proposta**.

O que era papel do Narrador e quem faz agora, as regras que ficam para depois e as dúvidas do próprio livro estão no [docs/16](16-estoria-sem-narrador.md). **Números que não são do livro** moram em `data/rules/` e são ajustados com o simulador.

## 1. Rótulos e tags
Tudo é **Rótulo**: uma palavra que diz o que é verdade, quase sempre com Nível de 1 a 6 (p. 17). Se ajuda na ação, soma; se atrapalha, subtrai. Condições vão até 12 ([docs/09](09-combate.md#limites-e-condições)), cenário pode passar de 6 e Desafios vão de 4 a 24.

Para o programa entender uma palavra, cada Rótulo tem por baixo uma ou mais **tags**: `Corte no Braço 3` é uma Condição com as tags `ferimento` e `braço`. **É a tag que decide quando o Rótulo entra numa rolagem.** No livro, quem decide é o Narrador.

| Tipo | Cor no livro e no jogo | Nível |
|------|------------------------|-------|
| Aspecto, Defeito, Espécie | azul | 1 a 6; Espécie vale sempre ±2 |
| Condição positiva | amarelo | 1 a 12 |
| Condição negativa | laranja | 1 a 12 |
| Dano | vermelho | soma no Limite |
| Item | verde | óbvio = 1; Carta de Item, 1 a 6 |
| Renome, Título e Laço | roxo | −6 a +6 |

Sempre com ícone ou sinal junto: nenhuma informação só por cor.

Uma tag é uma palavra com efeito em regra. Personagens, itens, terreno, clima e ações têm tags, todas no mesmo sistema.

| Categoria | Exemplos | Onde aparece |
|-----------|----------|--------------|
| Elemento | `fogo` `água` `gelo` `raio` `luz` `sombra` | Ações, Aspectos |
| Ataque | `corte` `perfuração` `impacto` `disparo` | Ações, armas |
| Material | `inflamável` `metálico` `pedra` `orgânico` | Terreno, objetos, armaduras |
| Estado | `em_chamas` `molhado` `congelado` `atordoado` `oculto` `protegido` `envenenado` `amedrontado` `inspirado` `cego` `preso` `furioso` `mirando` `acelerado` | Temporários, com duração |
| Natureza | `fera` `espírito` `corrompido` `humano` | Criaturas |
| Lugar | `alto` `escuro` `estreito` `sagrado` | Terreno, clima, período |

Ids em inglês (`fire`, `flammable`); nomes em português no `pt_br.json`. Teto da v1.0.0: **30 tags**. Tag nova precisa de ao menos duas combinações. NPCs têm ainda as **tags de costume**, que não contam nesse teto ([docs/15](15-mundo-vivo-e-npcs.md)).

### Combinações de tags
Uma combinação é uma linha de dados: **quando** uma tag encontra outra, **acontece** um efeito.

| Chega | Encontra | Efeito |
|-------|----------|--------|
| `fogo` | `inflamável` | `Em Chamas 2`, Condição Crescente: +2 por rodada até ser tratada |
| `raio` | `Molhado` | **soma o Nível do `Molhado`** e salta em cadeia para outro molhado a até 4 quadrados e à vista, cada salto com metade do Poder do anterior; ninguém é atingido duas vezes (Pedro, 21/12/2026) |
| `fogo` ou `raio` | `explosivo` | o objeto explode: Ameaça em volta, sem rolagem, com `fogo` e `impacto`; o objeto some do mapa e não volta |

A tabela inteira está em `data/tags/combinations.json`, e o motivo de cada linha, em `pt_br.json`.

É o **Poder Crescente** do livro (p. 39) escrito em dados: a faísca é do jogador; a palha faz o resto.

**Fogo no chão**: quem termina o turno numa zona em chamas recebe `Em Chamas 2`, mesmo sem ser `inflamável`. Quem está `Molhado` não pega fogo.

**Água no chão**: quem termina o turno numa zona de `água` fica `Molhado 2` (Pedro, 21/12/2026). É o que prepara o raio.

### Tags no espaço
- Uma **zona** é um polígono ou círculo com tags: um trecho de grama `inflamável`, um lago `água`. Quem tem o centro dentro dela recebe as tags.
- Uma zona reage **inteira**. Um campo grande é dividido no editor em várias zonas que se tocam.
- O fogo passa de uma zona para as que a tocam, uma vez por rodada. Depois de algumas rodadas, apaga, e a zona deixa de ser `inflamável`: a grama queimada não pega de novo. Água, gelo e terra apagam antes.
- Um **objeto vivo** com tags, como o barril `inflamável` e `explosivo`, reage como uma zona pequena. O que explode some do mapa, e o save guarda isso.
- Lutador, zona ou objeto: cada um é atingido **no máximo uma vez por ação**, mesmo quando a explosão e o salto do raio passam por ele de novo.
- Ações com área criam zonas temporárias, em quadrados da grade, com duração.
- Paredes cortam a área: uma explosão não atravessa a pedra. O cálculo é o mesmo da visão.

### Ordem de resolução
1. Reunir as tags da ação: Aspectos + ação + arma ou item.
2. Reunir as do alvo: natureza + equipamento + estados + zonas onde está.
3. Aplicar as combinações que valem, em ordem de `priority` e depois de `id`.
4. Tags criadas agora **não** disparam outra combinação na mesma ação, exceto as marcadas com `spreads`.
5. Cada alvo, objeto ou zona reage no máximo uma vez por ação, e cada combinação vale uma vez nele. Isso impede laço infinito.
6. A prévia roda os mesmos passos, sem alterar o estado.
7. **Um lançamento de dados por ação.** Se a área pega vários alvos, os dados são os mesmos e cada alvo tem as próprias Vantagens. Depois, **cada alvo reage por si**.

## 2. Rolagem de Poder
Usada para atacar, reagir, vencer Desafios, tratar, criar e se esconder (p. 35):

> **2d12 + Poder.** Poder é a soma de tudo o que ajuda, menos o que atrapalha.

| Entra na rolagem | Quanto | Quem escolhe no jogo |
|------------------|--------|----------------------|
| **Aspectos** | **até dois**, somando no máximo +12 | o jogo sugere o par que mais soma na ação, e o jogador pode trocar |
| Condições suas e da Cena | o Nível; todas as que pesam somam | automático, pelas tags |
| Item que **ajuda a conseguir** | o Nível | automático |
| Laço com quem está na Cena | o Nível | automático |
| Espécie | ±2 | automático |
| Título | o Renome | automático, em conversas |
| Defeitos | −Nível de cada um | automático; todos os que cabem na Cena ou na ação |
| Vantagens e Desvantagens | ±2 por passo | automático |

| Total | Resultado | O Poder vira |
|-------|-----------|--------------|
| 6 ou menos | Falha Crítica | negativo: você recebe uma Condição desse Nível |
| 7 a 12 | Falha | 0 |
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

- **Poder abaixo de 2 conta como 2** (Pedro, 16/12/2026). Com Poder 0, 1 ou negativo, os graus dão −2, 0, 1, 2 e 4. Na Falha Crítica, o Poder negativo pesa se for pior: com −3, dá −3 (p. 36).
- Os Rótulos que só reforçam o efeito não somam numa Falha nem numa Falha Crítica: não há efeito a reforçar *(proposta)*.
- Com dois Aspectos, o golpe inicial já tem de 5 a 7 de Poder.

### Os dois Aspectos
Cada Aspecto diz, em dados, em que situações **soma**. A ação é Cortar com uma espada: Espadachim soma, Comandante não, Colérico sim. O jogo já marca o melhor par, e a prévia mostra a conta. O jogador passa ao próximo par que cabe com Q, ou clicando na linha do par.

São 14 situações: golpear, atirar, magia, bloquear, esquivar, resistir, andar, esconder, perceber, falar, negociar, tratar, criar e estudar. Cada ação cai numa delas (§4). Cada Aspecto pode filtrar pela arma (`com espada`), pelas tags do golpe e do alvo, pelo lugar, pelo que veste, por estar `oculto`, pelo Método ou pela Escola; os filtros estão em `data/aspects/` ([docs/07](07-dados-e-conteudo.md#aspectos-defeitos-e-backgrounds)). "Feras" é o alvo com a tag `beast`; ao falar ou tratar, também.

### Dividir o Poder
No livro, o jogador reparte o Poder entre vários Rótulos e alvos. O próprio livro avisa que fazer isso a todo golpe arrasta a cena (p. 39). Por isso:
- Cada ação tem uma **divisão padrão** em dados, e cada Aspecto usado acrescenta as Condições dele. Cortar com Envenenador: metade em ferimento, metade em `Envenenado`.
- Ações com dois efeitos têm três escolhas rápidas antes da rolagem: **tudo no primeiro, metade e metade, tudo no segundo**. A tecla F troca, na prévia; metade e metade arredonda para cima na Condição da ação. Os Aspectos que aplicam Condição em si mesmo ou nos aliados (`to`) entram na mesma divisão.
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

**Aspecto** é o que ele é ou sabe fazer, e **o nome diz isso**: Espadachim, Herbalista, Acrobata (Pedro, 17/12/2026). O jogador **escolhe de uma lista**, porque o programa precisa saber o que cada um faz. O nome do Tema é livre; até o jogador escrever um, o Tema leva o nome do arquétipo com mais Aspectos nele (Pedro). O tipo dele (p. 22) serve de inspiração na tela: Capacidade, Conhecimento, Classe, Povo, Devoção, História, Missão, Social, Personalidade, Natureza, Serviço ou Mistério.

**Um Aspecto não muda regra** (Pedro, 16/12/2026). Ele faz só duas coisas: **soma o Nível no Poder** quando a situação combina com ele, e **aplica Condições**, num alvo ou na Cena, condizentes com o nome. **As ações são as mesmas para todos** (§4): `Espadachim 2` soma +2 ao cortar com uma espada, e quem não tem o Aspecto corta sem esse bônus. Ação a mais, ignorar armadura, Poder fixo numa Falha, área maior: isso é **Habilidade**, e só as Habilidades mudam regras. Efeitos específicos de magia vêm das **Formas de Magia** (§14).

| Nível | 1 | 2 | 3 | 4 | 5 | 6 |
|-------|---|---|---|---|---|---|
| Grau | Novato | Aprendiz | Adepto | Especialista | Mestre | Grão-Mestre |

**Na criação, todo Aspecto começa no Nível 1.** Depois, distribuem-se os **Pontos de Aspecto da Idade** (p. 19). **Na criação, nenhum Aspecto passa do Nível 4** (Pedro, 18/12/2026); os Níveis 5 e 6 só chegam jogando (§5).

| Idade | Pontos | Defeitos a mais | No jogo |
|-------|:---:|:---:|---------|
| Criança | 2 | 1 | só NPCs, na v1.0.0 |
| Jovem | 4 | — | sim |
| **Adulto** | **6** | — | **padrão**: são os 6 pontos que o Pedro definiu |
| Velho | 8 | 1 | sim |
| Ancião | 10 | 2 | sim |
| Ancestral | 12 | 3 | só NPCs |

**Arquétipo** é só como a lista se organiza: 9 arquétipos e as 5 Escolas de Magia (§14). Não é classe, que o livro evita de propósito (p. 10).

### Defeitos
Um Aspecto negativo (p. 24). Sempre que a situação aparece, o Nível dele **subtrai** da rolagem. Quem percebe é o jogo, por condições em dados, e a prévia mostra o motivo. Se vários combinam, **todos subtraem** (Pedro, 16/12/2026).

- **Do Tema**: Nível 2. Pode subir ou descer, nunca some. Troca-se numa Realização, e cada Ponto de Estória tira 2 Níveis.
- **Da Idade**: Nível 2 cada.
- **Voluntário** (p. 24): escolha um Defeito a mais e ganhe a mesma quantidade em Pontos de Aspecto. Não baixa com Pontos de Estória. Até o Nível 3, e só os que pesam na maioria das lutas, para ninguém trocar "contra chefes" por 6 pontos (Pedro, 21/12/2026): os outros têm `voluntary: false` nos dados.
- **Esperando um sistema**: o Defeito que depende da hora do dia aparece apagado, com o motivo, e não pesa até a F3-01.
- **Acréscimo do jogo** (Pedro): quando um Defeito atrapalha, dá 1 Sucesso ao Treino mais avançado daquele Tema.

### A ficha
Os campos são os da ficha do livro (p. 69 a 72 do PDF), com a organização do DiceTag. Retratos do grupo no topo, para trocar de personagem.

| Aba | Cartões |
|-----|---------|
| **Ficha** | Cartão (retrato, nome, Título, Espécie, Idade, Tamanho, Renome, Pratas) · **Limites** com as Condições de cada um · **uma coluna por Tema** (Aspectos, Defeito, Objetivo com marcos) |
| **Evolução** | Nível, XP e Pontos de Estória · os 2 Treinos de cada Tema, com SA e SN · o que falta escolher: pontos de barra, Formas dos Níveis das Escolas, Defeitos que o PE baixa |
| **Mochila** | itens com o lugar de cada um (mão, barra rápida, em uso), Carta de Item ao lado, Kits com 5 usos |
| **Laços** | Laços com Nível, Promessas com 5 marcos, Renome e Postura das facções |
| **Arquétipos** | a lista completa, para escolher o que treinar |
| **Anotações** | Diário, Histórico e Jornal |

O Nível aparece num **losango**: dourado no Aspecto, vermelho no Defeito, apagado no que falta aprender. Os campos de sistemas que ainda não existem (Título, Renome, Objetivo, Promessas, Diário e Jornal) só aparecem quando o sistema chega (Pedro, 21/12/2026).

## 4. Ações e Habilidades
**Ações** e **Habilidades** são coisas diferentes: a ação é o que qualquer personagem pode fazer; a Habilidade é um talento do livro, e **a única coisa que muda as regras** (§3).

### Ações
**Todo personagem tem a mesma lista de ações**, em cinco grupos (Pedro, 17/12/2026). Na tela, os Itens saem da barra rápida e o Combate das mãos (§7, [docs/04](04-cenas-e-componentes.md#tela-de-combate)). Nenhum Aspecto dá ou tira uma ação: ele só muda o Modificador de cada uma (§3). Cada ação cai numa das 14 situações do §2, que dizem quais Aspectos, Condições e Defeitos pesam nela. As que já existem estão em `data/actions/`, com a situação, o alcance e a Condição que aplicam; as de Movimento que faltam entram na F3-02.

| Grupo | Ação | O que faz | Situação |
|-------|------|-----------|----------|
| **Itens** | Usar item | poção ou Kit, em si ou num aliado a até 2 quadrados: trata a pior Condição que o item trata. A poção tira um valor fixo, sem rolar; o Kit rola e gasta um uso | tratar, com Kit |
| | Trocar a arma | passa uma arma ou escudo da barra rápida para a mão | não rola |
| | Arremessar | joga um item arremessável, até 8 quadrados *(proposta)*: o golpe leva a Condição, a área e as tags do item, que se gasta, a não ser que volte | atirar |
| | Armar armadilha | põe no chão, a até 2 quadrados, uma armadilha da mochila (§9) | criar |
| | Furtar | tira de uma pessoa colada (tag `person`) 10 Pratas por ponto de Poder final, uma vez por luta (Pedro, 21/12/2026) | esconder |
| **Combate** | Cortar · Perfurar · Esmagar · Disparar | ataca com a arma de uma das mãos, nos jeitos que ela permite (abaixo) | golpear; Disparar é atirar |
| | Preparar defesa | em si ou num aliado a até 2 quadrados: `Protegido`, que soma na **próxima** Reação e se gasta *(proposta)* | bloquear |
| | Mirar | `Mirando`: soma no próximo ataque | perceber |
| | Empurrar | empurra quem está colado, até 5 quadrados | golpear |
| **Magia** | uma Forma do Grimório, por um dos Métodos dela | o que a Forma diz (§14) | magia |
| **Movimento** | Andar · Escalar · Nadar · Abaixar | até 10 quadrados, com os custos de terreno do [docs/09](09-combate.md#posição) | andar, quando há risco |
| | Soltar-se | gasta a ação numa rolagem contra `Preso` ou `Congelado` | golpear |
| | Esconder-se | vira `Furtivo` (§10) | esconder |
| | Procurar | revela Rótulos, Limites e quem está escondido, num raio de 10 | perceber |
| **Interação** | Intimidar · Persuadir · Enganar · Distrair · Inspirar | fala no meio da luta, a até 8 quadrados: uma Ameaça à Mente do alvo, que reage (§9, "Conversa"). Cada uma deixa a sua Condição: `Amedrontado`, `Hesitante`, `Confuso` e `Distraído`. Inspirar dá `Inspirado` aos aliados a até 4 quadrados | falar |

**Os ataques vêm da arma.** Os Rótulos `Cortante`, `Perfurante`, `Esmagadora` e `Disparo` dizem quais ela permite, e uma arma pode ter mais de um: a espada corta e perfura. Mão vazia esmaga. O alcance e a área de cada arma estão em `data/items/weapons.json` *(propostas)*.

**Ação Extra** (Pedro, 17/12/2026): uma vez por rodada, uma Magia marcada nos dados pode ser lançada como **Ação Extra**, além das duas do turno. Assim dá para lançar a Magia e depois agir com ela em efeito. Cada Forma diz nos dados se serve (§14).

As Reações também são as mesmas para todos: Resistir, Bloquear e Esquivar ([docs/09](09-combate.md#reação)). Fora do combate, as mesmas ações servem nos Desafios, e negociar, criar e estudar entram no Acampamento e nas conversas.

### Habilidades
A lista do livro (p. 26 a 29). Um Aspecto ganha uma ao chegar ao **Nível 3** e outra ao **Nível 6**. Repetir a mesma no 6 a torna **Nível 2**. O jogo só oferece as que fazem sentido para o Aspecto, por uma lista em dados: é o papel que o livro dá ao Narrador. Ninguém anuncia a Habilidade: o jogo a aplica sozinho, e só as de gatilho, Ação Surpresa, Salvaguarda e Segunda Chance, perguntam na hora ("Na v1.0.0", abaixo).

| Habilidade | No jogo |
|------------|---------|
| **Rapidez** | 1 ação a mais por turno, só com este Aspecto. Nv. 2: duas |
| **Poderoso** | conta 1 Nível acima, fora do teto de 12. Ao atacar ou reagir, ganha +2 por Nível acima do melhor Aspecto do outro lado, até +6; nunca tira Poder (Pedro, 22/12/2026). Nv. 2: 3 Níveis |
| **Ação Surpresa** | 1 vez por Cena, uma ação fora do turno, na próxima brecha entre dois turnos, como a Ação Lendária do chefe. Nv. 2: duas |
| **Maestria** | custo −2 em Mana ou ingredientes, nunca abaixo de 1. Nv. 2: −6. Em magia, quer dizer aplicar 5 de Poder e pagar 3 |
| **Multiplicar** | 1 vez por Cena, dobra o Poder, e a Mana gasta. Nv. 2: quadruplica |
| **Golpe Descuidado** | +3 de Poder e fica `Exposto 2`. Nv. 2: +6 e `Exposto 4` |
| **Precisão** | ignora Poder da Reação igual ao Nível do Aspecto. Nv. 2: ignora também os itens dela |
| **Defensor** | o cansaço de reagir só começa na quarta Reação. Nv. 2: nunca começa |
| **Salvaguarda** | 2 vezes por rodada, reage no lugar de um aliado a até 4 quadrados, bloqueando ou resistindo (ninguém esquiva por outro), e recebe o que sobra (Pedro, 22/12/2026). Nv. 2: quatro |
| **Contra-Ataque** | contra golpe físico, ao bloquear ou esquivar: se a Reação passa do ataque, a sobra mais metade do Nível volta no atacante, com a Condição do próprio golpe e sem nova Reação. Nv. 2: o Nível inteiro |
| **Auto Defesa · Fortitude · Guarnecido** | soma o Nível do Aspecto ao Limite de Corpo, Mente ou Espírito. Nv. 2: o dobro |
| **Resistência** | reduz um tipo de Condição no Nível do Aspecto. Nv. 2: o dobro |
| **Recuperação** | a cada Cena nova ou Descanso, as Condições negativas caem 1 Nível. Nv. 2: 3 |
| **Curador** | ao tratar, se a rolagem deu certo, soma o Nível do Aspecto (Pedro, 22/12/2026). Nv. 2: o dobro |
| **Furtivo** | soma metade do Nível, a mais, ao agir escondido. Nv. 2: o Nível inteiro |
| **Rastreador** | soma metade do Nível ao procurar, e revela uma informação do alvo. Nv. 2: inteiro |
| **Perceptivo** | +2 ao buscar informação, e uma a mais. Nv. 2: +4 e duas |
| **Tática** | armadilhas com +2 de Poder. Nv. 2: +6 |
| **Relicário** | itens criados com +2 de Poder. Nv. 2: +6 |
| **Duração** | os efeitos duram mais rodadas, o Nível do Aspecto. Nv. 2: o dobro |
| **Engrandecer** | a área cresce um passo: 2 × 2 → 4 × 4 → 6 × 6. Nv. 2: dois passos. Na Falha, fica `Sobrecarregado 3` |
| **Segunda Chance** | 1 vez por Cena, depois de uma Falha ou Falha Crítica, rola de novo o menor dado (Pedro, 22/12/2026). Nv. 2: duas vezes, com +4 só na rolagem |
| **Afortunado** | numa Rolagem de Sorte ligada ao Aspecto, um Azar vira Neutro. Nv. 2: vira Sorte |
| **Berserker** | soma metade dos ferimentos de Corpo ao Poder. Nv. 2: todas as Condições negativas |
| **Gigante na Batalha** | ignora 1 passo de Desvantagem por tamanho ou número. Nv. 2: três |
| **Inabalável** | Condições da Cena que atrapalham contam metade. Nv. 2: não contam |
| **Laço Inquebrável** | o Laço soma em dobro. Nv. 2: em triplo |

São 29, contando as três de Limite. **Falha e Falha Crítica** têm o custo que o livro diz.

**Na v1.0.0 entram 15** (Pedro, 16/12/2026): Rapidez, Poderoso, Ação Surpresa, Maestria, Precisão, Defensor, Salvaguarda, Contra-Ataque, Auto Defesa, Fortitude, Guarnecido, Curador, Furtivo, Engrandecer e Segunda Chance. Cobrem atacar, defender, curar, esconder-se e fazer magia. As outras 14 chegam na `v1.2.0`.

**Como elas funcionam no jogo:**
- **O que cabe em cada Aspecto** sai das situações (§2): cada Habilidade em `data/abilities/abilities.json` diz as suas, e cabe no Aspecto que soma em alguma delas. Uma Escola de Magia conta como *magia*. Os Níveis que dão uma Habilidade estão em `ability_levels`, em `data/rules/characters.json`.
- **Quando se escolhe**: quem começa com um Aspecto no 3 ou no 4 escolhe na criação, no passo Habilidades; depois, a aba Evolução avisa quando o Aspecto chega ao Nível e abre a escolha (docs/04).
- **Só o Aspecto da Habilidade a usa.** Rapidez, Poderoso, Maestria, Precisão, Defensor, Contra-Ataque, Curador, Furtivo e Engrandecer contam quando o Aspecto delas entra no par da rolagem. Ação Surpresa, Salvaguarda, Segunda Chance e as três de Limite valem sempre.
- **As de gatilho** perguntam na tela: a Ação Surpresa e a Salvaguarda por tecla; a Segunda Chance depois da rolagem que falhou. Engrandecer se liga em cada magia com área. As teclas estão no [docs/04](04-cenas-e-componentes.md#tela-de-combate).
- **Furtivo** aparece apagado até o Esconder-se da F3-02.
- **Engrandecer na Falha** dá `Sobrecarregado 3`, uma Condição Passageira de Espírito: cai 1 Nível por rodada.

## 5. Evolução
O livro tem cinco caminhos, e "ninguém sobe de nível" (p. 44). O jogo usa **quatro deles** e guarda a barra de XP, que o Pedro decidiu, como **medida** por cima. O quinto, a Guilda, fica para depois.

| Caminho | Como avança | Recompensa |
|---------|-------------|------------|
| **Treino** | Sucessos nas rolagens com o Aspecto | o Aspecto sobe 1 Nível |
| **Objetivo** | trilha de −6 a +6 | **Realização**: o Tema muda, ou nasce outro; 1 PE |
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

- Conta **toda** rolagem em que o Aspecto entrou, como primeiro ou segundo, inclusive Reações. Com dois Aspectos por rolagem, um golpe treina dois. Na magia, treinam a Escola e o Aspecto mágico que somou. Numa área, o lançamento treina uma vez, com o melhor grau entre os alvos.
- Para um Aspecto novo, contam as rolagens em que ele **apoiaria**.
- **Precisa haver risco**: alvo hostil, Desafio aberto ou ação de Acampamento. Bater numa parede não treina: golpe sem ninguém na área não conta. Na luta, toda rolagem com alvo tem risco.
- **Trava: até 6 Sucessos por Aspecto em cada Cena** (Pedro, 22/12/2026). Na luta, a Cena é a luta. Esticar a luta não rende mais.
- Sucessos necessários = Nível **atual** × 6. Ao completar, o que sobra fica no espaço, que continua com o mesmo Aspecto; trocar o que o espaço treina recomeça do zero.
- O Aspecto novo entra no Tema do espaço, no Nível 1. O Treino para no Nível 6.
- **Pré-requisito** (p. 25): um Aspecto novo de magia, veneno ou saber pede professor, grimório ou Laço com quem saiba. Os outros aprendem-se fazendo. Os de veneno e saber têm `teacher` nos dados. Até haver professores e grimórios (Fase 3), ensina quem é do grupo, tem o Aspecto e tem Laço positivo com o aprendiz.
- **Professor ou grimório**: uma Vantagem por Nível que ele tem acima do seu. Chega com os professores.
- Os números estão em `data/rules/evolution.json`. Os Sucessos são somados no fim da luta e aparecem no painel do resultado.

### Objetivo e Realização
Cada Tema tem um Objetivo, escolhido de **modelos** que o jogo sabe acompanhar e que o jogador batiza:

| Modelo | Marca Avanço | Marca Abandono |
|--------|--------------|----------------|
| Ser alguém em `lugar` | subir a Postura ou o Renome ali, cumprir missão dali | crime ali, missão perdida ali |
| Proteger `pessoa` | Laço que sobe, perigo afastado | deixar em perigo, quebrar Promessa |
| Derrotar `inimigo` | pista, servo vencido, confronto | pacto ou trégua com ele |
| Dominar `Aspecto` | cada Nível ganho, professor achado | abandonar o Treino |
| Descobrir `segredo` | cada pista | mentir sobre ele, vender a pista |
| Possuir `montaria ou item raro` | juntar, negociar, comprar | gastar com outra coisa grande |
| Pagar `dívida de honra` | cada reparação | repetir o erro |

- **Uma trilha de −6 a +6** (Pedro, 22/12/2026): cada Avanço soma 1, cada Abandono tira 1. Em +6, a Realização é por Avanço; em −6, por Abandono. O jogo marca sozinho, com aviso na tela, quando o evento acontece. **O último marco só vem com o fato**, nunca com Ponto de Estória, e o PE marca só Avanço.
- Os modelos estão em `data/goals/`: o tipo de alvo e os eventos que marcam cada lado. Hoje só **Dominar Aspecto** se escolhe: cada Nível ganho (Treino, PE no Treino ou Realização) é um Avanço, e tirar o Aspecto de todos os espaços de Treino é um Abandono. Os outros seis aparecem apagados, com o sistema que esperam (Renome, Laços, vilão, missões, economia), e serão marcados pelo efeito `mark_goal` ([docs/07](07-dados-e-conteudo.md#condições-e-efeitos-compartilhados)).
- O alvo de Dominar Aspecto é qualquer Aspecto abaixo do Nível 6, tenha-o ou não. O nome é livre e começa com o do alvo.
- **Completar, por Avanço ou por Abandono, é uma Realização.** Escolha:
  - **Alterar o Tema**: um Aspecto novo no Nível 2, que o personagem ainda não tem, **ou** +1 Nível num Aspecto do Tema. Pode trocar o Defeito (o novo entra no Nível 2) ou tirá-lo. O Tema espera um Objetivo novo.
  - **Criar um Tema**, até cinco: 3 Aspectos novos no Nível 1 e os pontos da grandeza do Objetivo (`points`, de 2 a 5 na v1.0.0), até o Nível 4, e um Defeito no Nível 2 (Pedro, 22/12/2026). Os dois Temas esperam um Objetivo.
- Dos dois jeitos, dá **1 PE**: desistir também muda alguém (p. 24). Por Avanço, mais 5 de XP. Os números estão em `data/rules/evolution.json`.

### Pontos de Estória
**No máximo 2 por personagem** (p. 45), e começa-se com **1** (Pedro, 22/12/2026). Com dois guardados, o próximo se perde: o jogo avisa antes.

| Para evoluir, fora de combate | Cada PE |
|-------------------------------|---------|
| Treino | +4 Sucessos, fora da trava da Cena |
| Objetivo ou Promessa | 1 marco de Avanço, nunca o último |
| Aspecto novo | Nível 1, na hora: os 4 Sucessos já passam dos 3 que ele pede |
| Defeito que não seja voluntário | −2 Níveis, mínimo 1 |

**Para mudar o mundo, 1 vez por Cena, inclusive em combate**: escolhe-se um Rótulo da lista que caiba ali, faz-se uma Rolagem de Poder com o que o personagem tem de seu, e o **Poder final vira o Nível** dele.
- A lista está em `data/story/`. "Com o que tem de seu" é a soma dos dois maiores Níveis de Aspecto ou Escola.
- Na luta, é a aba **Estória** (F4). Não gasta ação, só vale no turno de quem conta, e o PE se vai mesmo se a rolagem falhar. O Rótulo vira:

| Efeito | Na luta |
|--------|---------|
| `condition` | a Condição num alvo, a até `story.range` quadrados (`rules/combat.json`) |
| `everyone` | a Condição em todos na luta |
| `zone` | uma área com tags, que dura tantas rodadas quanto o Nível. A tag `fog` dá cobertura (`cover_tags`) e `slippery` é terreno difícil |
| `trap` | uma armadilha do lado de quem contou |
| `exit` | uma saída no lugar de quem contou |

- Rótulo cujo sistema ainda não existe aparece apagado, com o motivo (`waits_key`).
- Se algo protege o alvo, vira um **Desafio** de 4 a 24, e o Poder desconta dele. Na luta, isso ainda não existe: a Condição entra como as outras.

**Acréscimo do jogo** (Pedro): 1 vez por Cena, gastar 1 PE para refazer uma rolagem com **+5 no Poder final**, se acertar. Aparece depois de uma Falha ou Falha Crítica, no mesmo painel da Segunda Chance (tecla P), e rola todos os dados de novo.

### Alinhamento
> Na `v1.2.0`. Até lá, não aparece na ficha nem na criação.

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

- **Cada Nível dá 1 Ponto de Estória e 2 pontos para as barras**: +2 em uma, ou +1 em duas (Pedro, 16/12/2026). É uma diferença do jogo: no livro, o Limite não cresce com a evolução (p. 30). Os pontos ficam guardados até o jogador pô-los, na aba Evolução.
- Aprender uma Forma por Treino dá o Grau dela em XP.
- No Nível 7, são 12 pontos a mais, somando os três Limites. Quem usa magia tende ao Espírito; quem fica na frente, ao Corpo.
- Uma partida termina perto do **Nível 6 ou 7**.
- Vencer uma luta não dá XP, como no livro.
- **Nível da party**: média do grupo, arredondada.

## 6. Combate
Tem documento próprio: [docs/09](09-combate.md).

## 7. Itens e equipamento
Todo item é um conjunto de Rótulos (p. 36). Cada Rótulo entra de **um** jeito, escrito nos dados:

| O Rótulo… | Entra | Exemplos |
|-----------|-------|----------|
| **ajuda a conseguir** | na rolagem | escudo ao bloquear, corda ao escalar, lamparina ao procurar |
| **reforça o efeito** | no Poder final | `Cortante` da espada, `Resistente` da armadura |
| **só permite** | não soma | `Retornável`, `Voador` |

- **Rótulo óbvio vale 1**: toda espada é `Cortante 1`. A Carta de Item traz os outros, de 1 a 6: `Afiada 2`, `Flamejante 2`.
- **Os Rótulos de ataque** (`Cortante`, `Perfurante`, `Esmagadora`, `Disparo`) também dizem que ataques a arma permite (§4).
- **Arma e Aspecto precisam combinar.** Espada não ajuda quem atira flechas.
- **Lendário**: um Rótulo de Nível 5 ou mais, ou uma habilidade única.
- **Duas mãos, armadura e amuleto** em uso por personagem. Cada mão segura uma arma ou um escudo; arco, besta e lança pegam as duas (`hands` em `data/items/weapons.json`). Duas armas, uma em cada mão, só dão a troca rápida entre elas, sem ataque a mais. *(do jogo)*
- **Barra rápida**: seis espaços para o que se usa no combate (poção, Kit, arma de reserva). Na luta só valem as mãos e a barra; o resto da mochila espera o fim. Mãos e barra se arrumam na Mochila (Pedro, 21/12/2026).
- **Itens se quebram** com 6 Níveis de Rótulos negativos. Só estragam por Falha Crítica, por golpe que mire o item ou por Característica de chefe: não há desgaste por uso.
- **Kits** têm 5 usos e um ofício: Aventureiro, Caçador, Curandeiro, Herbalista, Ferreiro. Gastar um uso dá um item da lista daquele Kit, ou serve de ferramenta.
- **Mochila por personagem**; as Pratas são do grupo. No combate, usar item da barra é 1 ação. "Dar para" passa a outro.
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
> Na `v1.2.0`. Na v1.0.0, o ferreiro da vila conserta por metade do preço do item.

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
São a relação entre dois personagens, de **−6 a +6** (p. 21).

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
- Todos têm 3 Temas e **3 opiniões** em dados: o que aprovam, o que reprovam e do que têm medo.
- Quem fica de fora volta para casa e segue a própria rotina.

## 9. Fora do combate
### Desafios
Um obstáculo que nenhum golpe resolve é um **Desafio de Nível 4 a 24** (p. 42). O grupo soma Poder até alcançar o Nível.

| Nível | Tamanho | Exemplos |
|:---:|---------|----------|
| 4–6 | simples | porta trancada 5, tronco na estrada 4, guarda desconfiado 6 |
| 7–12 | sério | penhasco 8, rio cheio 9, fechadura mágica 12 |
| 13–16 | grande, ocupa a Cena | atravessar a montanha 14 |
| 17–20 | épico | tempestade 18 |
| 21–24 | lendário | muda a história |

1. O jogo mostra o Nível e o **prazo**, se houver, em rodadas ou períodos.
2. Cada personagem escolhe **um jeito**: qualquer Aspecto cujas tags combinem com as do obstáculo.
3. O Poder final desconta do Nível. Numa Falha, nada. Numa Falha Crítica, nada, e vem uma Condição.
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
| Cartão | nome, retrato, **Idade** (padrão Adulto), Tamanho (Médio). A borda e a cor do token são as de aliado, sem escolha: dizem de que lado cada um está (Pedro, 21/12/2026) |
| Espécie | **Humano** na v1.0.0. O capítulo de Espécies não veio no PDF; as outras entram como dados |
| Histórico | **3 Rótulos de Background** e uma frase livre para cada |
| Três Temas | nome livre, 3 Aspectos, 1 Defeito e 1 Objetivo cada |
| Pontos de Aspecto | os da Idade: **6 para Adulto** |
| Defeito voluntário | opcional |
| Mochila | 3 itens e 1 Kit, sugeridos pelos Aspectos; Pratas: 3d6, o segundo menor × 100, de cada criado, mais as dos Backgrounds. Os itens são os **comuns**, sem repetir: Rótulos de Nível 1, sem poção, bomba, cota nem espada afiada, que são prêmio do mundo (Pedro, 21/12/2026); a lista está em `rules/characters.json` |
| Laços | com o companheiro criado, se houver: Nível 2. Na criação, **um** companheiro, opcional (Pedro, 21/12/2026); os outros chegam pela taverna e pelas conversas (§8) |

Um botão **Sortear** (Ctrl+R) preenche tudo, e pergunta antes se o jogador já mexeu na ficha, e a tela **sugere pares** de Aspectos que se apoiam: os que somam na mesma rolagem, sem armas que se excluam. Quem tem uma Escola de Magia escolhe as Formas prontas dela, uma por Nível (§14). O Resumo diz o que falta, e Começar só vale com nada faltando.

### Background
| Rótulo (exemplos) | Efeito |
|-------------------|--------|
| `filho de ferreiro` | apoia *criar* com metal; começa com uma arma `Afiada 1` |
| `desertor` | conhece soldados; Postura −1 com a guarda |
| `criado entre lobos` | Postura +2 com lobos, −1 com a vila |
| `órfão do templo` | lê escritos antigos |
| `contrabandista` | sabe caminhos; Postura +1 com bandos |

- Cada um dá **uma** vantagem de regra e abre falas e escolhas. O Rótulo vale +2 quando combina, como os de Espécie, fora do teto dos dois Aspectos. Vários que combinam somam.
- São 20, em `data/backgrounds/` (proposta do Claude, aprovada pelo Pedro em 21/12/2026). Quase todos pesam fora da luta: o Background diz quem você foi, sem competir com os Aspectos no combate.

## 13. Dinheiro e posses
A moeda é a **Prata** (p. 20), no lugar do Eiro.

**Preço de item** (p. 56), que resolve boa parte da tabela:

> **Pratas = Níveis dos Rótulos positivos × 30 − Níveis dos negativos × 10**

Uma espada `Afiada 2`, `Flamejante 2` e `Lascada 2` custa 100. Postura, Laço com o lojista, estoque e *Negociante* mudam o valor final.

| Compra | Para que serve |
|--------|----------------|
| **Itens** | pela fórmula |
| **Montarias** | viajam 2 hexágonos de estrada por período; carregam mais |
| **Casas** *(v1.2.0)* | cama própria, baú, companheiros moram lá; Postura +1 na cidade |
| **Lojas** próprias *(v1.2.0)* | renda por semana, que depende das caravanas que chegam |

> **Montarias**: o livro não dá preço. É decisão do Pedro, antes da F3-07. Casas e lojas, na v1.2.0.

## 14. Magia
**A magia vem das cinco Escolas** (Pedro, 18/12/2026): Elementarística, Ilusão, Arcanismo, Conjuração e Taumaturgia. Cada Escola é um Aspecto, do Nível 1 ao 6, e cada Nível é um **Grau** dela. Cada Escola tem a sua lista de **Formas de Magia**, ordenadas por Grau, da mais simples à mais complexa: a lista está em `data/magic/`, um arquivo por Escola. É a Forma que produz o efeito, e as que o personagem conhece são o grupo **Magia** das ações (§4).

Os outros Aspectos mágicos (✦ no docs/12), como Piromante e Curandeiro, não ensinam Formas: **somam** nas Formas do seu tema, como qualquer Aspecto (§3). Um druida lança Terra pela Elementarística e soma Enraizador.

### Grimório
É a lista das Formas que o personagem conhece, na ficha.

- **A cada Nível numa Escola**, inclusive na criação, escolhe-se **uma** Forma dessa Escola, de Grau igual ou menor que o Nível. Com Elementarística 1, um dos seis elementos; no 2, outro elemento, porque o Grau 2 dela não tem Formas próprias; e assim por diante. Quem cria o personagem com uma Escola no Nível 3 escolhe três Formas.
- **Grimórios** achados no mundo, em qualquer Nível: lido, ensina na hora uma Forma da Escola, se o Nível alcança o Grau dela. Não gasta a escolha do Nível.
- **Depois do Nível 6**, também por **Treino**: a Forma ocupa um espaço de Treino e precisa dos Sucessos para chegar ao Nível do Grau dela, na tabela do §5: 3 no Grau 1, 30 no Grau 6. Contam as rolagens com a Escola *(proposta)*.
- Forma que o jogo ainda não tem pronta aparece como **"ainda não disponível"**, e não dá para escolhê-la ([docs/10](10-plano.md)).

### Métodos
O livro tem quatro Métodos da Mana (p. 63); **o jogo usa três** (Pedro, 18/12/2026), para simplificar. Assimilar, a Mana dentro de si, entra no En.

| Método | Onde a magia chega | Com Fogo |
|--------|--------------------|----------|
| **En**, envolver | no próprio corpo, ou na arma que ele empunha | envolver-se em chamas; acender a lâmina |
| **Po**, projetar | num ponto ou alvo do mapa, à distância | uma bola de fogo no cenário ou num alvo |
| **In**, injetar | num ser ou objeto à distância de toque, a do corpo a corpo | incendiar alguém ou algo; esquentar o corpo de alguém |

Nem toda Forma aceita os três. Os dados de cada Forma (`data/magic/`) dizem quais Métodos ela tem, o efeito de cada um e se serve de **Ação Extra** (§4). O En dos seis elementos é Ação Extra. A ação Magia, dentro e fora do combate, pede a Forma e depois o Método.

**Injetar num ser vivo sem ele querer é crime** em quase todos os reinos: com testemunha, Postura −2.

### Custo da magia
**A magia custa o Poder que você põe nela, e esse Poder se escolhe antes de rolar** (Pedro, 18/12/2026). Cada ponto vira 1 Nível de `Drenado`, que desconta do Espírito.

1. Escolher a Forma e o Método.
2. **Escolher o Poder**, de 1 até o **Nível da Escola + o Nível de outro Aspecto mágico** que combine com a Forma. Esse é o custo, e ele se paga sempre.
3. Rolar **2d12 + o Poder escolhido**, com as Condições, Vantagens e Defeitos que pesam, como em qualquer rolagem (§2) *(proposta)*.
4. O resultado diz quanto do Poder escolhido vira efeito: metade no Parcial, inteiro no Sucesso, o dobro no Crítico. Esse Poder final se divide entre os efeitos e alvos que o Método permite.

| Exemplo: Elementarística 3 e Piromante 2, Fogo por Po. Escolhe 4 dos 5 possíveis; tinha 10 de Espírito | Efeito | Espírito fica em |
|------------------------------------|--------|:---:|
| Sucesso | `Queimadura 4` | 6 |
| Sucesso Crítico | `Queimadura 8`, ou `Queimadura 5` e `Cego 3` | 6 |
| Sucesso Parcial | `Queimadura 2` | 6 |
| Falha | nada | 6 |

- **Cada magia é uma aposta**: escolher pouco custa menos, mas falha mais, porque a rolagem soma o mesmo Poder que se paga.
- **O piso de 2 do §2 não vale na magia** *(proposta)*: com 1 escolhido, o Sucesso dá 1. Senão, pagar 1 daria o efeito de 2.
- **Falha**: a Mana se perde. **Falha Crítica**: a magia volta em quem a fez, como no card do Fogo, e a Mana também se perde. **Crítico**: o dobro do efeito, sem custo a mais.
- **Em área**, paga-se uma vez, não por alvo.
- **Uma Forma que sirva para reagir** segue a mesma conta: escolher 5 para anular custa 5.
- **Curar com magia** também: escolher 4 para tirar Níveis de um ferimento custa 4.
- **Itens que reforçam**, como um cajado, somam no Poder final de graça, mas no máximo o mesmo tanto do Poder escolhido *(proposta)*. Sem isso, escolher 1 com um bom cajado seria sempre a melhor magia.
- **Um Aspecto mágico que soma numa ação de outro grupo**, como Enraizador ao bloquear, não gasta Mana.
- **Gastar tudo é possível.** Se o Espírito chegar a 0, vem a Rolagem de Morte. O jogo pede confirmação antes.
- Inimigos pagam igual. Os que usam magia têm o Espírito mais alto, escrito nos dados.
- Em troca do custo, a magia tem **+2 na rolagem**, que não entra no custo *(proposta)*, e **altera o terreno** (Pedro): a área vira zona com a tag do elemento por 2 rodadas.

Com 12 de Espírito, isso dá de 2 a 3 magias cheias por luta, ou várias pequenas. Subir o Espírito ao passar de Nível, *Guarnecido*, *Maestria*, *Asceta* e *Drenador* são os jeitos de durar mais.

## 15. Morte e Cicatrizes
**Quando um Limite chega a 0**, o personagem faz a **Rolagem de Morte**, e pode morrer de vez (Pedro, 16/12/2026). É a regra do livro (p. 48): uma Rolagem de Sorte, na frente do jogador.

| 3d6 | Chance | Personagem do grupo | Inimigo ou NPC |
|-----|:---:|---------------------|----------------|
| −6 a −2 | 37% | **Morte** | morre |
| 0 | 26% | **Por um fio**: fora da Cena. Cicatriz grave, ou aposentar | fora de ação até o fim da Cena |
| +2 a +6 | 37% | **Quase Morte**: fora da Cena. Cicatriz comum | foge, e o mundo vivo se lembra dele |

A rolagem aparece depois da luta, na cena `death_roll`, uma queda por vez. O chefe não rola: sai só pelas Fases (docs/09).

**Cicatriz** traz sempre três coisas (Pedro, 22/12/2026):
- **a marca**: um Defeito de Nível 2 na ficha (`marks`), que pesa quando a situação dele acontece, como os outros Defeitos;
- **a força**: +2 no Limite que chegou a 0;
- **1 PE**, que se perde se já houver dois.

O jogo sorteia duas Cicatrizes do Limite que chegou a 0 (`data/scars/`), preferindo as que combinam com as tags do golpe, e o jogador escolhe uma. A marca baixa com PE, como os outros Defeitos.

**Por um fio**: o jogador escolhe uma Cicatriz **grave**, a mesma marca no Nível 6, ou **aposentar** o personagem, que sai do grupo. A perda de um Tema, que o livro também permite, e o **Agouro** ficam para depois.

Os números estão em `data/rules/death.json`.

**O que muda por não haver Narrador:**
- **Personagem morto** sai do grupo. Quem tinha Laço positivo com ele recebe `Luto`, do Nível do Laço; se já havia Luto, fica o maior.
- **Protagonista morto**: a história passa ao primeiro companheiro, com uma **Herança** (p. 50). O jogo sorteia dois pares de um Aspecto do morto no Nível 1 e um Defeito dele no Nível 2, e o jogador escolhe um. O Aspecto entra no Tema com menos Aspectos; o Defeito, nas marcas. Não entram Escolas nem o que o herdeiro já tem. O herdeiro de um companheiro morto espera os companheiros (F3-06).
- **Ninguém vivo**: volta-se ao último save.
- **Todos fora de ação, e algum vivo**: acordam na entrada do mapa. O último assentamento, os 4 períodos e a Influência 2 pontos maior esperam a Fase 3.
- O jogo **salva sozinho no começo de cada luta**, menos no Implacável.
- **Aposentar**: o personagem sai do grupo. Virar NPC do mundo, com rotina, espera os companheiros (F3-06).
- O teste de mapa do editor não tem Rolagem de Morte.

| Opção de mortalidade | Regra |
|----------------------|-------|
| **Normal** (padrão) | como acima |
| **Branda** | Azar conta como "Por um fio": ninguém morre, mas as marcas ficam |
| **Implacável** | sem save no começo da luta |

A escolha fica no `GameState.mortality`; a tela para escolher vem com as opções (F5-02).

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
| Criar *(v1.2.0)* | Rótulos no item (§7) |
| Conversar | o Laço muda, sem rolagem; pode nascer uma Promessa |
| Feitiço | Rótulo de proteção no acampamento |
| **Só na Estadia**: reunir informações | um Desafio: acumula Poder até saber |
| **Só na Estadia**: lojas | comprar, vender, encomendar |
| **Só na Estadia**: Contato | NPC com Laço positivo: vende, ensina, conta |

Na Estadia, o mapa da vila continua aberto: a ação é feita **indo até o lugar e a pessoa**, com a rotina dela valendo.

- Ao acampar, os efeitos passageiros somem, e uma Rolagem de Sorte decide se vem uma Ameaça à noite e **de que lado**. O jogo avisa o lado antes, como o livro pede.
