# ADR-0006 — Saves versionados e sorte com semente

- **Status**: Proposto
- **Data**: 2026-12-15

## Contexto
A partida dura horas e o jogo vai mudar depois de lançado. Perder um save é a pior falha possível aqui. E um bug que depende de sorte só pode ser corrigido se puder ser repetido.

## Decisão
- Save em **JSON** com `format_version`, gravado em arquivo temporário e com cópia `.bak`.
- Migrações em sequência, nunca editadas depois de publicadas. Um save de cada versão fica nos testes.
- Compatibilidade garantida **a partir da v0.2.0**.
- Toda sorte vem do `Rng` do domínio, com uma semente por finalidade: combate, eventos, mapas e mundo. O estado delas vai no save.
- `random` e `pickle` são proibidos pelo lint.

## Consequências
- Recarregar e repetir a mesma ação dá o mesmo resultado. Isso desestimula recarregar até dar certo.
- Sementes separadas evitam que um combate a mais mude os eventos da viagem.
- Todo campo novo do estado pede valor padrão ou migração.

## Alternativas consideradas
- **`pickle`**: uma linha de código, mas executa código de arquivos baixados e quebra quando as classes mudam.
- **Formato binário ou cifrado**: evita trapaça, o que não importa num jogo de um jogador.
