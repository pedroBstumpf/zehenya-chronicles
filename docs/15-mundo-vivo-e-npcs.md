# 15 — Mundo vivo e NPCs

Pessoas, animais, criaturas e caravanas têm vida própria: dormem, trabalham, viajam, caçam e negociam, **com ou sem o jogador por perto**. Nada disso é uma IA que pensa. São **tags de costume**, só para NPCs, que dizem o que cada um faz conforme a hora, a estação e o lugar.

Pedido do Pedro em 16/12/2026. Decisão: [ADR-0013](adr/0013-mundo-vivo-por-tags.md).

## 1. Como funciona
```mermaid
flowchart LR
  T[Relógio<br/>período, estação, clima] --> R[Regras dos costumes]
  N[Tags do NPC] --> R
  L[Tags do lugar] --> R
  R --> A[Atividade]
  A --> E[Encontros entre grupos]
  E --> M[O mundo muda:<br/>tags, rumores, preços]
  M --> L
```

A cada período, para cada NPC ou grupo:
1. Juntar as regras de todos os costumes dele.
2. Ficar só com as que valem agora.
3. Escolher a de **maior prioridade**. Empate: sorteio com a semente do mundo.
4. Fazer a atividade.

## 2. Tags de costume
Um costume é uma lista de regras em dados (`data/tags/habits.json`). Um NPC combina vários.

| Costume | Faz |
|---------|-----|
| `diurno` | trabalha de manhã e à tarde, convive à noite, dorme de madrugada |
| `notívago` | fica acordado até tarde: convive à noite e de madrugada, dorme de manhã |
| `madrugador` | dorme cedo e já trabalha de madrugada |
| `boêmio` | à noite, vai à taverna |
| `devoto` | de manhã, vai ao templo |
| `mercador` | de dia, segue a rota; à noite, acampa |
| `patrulheiro` | percorre a estrada entre assentamentos |
| `rebanho` | pasta de dia, anda devagar, foge de `predador` |
| `predador` | caça à noite, dorme de dia |
| `migratório` | muda de região quando a estação vira |
| `hibernante` | no inverno, não sai da toca |
| `saqueador` | à tarde e à noite, espreita a estrada |
| `caçador` | persegue quem tem Postura −5 ou −6 com o grupo dele ([docs/06 §11](06-sistemas-de-jogo.md#11-renome-e-postura)) |
| `medroso` | com Influência alta ou perigo perto, fica em casa |

**Teto da v1.0.0: 15 costumes.** Eles não contam nas 30 tags de combate e nunca aparecem em personagens do jogador.

> **Nomes a confirmar com o Pedro.** Ele descreveu o `madrugador` como quem fica acordado até tarde. Em português, "madrugador" costuma ser quem acorda cedo. Por isso há dois costumes: `notívago` faz o que ele descreveu. Trocar os nomes é mudar um texto.

```json
{
  "id": "night_owl",
  "name_key": "habit.night_owl.name",
  "rules": [
    { "priority": 5, "when": [{ "type": "period", "any": ["night", "late_night"] }], "activity": "socialize" },
    { "priority": 5, "when": [{ "type": "period", "any": ["morning"] }], "activity": "sleep" }
  ]
}
```

O `when` usa o mesmo vocabulário de condições de eventos e missões ([docs/07](07-dados-e-conteudo.md#condições-e-efeitos-compartilhados)).

## 3. Atividades
São **dez**, escritas uma vez no código. Costumes novos só as combinam.

| Atividade | No mapa local | No mapa-múndi |
|-----------|---------------|---------------|
| `dormir` | vai para a cama e some | parado |
| `trabalhar` | vai ao posto de trabalho | — |
| `conviver` | vai à praça ou taverna, conversa | — |
| `rezar` | vai ao templo | — |
| `vigiar` | anda entre pontos de ronda | — |
| `seguir rota` | entra ou sai pela estrada | anda 1 hexágono por período |
| `acampar` | em volta da fogueira | parado |
| `pastar` | anda à toa numa zona | às vezes muda de hexágono |
| `caçar` | persegue `rebanho` | muda de hexágono |
| `fugir` ou `ficar em casa` | afasta-se do perigo | afasta-se do perigo |

O editor de mapas marca os **pontos**: `cama`, `trabalho`, `taverna`, `templo`, `praça`, `ronda`. Cada NPC diz quais são os seus.

## 4. O relógio
- **Período**: manhã, tarde, noite, madrugada. **Estação**: primavera, verão, outono, inverno, com **10 dias** cada. Uma partida passa por todas.
- Nos mapas locais, o tempo corre: **1 período a cada 4 minutos**. Para em diálogo e menus. **No combate, continua passando** (decisão do Pedro, 16/12/2026): a noite pode cair, e os moradores seguem a rotina ou fogem. Cada rodada vale **20 segundos** do relógio, então pensar com calma no turno não custa tempo.
- Viajar e descansar gastam períodos inteiros. A ação **Esperar** pula para o próximo.
- A luz muda ao longo do dia, com uma camada de cor sobre o mapa.

Antes, explorar não gastava tempo. Mudou porque, com o relógio parado, ninguém veria uma rotina acontecer.

## 5. Perto e longe
| | Perto: o mapa em que você está | Longe: o resto do mundo |
|---|---|---|
| Quem | todos os presentes | todos |
| Quando calcula | ao mudar o período | ao mudar o período |
| O que se vê | tokens andando até o destino | tokens de grupos no mapa-múndi, quando à vista |
| Detalhe | caminho, porta, conversa | só hexágono e atividade |

Ao entrar num mapa, cada NPC já aparece **onde estaria naquela hora**. Ninguém anda em mapas que o jogador não vê.

**Quantidade na v1.0.0**: 30 NPCs com nome e cerca de 20 grupos (caravanas, rebanhos, matilhas, bandos, patrulhas). O grupo é **um token só**, com um número de integrantes.

## 6. Encontros que acontecem sozinhos
Quando dois grupos estão no mesmo hexágono, uma tabela diz o que ocorre. É a mesma ideia das combinações de tags, entre grupos.

| Quem | Encontra | Acontece | Deixa no mundo |
|------|----------|----------|----------------|
| `predador` | `rebanho` | caçada | rebanho menor |
| `predador` | `mercador` | ataque | estrada `perigosa` por 3 dias |
| `saqueador` | `mercador` | assalto | carga perdida |
| `patrulheiro` | `saqueador` | confronto | bando menor |
| `patrulheiro` | `mercador` | escolta | caravana `protegida` |
| `mercador` | `mercador` | troca de notícias | rumor se espalha |

**Teto: 12 regras.** O resultado sai de **Poder contra Poder** entre os grupos, como no livro.

- **Você está no mesmo hexágono**: vira cena jogável. Pode ajudar, atacar, observar ou ir embora.
- **Você está longe**: resolve-se sozinho, e talvez você ouça um **rumor** na próxima taverna.

**Por que isso poupa trabalho**: com 12 regras e 20 grupos, as situações surgem sem ser escritas uma a uma. Os eventos à mão caem de 40 para 16 e ficam para o que só um autor faria.

## 7. Rotas de comércio
1. Cada caravana tem uma rota entre dois assentamentos e uma carga.
2. Ao chegar, o assentamento ganha a tag `abastecido` daquela carga por 4 dias.
3. Sem ela, fica `escasso`: preço 50% maior e menos itens na loja.
4. Proteger ou saquear uma caravana muda os preços de verdade.

Só isso. Sem produção, estoque por item ou oferta e procura.

## 8. Estações
| Estação | Tags no mundo | Efeito nos costumes |
|---------|---------------|---------------------|
| Primavera | `fértil` | rebanhos crescem |
| Verão | `seco` | fogo se espalha; caravanas viajam mais |
| Outono | `colheita` | feira na Planície; preços menores |
| Inverno | `frio`, neve na Montanha | `migratório` desce para a Planície; `hibernante` some; `predador` chega perto das vilas |

**Sorte da região** (livro, p. 40): a cada estação, uma Rolagem de Sorte por região. Azar traz `Seca`, `Peste` ou `Estradas Perigosas`; Sorte, `Colheita Farta` ou `Caravanas Frequentes`. Um Rótulo por região, de uma tabela.

Na virada da estação, grupos que perderam gente se refazem em parte. Isso impede o mundo de se esvaziar.

## 9. Limites, para continuar simples
- Só três coisas na memória de um NPC: o que viu, última atividade e se está vivo.
- NPC de missão ou loja não morre sozinho longe do jogador.
- A `Fome` e o `Cansado` são do grupo do jogador. Nos NPCs: sem fome, sede, família, emprego ou humor simulados.
- Atividade nova só com dois costumes que a usem.
- Se um comportamento não é visto nem muda nada, ele não existe.

## 10. Teste do modelo
16/12/2026, protótipo descartável: 19 hexágonos, 30 NPCs, 20 grupos, 1 ano de jogo, 200 sementes.

| Medida | Resultado |
|--------|-----------|
| Custo por período | 0,09 ms |
| Encontros espontâneos por dia, no mundo todo | 10, cerca de 4 deles escoltas |
| Assaltos a caravanas por ano | 34, entre 15 e 56 |
| Entregas por ano | 84, entre 63 e 92 |
| Grupos extintos no fim do ano | nenhum |
| Mesma semente, mesmo mundo | sim |
| Tempo com algum assentamento em escassez | 1% |

O modelo é leve e estável. **Dois ajustes para a F2-02**: a escassez quase não aparece, então as caravanas precisam perder a carga ao ser assaltadas, o que o protótipo não fazia; e a escolta se repete a cada período, e deve contar uma vez por viagem.

## 11. Em que tarefa entra
| Tarefa | Parte |
|--------|-------|
| F0-05 | Costumes usam o mesmo motor de tags |
| F1-06 | Relógio, luz do dia e rotina dos moradores da vila |
| F1-07 | Testemunhas, percepção, Renome e Postura |
| F2-01 | Estações e clima no mapa-múndi |
| F2-02 | Grupos que viajam, encontros, rotas de comércio e rumores |
| F3-02 a F3-05 | Moradores e fauna de cada região, só com dados |
