# 12 — Aspectos e Defeitos

Os 74 Aspectos, os 30 Defeitos e os 20 Backgrounds **são dados**: `data/aspects/` (um arquivo por Arquétipo, mais `schools.json` e `flaws.json`) e `data/backgrounds/`. O formato está no [docs/07](07-dados-e-conteudo.md#aspectos-defeitos-e-backgrounds); as regras, no [docs/06 §3](06-sistemas-de-jogo.md#3-aspectos-temas-e-defeitos) e [§12](06-sistemas-de-jogo.md#background). Aqui ficam só os efeitos da Taumaturgia, até virarem `data/magic/` na F3-09.

- **Aspecto**: `supports` diz onde soma (situação e filtros de arma, tag, alvo, lugar, equipamento, Método ou Escola); `applies`, as Condições que ele aplica quando o Poder se divide; `adds`, tags que o golpe ganha. As Escolas de Magia (`school`) somam nas Formas da Escola.
- **Defeito**: `when` lista as condições em que pesa, todas juntas. Os que dependem de um sistema que ainda não existe (hora do dia, F3-01) aparecem apagados, com o motivo, e não pesam. `voluntary: false` marca os que não servem de Defeito voluntário, porque pesam pouco para quem os escolhe.
- **Background**: soma +2 onde combina, fora do teto dos dois Aspectos. A parte de Postura (F3-02), viagem (F3-03) e tavernas e rumores (F3-04) espera esses sistemas; os itens e as Pratas a mais já valem.

## Taumaturgia
Aprovada pelo Pedro em 18/12/2026; vira dados na F3-09. **En protege você, Po cuida do grupo de longe, In cura fundo ao toque.** Tratar tira Níveis de Condições, como o Kit, e custa o Poder escolhido ([docs/06 §14](06-sistemas-de-jogo.md#custo-da-magia)).

| Grau | Forma | En | Po | In |
|:---:|-------|----|----|----|
| 1 | **Cura Vital** | trata um ferimento seu | trata um ferimento de um aliado a até 12 quadrados | trata ferimentos e Condições Crescentes (`Em Chamas`, `Envenenado`, `Sangrando`) |
| 1 | **Cura Material** | conserta a arma ou a armadura que usa | — | conserta um objeto ou item ao toque: devolve o Limite dele |
| 2 | **Barreira** | `Protegido` em si; serve também de **Reação**, como bloquear | parede de luz por 2 rodadas: bloqueia passagem e disparos | `Protegido` num aliado |
| 2 | **Alinhamento** | — | fere os de um Alinhamento e trata os de outro, na área: fere os Maus e cura os Bons | o mesmo, num alvo ao toque |
| 3 | **Presença** | `Abençoado` em si | `Corajoso` nos aliados e `Amedrontado` nos inimigos da área | — |
| 3 | **Chamado** | — | provoca os inimigos da área: atacam quem chamou. Fora do combate, chama a atenção de todos em volta | provoca um alvo |
| 4 | **Purificar** | trata qualquer Condição negativa sua | zona `sagrado` por 2 rodadas: fere o que é `corrompido` | trata qualquer Condição negativa de alguém |
| 4 | **Território** | — | zona `sagrado` grande, a Cena inteira: os aliados dentro somam na Reação | — |
| 5 | **Cura Divina** | — | — | tira alguém da Rolagem de Morte, ou trata todas as Condições de um Limite |
| 5 | **Profecia** | ainda não disponível (v1.1.0) | | |
| 6 | **Maestria da Magia de Milagre ou Intervenção** | ainda não disponível (v1.1.0) | | |

- **Ação Extra**: a cura (Cura Vital e Purificar, em qualquer Método), e Barreira e Presença por En. A cura não fica infinita porque gasta Mana (Pedro).
- **Alinhamento** depende do Alinhamento dos personagens ([docs/06 §5](06-sistemas-de-jogo.md#alinhamento), na `v1.2.0`). Até lá, fica "ainda não disponível".
- **Chamado** precisa da Condição `Provocado`, que a IA dos inimigos lê ([docs/09](09-combate.md#ia-dos-inimigos)), e a parte fora do combate, da furtividade (F3-02).

