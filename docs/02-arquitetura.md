# 02 — Arquitetura

## Princípios
1. **Regras puras no centro.** O domínio não sabe que existe tela, e por isso pode ser testado e simulado em milissegundos.
2. **Conteúdo é dado.** Criar um inimigo é escrever JSON, não Python.
3. **Motor só do tamanho deste jogo.** `engine/` resolve o que Zehenya precisa; não é uma engine genérica.
4. **Composição em vez de herança.** Um baú é imagem + colisor + interação, não uma subclasse de subclasse.
5. **Mesma semente, mesmo resultado.** Toda sorte vem de um gerador com semente, o que torna bugs reproduzíveis.
6. **Saves são sagrados** depois da v0.2.0.

## Camadas
```mermaid
flowchart TD
  app[app<br/>monta tudo] --> scenes[scenes<br/>título, exploração, mapa-múndi…]
  scenes --> presentation[presentation<br/>regras → imagem, contexto]
  presentation --> ui[ui<br/>painéis, listas, diálogo]
  presentation --> content[content<br/>lê JSON, mapas e saves]
  presentation --> engine
  presentation --> domain
  ui --> engine[engine<br/>janela, andares, câmera, som]
  content --> domain[domain<br/>regras do jogo]
```

| Camada | Conteúdo | Pode importar | Não pode importar |
|--------|----------|---------------|-------------------|
| `domain` | Modelos, portas e regras: tags, combate, **mapas e visão**, mundo, NPCs, eventos, missões | Biblioteca padrão, pydantic, numpy | `pygame` e todas as outras camadas |
| `engine` | Janela, desenho (`canvas.py`), tempo, entrada, assets, câmera, andares, névoa, animação, som | `pygame` | todas as outras camadas |
| `content` | Leitura e validação de `data/`, repositório de saves | `domain` | `pygame`, `engine`, `ui`, `presentation`, `scenes` |
| `ui` | Componentes de interface reutilizáveis | `engine` | `domain`, `content`, `presentation`, `scenes` |
| `presentation` | Código que várias telas usam e que conhece regras e desenho: `GameContext`, personagem → token, animador de eventos, prévia de ação | `ui`, `content`, `engine`, `domain` | `scenes` |
| `scenes/x` | Uma tela: liga regras a desenho e entrada | todas as de baixo | outra `scenes/y` |
| `app` | Ponto de entrada; cria e conecta as peças | tudo | — |

O `import-linter` impõe essas regras no CI. A configuração fica no `pyproject.toml`.

## Como uma ação acontece
O exemplo é um ataque, mas toda ação segue o mesmo caminho.

```mermaid
sequenceDiagram
  participant J as Jogador
  participant C as Cena de exploração
  participant D as domain.combat
  participant V as Animador de eventos
  J->>C: escolhe Cortar + Espadachim no alvo
  C->>D: battle.preview(order)
  D-->>C: chance, Poder, tags que reagem
  J->>C: confirma
  C->>D: battle.perform(order)
  D-->>C: estado mudado + eventos novos em battle.log
  C->>V: anima os eventos em ordem
```

- **Ordem** (`Order`): o que alguém quer fazer: a ação, o alvo ou o canto da área, e o que mais ela pedir. A IA dos inimigos usa as mesmas ordens do jogador (`domain/combat_ai.py`).
- **Evento** (`Event`): o que aconteceu (`roll`, `reaction`, `condition`, `move`, `down`…). A cena só anima eventos e **nunca calcula regra**.
- `preview` e `perform` usam a mesma função de cálculo, então a prévia nunca mente.

- **Reação**: uma ordem pode parar em `battle.pending` (`Pending`), quando um personagem do jogador precisa reagir. A cena mostra o painel, faz o teste de tempo e chama `battle.respond(Reply(reação, acerto))`. O domínio recebe só o grau do acerto (`center`, `band`, `miss`, `off`), nunca segundos: continua puro e testável ([ADR-0014](decisoes.md#adr-0014)).

Esse formato também deixa aberta a porta para replays e multiplayer ([ADR-0007](decisoes.md#adr-0007)).

## Estado do jogo
- **`GameState`**: grupo, mundo, tempo, missões, Influência e sementes. É o que vai para o save.
- **`SceneState`**: câmera, menu aberto, animação em curso. Nunca vai para o save.
- A cena recebe um `GameContext` com as portas (`ContentRepository`, `SaveRepository`), o estado, o gerenciador de cenas e os serviços do motor. **Sem variáveis globais.**

## Combate dentro da exploração
O combate é um **modo** da cena de exploração, não uma cena nova: a câmera, o mapa e os personagens são os mesmos. Ao começar, cada token se encaixa no espaço livre mais próximo da grade. Enquanto há luta, a cena passa a entrada, o `dt` e o desenho da interface ao `CombatMode` (`scenes/exploration/combat.py`), que guarda o `Battle`; ela continua dona do mapa, da câmera e da névoa. A conversa é outro modo, dentro da própria cena.

## Loop principal
1. Ler a entrada e traduzi-la em **ações** (`confirm`, `cancel`, `move_up`), nunca em teclas.
2. `update(dt)` com `dt` limitado a 50 ms, para uma travada não atravessar paredes.
3. Recalcular a visão **só se** alguém se moveu ou uma porta mudou.
4. `draw` pelo `Canvas`, numa área de 1920×1080 que se ajusta à janela, com bordas se a proporção for outra.

O `Canvas` desenha pela placa de vídeo; sem ela, o SDL usa a CPU com o mesmo código ([ADR-0011](decisoes.md#adr-0011)). Os desenhos se acumulam e só aparecem no `present`, no fim do quadro.

## Quadro do mapa, em ordem
1. Para cada andar abaixo do foco, do mais fundo ao mais próximo: imagem, objetos, tokens visíveis e névoa daquele andar.
2. Andar em foco: imagem, zonas e efeitos de chão, objetos.
3. Contorno translúcido do andar de cima.
4. Névoa do foco, tokens visíveis, coberturas, efeitos.
5. Indicadores: alcance, caminho, alvos. Depois, a interface.

## Coordenadas
| Espaço | Unidade | Uso |
|--------|---------|-----|
| Mapa | metros (`x`, `y`) e andar (0–2) | exploração, colisão, visão, saves |
| Grade | coluna, linha e andar, quadrados de 75 cm | combate |
| Imagem | pixels do andar, 48 por metro | editor e desenho |
| Tela | pixels, depois da câmera, do zoom e da escala do andar | desenho e clique |
| Hexágono | axial (`q`, `r`) | mapa-múndi |

Conversões só em `engine/camera.py` e `domain/world/hex.py`.

## Erros
| Código | Origem | O que acontece |
|--------|--------|----------------|
| `content_invalid` | JSON fora do formato ou id órfão | Em desenvolvimento, para com arquivo e campo; no CI, falha |
| `asset_missing` | Id sem arquivo em nenhuma camada | Mostra o quadriculado magenta e registra no log |
| `save_corrupted` | Save ilegível | Oferece a cópia anterior (`.bak`) |
| `save_newer` | Save de versão mais nova | Explica e não abre |
| `unexpected` | Qualquer outro | Salva o log e mostra onde ele está |

## Decisões
Os motivos e o que foi descartado estão em [decisoes.md](decisoes.md).
