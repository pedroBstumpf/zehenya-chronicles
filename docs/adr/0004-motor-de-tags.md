# ADR-0004 — Motor de tags dirigido por dados

- **Status**: Aceito (Pedro, 2026-12-15). Regras: ver [ADR-0015](0015-estoria-como-sistema.md). Lista de Aspectos no docs/06 §3, a revisar pelo Pedro
- **Data**: 2026-12-15

## Contexto
O pilar do jogo é ter poucas regras e muitas combinações. O Pedro já tem um sistema próprio, usado no VTT dele: 2d12, Corpo/Mente/Espírito, Temas, Aspectos, Defeitos, Estudos e Poder Final. Lá, um mestre humano escreve Aspectos, julga dificuldades e interpreta efeitos. Aqui, o computador precisa decidir tudo.

## Decisão
- As regras são as do **livro Estória** ([docs/06](../06-sistemas-de-jogo.md)). O DiceTag é referência de visual e da organização da ficha e dos itens (Pedro, 2026-12-16). Os 3 Temas continuam, cada um com 3 Aspectos e 1 Defeito.
- Aspectos vêm de uma **lista fechada, organizada em 9 arquétipos**. O jogador não escreve os seus.
- **Até dois Aspectos por rolagem**, como no livro. Cada Aspecto declara em que situações apoia.
- Fora do combate, o obstáculo é um **Desafio** de 4 a 24. No combate, o alvo reage ([ADR-0014](0014-reacao-com-teste-de-tempo.md)).
- Uma só lista de tags para personagens, itens, terreno, clima e ações. **Combinações** em dados: tag que chega + tag presente → efeitos.
- Cada alvo, objeto ou zona reage uma vez por ação; só combinações marcadas se espalham.
- Toda prévia mostra as tags que vão reagir e o motivo.
- Teto de 30 tags; cada uma com ao menos duas combinações.

## Consequências
- Três Limites triplicam as formas de vencer, e também o trabalho de equilibrar.
- Conteúdo novo raramente pede código. Mudar uma árvore é editar um arquivo.
- O que o Narrador julgaria vira dado ou regra ([docs/17](../17-estoria-no-jogo.md)).

## Alternativas consideradas
- **2d6 com nível e dificuldade**: era a primeira proposta do Claude, feita antes de conhecer o sistema do Pedro.
- **Somar quantos Aspectos couberem, como no VTT**: ótimo com um mestre que modera; num jogo, sempre valeria somar tudo. O teto de dois, do livro, resolve.
- **Aspectos livres**: o computador não saberia o que fazer com eles.
