# 16 — Revisão crítica do projeto

Feita em 16/12/2026, antes do código, e respondida pelo Pedro no mesmo dia. Guarda o que foi encontrado e o que se decidiu. As regras em vigor estão no documento de cada área.

## A. Incoerências
| # | Problema | Situação |
|---|----------|----------|
| A1 | Falhar podia ser melhor que acertar: o parcial era zerado pela armadura | **Resolvido pelo livro**: dois Aspectos por rolagem dão força ao golpe, e a Reação anula por mérito de quem reagiu |
| A2 | Três barras pareciam punir a variedade | **Não é regra a corrigir.** O número citado, 16 ataques, era um só cenário; varia de 4 a 16. Cada criatura tem uma barra fraca, e acertar a certa é a tática. Ninguém cai com duas barras à metade |
| A3 | Empurrar de um andar vencia quase sempre | **Corrigido**: exige 6 de dano, já descontada a Reação |
| A4 | Magia só tinha custo | **Corrigido**: +2 de Poder e altera o terreno |
| A5 | Cura sem limite fora do combate | **Resolvido pelo livro**: cada personagem trata a mesma Condição uma vez por Cena, e dormir não fecha ferimento |
| A6 | O vilão não ameaçava | **Corrigido**: Influência +2 por dia |
| A7 | Regiões em qualquer ordem, com perigo fixo | **Resolvido**: inimigos comuns têm Nível próprio, as missões guiam a ordem, e chefes acompanham o Nível da party |
| A8 | Defeito só tirava | **Corrigido**: quando atrapalha, dá 1 Sucesso a um Treino do Tema |
| A9 | O primeiro pilar não tinha sistema | **Corrigido**: diário com objetivos próprios |
| A10 | Colecionar Aspectos subiria de Nível muito mais que se especializar | **Resolvido**: o XP vale o Nível alcançado, e há teto de 9 Aspectos por Tema |

**Nenhuma incoerência em aberto.** As lacunas abaixo têm prazo e não impedem o começo.

## B. Lacunas
| # | Falta | Situação |
|---|-------|----------|
| B1 | Consequência social | **Planejado**: Renome e Postura ([docs/06 §11](06-sistemas-de-jogo.md#11-renome-e-postura)) |
| B2 | Furtividade | **Planejado**: Condição com o Poder da rolagem ([docs/06 §10](06-sistemas-de-jogo.md#10-furtividade)) |
| B3 | O vilão em cena | **Planejado**: a voz e os três tenentes ([docs/08](08-mundo-e-narrativa.md#estrutura-da-história)) |
| B4 | O protagonista | **Planejado**: camponês, com Rótulos de Background ([docs/06 §12](06-sistemas-de-jogo.md#12-protagonista-e-criação)) |
| B5 | Economia | **Em parte**: itens têm a fórmula do livro; o Pedro fixa montarias, casas e lojas antes da F2-06 |
| B6 | Do grupo no mapa para a luta | Proposta: 1 integrante = 1 token, até 8; quem sobra, foge. Decidir na F2-02 |
| B7 | Morte de moradores importantes | Proposta: caem e se recuperam, salvo se o jogador insistir em matar, com aviso. Decidir na F1-07 |
| B8 | Ensino | Proposta: uma ideia por vez, na ordem andar, tag, combate, andar de cima, Aspecto. Decidir na F1-12 |
| B9 | Dificuldade | Proposta: três níveis que mudam o teste das Reações do jogador: +2, 0, −2. A mortalidade é opção à parte ([docs/06 §15](06-sistemas-de-jogo.md#15-morte-e-cicatrizes)). Decidir na F4-02 |
| B10 | Exploração que recompensa | Proposta: todo mapa tem ao menos 1 segredo em outro andar e 1 atalho. Decidir na F1-12 |

## C. Os planos, um a um
| Plano | Avaliação | Por quê |
|-------|-----------|---------|
| Tudo por tags | **Forte** | Uma só ideia liga combate, cenário, clima, NPCs e história. É a identidade do jogo |
| Andares sobrepostos | **Forte** | Raro, testado e muda a tática. Depende da prova da F0-03 |
| Mundo vivo por costumes | **Forte, se contido** | Barato e já simulado. O risco é crescer sem fim: os tetos do `docs/15` são o que o segura |
| As regras do Estória, sem Narrador | **Forte, com cuidado** | Testadas em mesa e coerentes entre si. O risco é o volume: 29 Habilidades, Laços, Objetivos, morte, acampamento. Por isso entram aos poucos, e a lista de cortes cresceu |
| Mapas com pincel e assets | **Bom** | Rápido e reutilizável |
| Grade dinâmica | **Forte** | Resolve a leitura e o equilíbrio sem perder o cenário ilustrado, e dá sentido ao tamanho das criaturas |
| 9 arquétipos desde o começo | **Forte** | 72 Aspectos sobre cerca de 15 mecânicas. O custo está no equilíbrio e nos ícones, não no código |
| Renome e Furtividade | **Forte** | Um dá peso ao outro: só conta o que alguém viu. Liga o mundo vivo às escolhas |
| Casas, lojas e montarias | **Bom, adiável** | Dá destino ao dinheiro. É o primeiro corte se o prazo apertar |
| Editor próprio | **Necessário, caro** | Sem ele não há andares. Só deve ter o que a vila precisar |
| Três finais | **Bom, se contido** | Era o plano mais fraco. Com a mesma espinha e 21 peças próprias, ficou viável. Nêmesis continua sendo o que mais pede escrita |
| Relógio correndo | **Bom, com cuidado** | Dá vida, mas apressa quem gosta de ler tudo. Por isso Esperar, pausas e prazos em dias |

## D. Sugestões para o tamanho do projeto
1. Começar com 3 Árvores: aceito, e depois **substituído** pelos 9 arquétipos desde o começo (Pedro, 16/12/2026).
2. Deixar Nêmesis para depois: **recusado**. O Pedro quer a opção de se aliar ao vilão desde a v1.0.0.
3. **Testar as regras antes do código**: **ainda recomendado.** Uma sessão no próprio VTT, com um mapa quadriculado, 3 amigos e as regras do `docs/06`. É o teste mais barato possível do maior risco do projeto, que é o combate não ser divertido.

### Roteiro da sessão de teste
- 3 personagens criados pelo [docs/06 §12](06-sistemas-de-jogo.md#12-protagonista-e-criação); 3 combates, um deles com dois andares.
- Grade de quadrados pequenos, com cada token em 2 × 2.
- O mestre **só aplica as regras**, sem interpretar nem perdoar: faz o papel do computador.
- Anotar: duração de cada combate, Limites atingidos, vezes em que alguém ficou sem boa opção, vezes em que alguém usou o cenário, e quantas Reações cada rodada pediu.
- Perguntas no fim: qual foi a melhor jogada? O que foi chato calcular? O que você tentou e a regra não deixou?

## E. O que o protótipo mostrou
> Esta parte é **histórico**. O protótipo usa as regras da v15; desde 16/12/2026, valem as do livro Estória ([docs/17](17-estoria-no-jogo.md)). Onde houver diferença, manda o docs/06.

Protótipo jogável de 16/12/2026, em [`spikes/prototipo-web/`](../spikes/prototipo-web/README.md): uma vila, um desfiladeiro de dois andares, três bandos e o Minotauro.

### Funcionou como escrito
- **Andares, paralaxe e linha do olho** se leem bem: da ponte, o trecho logo embaixo fica escuro, e isso parece certo.
- **Grade dinâmica** some e aparece sem quebrar o cenário; rato, pessoa e Minotauro se distinguem pelo tamanho.
- **Prévia com motivos** explica o teste sem abrir manual.
- **Renome e Background** mudam a história: quem foi criado entre lobos cumpre a Promessa sem lutar.

### Corrigido nos documentos
| # | O que faltava ou se contradizia | Onde ficou |
|---|--------------------------------|------------|
| E1 | `oculto` valia +1 num trecho e +2 em outro. Ficou **+2** | 06 §2 |
| E2 | Área com vários alvos: um lançamento ou um por alvo? **Um por ação** | 06 §1 |
| E3 | A tabela de inimigos dava uma "Barra", mas criaturas têm três. A fraca vale **60%** | 06 §6 |
| E4 | Grupo no andar de cima matava o chefe sem resposta. A IA agora **busca abrigo** | 06 §6 |
| E5 | Atacar um bando de fora no meio da luta não tinha regra. Ele **entra na luta** | 06 §6 |
| E6 | Parar no fogo não fazia nada com quem não é `inflamável` | 06 §1 |
| E7 | Esconder-se não dizia a base do teste. **4 + Aspecto**, a base comum | 06 §10 |
| E8 | Andar de cima "sem tokens" escondia quem atira de lá | 14 §3 |

Os valores de E3 e E7 são propostas, a ajustar na F1-08 e na F1-07.

### Correções do Pedro depois de jogar (16/12/2026)
| # | Correção | Efeito |
|---|----------|--------|
| E13 | **Duas ações por turno**, com repetição livre | lutas um terço mais curtas, mesma chance de vitória (06 §6) |
| E14 | Árvores no lugar dos 3 Temas | **revisto em seguida**: ver E19 |
| E15 | **Ficha e itens organizados como no DiceTag** | quatro abas, itens com Aspectos, inventário por personagem (06 §3 e §7) |
| E16 | **Correr com Shift** | 14 §4 |
| E19 | **3 Temas com 3 Aspectos e 1 Defeito cada**, de listas de 9 arquétipos | 72 Aspectos, 30 Defeitos; barra de combate com uma aba por Tema (06 §3) |
| E20 | **Nove Aspectos no nível 1 e 6 pontos para distribuir** | dá para começar com um Aspecto no 6 e oito no 1, ou espalhar (06 §3) |
| E21 | **Reação de todo alvo, com teste de tempo** | o turno do inimigo vira jogo; [ADR-0014](adr/0014-reacao-com-teste-de-tempo.md) |
| E22 | **Dano = Poder Final + item − Reação** | acabou o "sempre 1"; com a base 4 + Aspecto, o golpe médio fica entre 3 e 5 |
| E23 | **Barra de XP**: Nível × 10; Estudo vale o nível alcançado, o resto vale 5 | a partida termina perto do Nível 6 ou 7; faixas de regiões, inimigos e companheiros refeitas |

### Para o Pedro decidir
| # | Pergunta | Como está |
|---|----------|----------|
| E9 | Pontos de Estória: do personagem ou do grupo? | **Do personagem**, no máximo 2, como no livro |
| E10 | Subir de Nível com 5 personagens | **Uma tela só**, já preenchida. No protótipo |
| E11 | Retratos iguais confundem no combate | O companheiro criado não repete retrato do grupo. Pedir mais de 8 opções |
| E12 | De dia, quem não é treinado se esconde com 1 ou 2 e logo é visto | Mantido. Conferir na F1-07 |
| E17 | Arquétipos, Aspectos e Defeitos | **Ficam como estão por enquanto** (Pedro, 16/12/2026) |
| E24 | Base fixa: 4 para agir, 2 para reagir | **Encerrado**: saiu. O livro usa dois Aspectos por rolagem |
| E25 | O jogo inteiro vai do Nível 1 ao 6 ou 7 | Consequência do XP. Para chegar mais alto, a barra teria de crescer menos, ou as conquistas valer mais |
| E26 | Limite de Treino por Cena: 6 Sucessos por Aspecto | Proposto. O livro não tem limite, porque o Narrador segura |
| E27 | Muitas Reações por rodada cansam? | **Respondido pelo livro**: cada Reação a mais perde 2. A quantidade de interrupções ainda se mede na sessão de teste |
