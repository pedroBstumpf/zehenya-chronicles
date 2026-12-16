# ADR-0007 — Multiplayer fora da v1.0.0

- **Status**: Aceito (Pedro, 2026-12-15)
- **Data**: 2026-12-15

## Contexto
O GDD prevê cooperação entre amigos. Rede afeta exploração, diálogo, tempo, saves e testes. O Pedro aceitou um escopo menor que o ideal, desde que o jogo seja completo.

## Decisão
- A v1.0.0 é para **um jogador**, que controla o grupo.
- A porta fica aberta: comandos e eventos são objetos simples, o domínio não depende da tela e a sorte tem semente. O VTT do Pedro já resolve sala, permissões e projeção por jogador, e serve de referência quando chegar a hora.
- Nenhum código de rede é escrito antes da v1.0.0.

## Consequências
- O pilar "aventura em grupo" passa a depender dos companheiros, que precisam de personalidade e reações.
- A extensão mais barata depois do lançamento é dividir o controle dos personagens no mesmo computador, durante o combate.

## Alternativas consideradas
- **Cooperativo online desde o início**: multiplica o trabalho antes de saber se o combate é divertido.
- **Só no mesmo computador, já na v1.0.0**: viável, mas toca menus, diálogos e controles. Primeiro candidato a update.
