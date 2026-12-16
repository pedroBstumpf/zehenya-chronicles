# ADR-0015 — O Estória é o sistema de regras

- **Status**: Aceito (Pedro, 2026-12-16); adaptações marcadas como proposta, Proposto
- **Data**: 2026-12-16

## Contexto
Até a v15, o jogo tinha regras próprias, com o DiceTag como referência visual. O Pedro enviou o livro do sistema dele, o Estória, e decidiu que **as regras do jogo serão as desse sistema, o mais perto possível do livro**. O livro supõe um Narrador, que o jogo não tem.

## Decisão
- O livro é a referência principal. O [docs/06](../06-sistemas-de-jogo.md) é a tradução dele para o programa e cita as páginas.
- O trabalho do Narrador se divide em três: **dados** (o que se escreve antes), **regra automática** (o que se julga por tags) e **escolha do jogador** (opções fechadas). O mapa está no [docs/17](../17-estoria-no-jogo.md).
- Decisões do Pedro que o livro não trata, ou que existem por causa da grade, ficam: grade e andares, duas ações, teste de tempo, XP como medida, Postura por grupo, lista de 72 Aspectos.
- Onde o livro muda uma decisão anterior, vale o livro, e a troca é registrada no docs/17 §3.
- Número que não é do livro é proposta, fica em `data/rules/` e se ajusta com o simulador.

## Consequências
- Quem joga Estória na mesa reconhece o jogo, e quem joga o jogo aprende o sistema.
- Saem: base 4 + Aspecto, Oposição, pontos de vida, iniciativa rolada, Confiança, Eiro e a vida de chefe por fórmula.
- Entram: dois Aspectos por rolagem, Limites, Desafios, Laços, Rolagem de Sorte e de Morte, Cicatrizes, Fases de chefe, Acampamento, Estadia e criação de itens.
- O escopo cresce: duas tarefas novas e cerca de 5 a 7 semanas.
- O protótipo web continua com as regras da v15.
- Uma edição nova do livro pede revisar o docs/17 §2 linha a linha.

## Alternativas consideradas
- **Manter regras próprias**: mais simples de equilibrar, mas o jogo deixaria de ser do universo Estória.
- **Copiar o livro sem adaptar**: depende de julgamento humano em quase toda rolagem.
- **Uma IA generativa como Narrador**: imprevisível, cara, exige internet e não se testa.
