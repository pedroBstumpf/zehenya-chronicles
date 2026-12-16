# ADR-0014 — Reação com teste de tempo

- **Status**: Aceito na ideia (Pedro, 2026-12-16); números, Proposto
- **Data**: 2026-12-16

## Contexto
No protótipo, quase todo golpe causava 1 de dano, e o turno do inimigo era só assistir. O Pedro pediu que o alvo **sempre possa reagir**, com teste de tempo afetando a chance, e fixou a conta: Poder Final + item − Poder Final da Reação.

## Decisão
- Todo alvo reage a todo ataque, sem gastar ação. Cada Reação depois da primeira na rodada perde 2, como no livro ([ADR-0015](0015-estoria-como-sistema.md)). Três Reações gerais (Resistir, Bloquear, Esquivar) e as de Aspecto.
- A Reação substitui a dificuldade fixa no combate e a regra "todo acerto causa ao menos 1".
- A Reação é uma Rolagem de Poder comum, com até dois Aspectos. Escudo soma na rolagem; armadura, no Poder final, menos ao esquivar.
- O teste de tempo soma +5, +2 ou −1 ao **teste** da Reação. Não mexe no Poder.
- O domínio fica puro: recebe o **grau** do acerto, nunca o relógio. O combate ganha um estado de espera, `AwaitingReaction`, resolvido pelo comando `React`.
- Três modos: normal, calmo e desligado (+1 fixo), trocáveis a qualquer momento.

## Consequências
- O turno do inimigo vira jogo, e armadura, escudo e Esquiva ganham papel claro.
- Lutas simuladas de 2 a 3 rodadas, com 3 a 5 Níveis por golpe no começo do jogo ([docs/06 §6](../06-sistemas-de-jogo.md#metas-de-balanceamento)).
- Mais interrupções: com 5 personagens, uma rodada pode pedir de 6 a 10 Reações. Por isso o jogo resolve sozinho quando a armadura já segura tudo, repete a última escolha com uma tecla, e o modo desligado pula a barra.
- Salvar só entre turnos, nunca com uma Reação pendente.
- Testes do domínio passam o grau direto; a barra de tempo é testada à parte, com relógio falso.
- No multiplayer, o teste de tempo roda em quem joga, e só o grau viaja.

## Alternativas consideradas
- **Oposição fixa do alvo**: mais rápida, mas passiva. Era a regra anterior.
- **Uma Reação por rodada**: menos interrupções, mas contraria o "sempre" do Pedro. Fica como primeiro ajuste, se as lutas cansarem.
- **Teste de tempo mudando o Poder**: premia demais o reflexo, num jogo de tática.
- **Teste de tempo também no ataque**: dobraria as interrupções.
