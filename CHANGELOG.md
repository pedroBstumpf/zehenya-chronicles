# Changelog

Uma entrada por versão, da mais recente para a mais antiga. Versões em [SemVer](https://semver.org/lang/pt-BR/). Até a v1.0.0, cada fase do `docs/10` fecha uma versão; depois, cada update (`docs/12`) fecha uma.

Cada entrada diz **o que muda para quem joga** e traz uma parte **Técnico**: sistemas alterados, formato de save e passos manuais.

## Não lançado

## v0.1.0 — 2026-12-23 · Fases 0 a 2 (primeira fatia)

**Para quem joga**: o primeiro pedaço jogável. Você cria o personagem, e talvez um companheiro, e acorda na Vila Nascente, onde a nascente apodreceu. A vila tem dois andares e oito moradores que reagem ao seu passado. Lá fora há lobos, goblins e saqueadores, e no santuário em ruínas espera o Minotauro, com Covil, Características Lendárias para quebrar e saquear e Defeitos que se descobrem conversando ou acertando. A luta é por turnos, numa grade que só aparece no combate, com tags que reagem ao cenário, magia, Reações, morte e evolução dos Aspectos.

**Técnico**:
- Mapas em andares, visão e névoa, editor de mapas, colisão e caminhos (Fase 1); combate, magia, ficha, criação, mãos e barra rápida, evolução, Habilidades, morte, Objetivos e chefes (Fase 2).
- Conteúdo da vila em `data/maps/village.json` e nos arquivos `village.json` de props, encontros, moradores e diálogos; o Minotauro em `data/creatures/bosses.json`.
- **Saves**: format_version 8; `tests/fixtures/saves/v0.1.0.json` é o desta versão.
- **Passo manual**: nenhum. Todos os assets são provisórios.

<!-- Modelo
## vX.Y.Z — AAAA-MM-DD · <fase ou U-NNN>

**Para quem joga**: <o que muda, em uma ou duas frases>.

**Técnico**:
- <mudança principal e onde está>
- **Saves**: <sem mudança / format_version N → N+1, com migração>
- **Passo manual**: <se houver>
-->
