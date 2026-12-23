# 07 — Dados e conteúdo

## Três tipos de dado
| Tipo | Onde | Quem escreve | Muda durante o jogo? |
|------|------|--------------|:---:|
| **Definição** | `data/` | Pedro e Claude | Não |
| **Estado** | memória (`GameState`) | O jogo | Sim |
| **Save** | pasta do usuário | O jogo | A cada salvamento |

O estado guarda **ids**, nunca cópias de definições. Corrigir um inimigo em `data/` corrige também os saves existentes.

## Pastas
```text
data/
├── config/      # palette.json, fonts.json, input.json, audio.json, assets.json; new_game.json, o mapa do novo jogo; names.json, os nomes do Sortear da criação; test_party.json, o grupo de teste do `--map`, do teste do editor e dos saves sem fichas
├── rules/       # tiers.json, limits.json, evolution.json, luck.json, death.json, bosses.json, camp.json, time.json, floors.json, camera.json, movement.json, vision.json, interaction.json, saves.json, magic.json, combat.json, characters.json
├── tags/        # tags.json, combinations.json, habits.json
├── backgrounds/ # Backgrounds: onde somam +2, os itens e as Pratas com que se começa
├── goals/       # modelos de Objetivo: o que marca Avanço e Abandono
├── promises/    # Promessas, com 5 marcos e recompensas
├── conditions/  # Condições: Limite, tags, duração, crescimento, nomes por parte do corpo
├── scars/       # Cicatrizes, um arquivo por Limite: Defeito com `limit` e as tags de golpe que prefere
├── story/       # os Rótulos de mudar o mundo com PE: efeito na luta, ou o sistema que esperam
├── challenges/  # Desafios: Nível, prazo, jeitos aceitos e o que vem se falhar
├── factions/    # cidades, facções e espécies, com as reações por nível de Postura
├── aspects/     # um arquétipo por arquivo, schools.json (as Escolas de Magia) e flaws.json
├── magic/       # Formas de Magia, um arquivo por Escola
├── actions/     # as ações fixas, um arquivo por grupo: situação, alcance e a Condição que aplicam
├── abilities/   # as 15 Habilidades da v1.0.0: efeito, valores do Nv. 1 e 2, situações
├── creatures/   # um arquivo por família; o chefe tem `boss`, com as Fases
├── behaviors/   # perfis de IA
├── items/       # weapons.json (tipos de arma) e items.json (as Cartas de Item)
├── encounters/  # bandos postos nos mapas, um arquivo por região
├── npcs/        # moradores por região: costumes, casa, trabalho
├── groups/      # caravanas, rebanhos, matilhas, bandos, patrulhas
├── companions/  # um arquivo por companheiro
├── dialogues/   # um arquivo por conversa
├── events/      # um arquivo por região, mais any.json
├── quests/      # um arquivo por missão
├── world/       # hexes.json, regions.json, seasons.json, meetings.json, world_events.json
├── maps/        # um arquivo por mapa, feito no editor
├── props/       # objetos reutilizáveis, com colisão e tags
├── ui/          # tamanhos e cores das telas: title.json, menus.json, combat.json, sheet.json (ficha e criação)…
└── text/        # pt_br.json
```

## Convenções
- Todo arquivo de definições tem `"schema": 1` e uma lista `"entries"`.
- `id` único **no seu tipo**, em inglês, `snake_case`, nunca reaproveitado.
- Textos por chave: `"name_key": "creature.forest_wolf.name"`.
- Asset se cita por **id** (`portraits/forest_wolf`), sem pasta nem extensão ([docs/05](05-arte-e-audio.md#trocar-os-assets)).
- Campo desconhecido é erro (`extra="forbid"`): pega digitação errada.
- Um arquivo grande demais se divide por região ou arquétipo. O leitor junta todos os da pasta.

## Exemplos
Os exemplos mostram a forma; o modelo em `domain/` é a fonte da verdade.

**Combinação de tags** (`data/tags/combinations.json`)
```json
{
  "schema": 1,
  "entries": [
    {
      "id": "fire_ignites_flammable",
      "incoming": "fire",
      "present": "flammable",
      "priority": 10,
      "spreads": true,
      "effects": [{ "type": "apply_condition", "condition": "burning", "level": 2 }],
      "reason_key": "combination.fire_ignites_flammable"
    }
  ]
}
```

**Ação** (`data/actions/combat.json`)
```json
{
  "id": "slash",
  "group": "combat",
  "name_key": "action.slash.name",
  "kind": "attack",
  "situation": "strike",
  "attack": "slash",
  "tags": ["slash"],
  "condition": "cut"
}
```
`kind` diz o que o combate faz com ela: `attack`, `push`, `defend`, `aim`, `talk`, `inspire`, `swap_weapon`, `move`, `break_free` ou `cast`. `attack` diz que só aparece com uma arma que permita aquele jeito; o alcance e a área vêm da arma. Nas outras, `range` dá o alcance em quadrados (no `move`, quanto anda). `condition` é o que o Poder final vira: o ferimento do ataque, o `Protegido` de Preparar defesa, o `Amedrontado` de Intimidar ([docs/06 §4](06-sistemas-de-jogo.md#ações)). `situation` falta só nas ações que não rolam.

<a id="aspectos-defeitos-e-backgrounds"></a>
**Aspecto** (`data/aspects/warrior.json` e `sorcerer.json`)
```json
{ "id": "swordsman", "archetype": "warrior", "name_key": "aspect.swordsman.name", "text_key": "aspect.swordsman.text",
  "supports": [{ "situation": "strike", "weapons": ["sword"] }, { "situation": "block", "weapons": ["sword"] }] }
{ "id": "pyromancer", "archetype": "sorcerer", "name_key": "aspect.pyromancer.name", "text_key": "aspect.pyromancer.text",
  "magic": true, "supports": [{ "situation": "magic", "tags": ["fire"] }], "applies": [{ "condition": "burn" }], "adds": ["fire"] }
```
`teacher` marca os de veneno e saber, que só se aprendem com quem ensine, como os mágicos ([docs/06 §5](06-sistemas-de-jogo.md#treino)). `supports` diz em que situações ele soma ([docs/06 §2](06-sistemas-de-jogo.md#os-dois-aspectos)); cada linha pode filtrar por `weapons`, `tags` (do golpe), `targets` (tags do alvo), `places` (do chão), `worn`, `hidden`, `method` ou `school`, e basta um valor de cada lista. `applies` são as Condições que ele acrescenta à divisão do Poder; `to` diz em quem (`target`, o padrão, `self` ou `allies`) e `only_if`, com que tag no golpe. `adds` são tags que o golpe ganha. Um Aspecto de Escola (`schools.json`) tem `school` e soma nas Formas dela, sem `supports`.

**Defeito** (`data/aspects/flaws.json`)
```json
{ "id": "vengeful", "name_key": "flaw.vengeful.name", "text_key": "flaw.vengeful.text",
  "when": [{ "type": "attacking" }, { "type": "target_not_last_attacker" }] }
```
Pesa o Nível dele na rolagem quando todas as linhas de `when` valem. Os tipos e o parâmetro que cada um pede estão em `domain/characters.py` (`CheckType`); o tipo `period` espera a hora do dia (F3-01) e, até lá, aparece apagado. `"voluntary": false`: não serve de Defeito voluntário.

**Cicatriz** (`data/scars/body.json`)
```json
{ "id": "limping", "name_key": "scar.limping.name", "text_key": "scar.limping.text",
  "limit": "body", "when": [{ "type": "moved" }], "tags": ["leg"] }
```
É um Defeito, com `when` como os outros, e entra na ficha em `marks`. `limit` diz de qual queda ela sai; `tags`, os golpes que a preferem (a tag do lugar do ferimento ou da arma). O id não pode repetir o de um Defeito. Os Níveis, a força e o PE estão em `data/rules/death.json` ([docs/06 §15](06-sistemas-de-jogo.md#15-morte-e-cicatrizes)).

**Rótulo de Estória** (`data/story/labels.json`)
```json
{ "id": "fog", "name_key": "story.fog.name", "text_key": "story.fog.text",
  "effect": "zone", "tags": ["fog"], "area": 4 }
```
`effect` é `condition`, `everyone`, `zone`, `trap` ou `exit` ([docs/06 §5](06-sistemas-de-jogo.md#pontos-de-estória)). `condition` vem com `condition`, `everyone` e `trap`; `tags`, com `zone`; `area` é o lado da área, em quadrados. Sem `effect`, o Rótulo tem `waits_key`, o texto do sistema que ele espera, e aparece apagado.

**Modelo de Objetivo** (`data/goals/goals.json`)
```json
{ "id": "master", "name_key": "goal.master.name", "text_key": "goal.master.text",
  "target": "aspect", "advance": ["aspect_level", "teacher_found"], "abandon": ["training_dropped"],
  "points": 2 }
```
`target` é o tipo de alvo; `advance` e `abandon`, os eventos que andam a trilha para cada lado (a lista está em `domain/goals.py`, `GoalEvent`); `points`, os pontos do Tema que a Realização pode criar ([docs/06 §5](06-sistemas-de-jogo.md#objetivo-e-realização)). Um modelo cujo alvo o jogo ainda não lista tem `waits_key` e aparece apagado.

**Background** (`data/backgrounds/backgrounds.json`)
```json
{ "id": "smith_child", "name_key": "background.smith_child.name", "text_key": "background.smith_child.text",
  "supports": [{ "situation": "create", "tags": ["metallic"] }], "items": ["sharp_sword"] }
```
`supports` como no Aspecto; soma `background_bonus` (+2, `rules/characters.json`). `items` e `silver` são o que o personagem ganha ao ser criado.

**Item** (`data/items/items.json`)
```json
{ "id": "healer_kit", "name_key": "item.healer_kit.name", "text_key": "item.healer_kit.text",
  "icon": "icons/items/healer_kit", "uses": 5, "trade": "healer", "tool_for": ["treat"],
  "tags": ["kit"], "treats": { "tags": ["wound"] } }
{ "id": "fire_bomb", "name_key": "item.fire_bomb.name", "text_key": "item.fire_bomb.text",
  "icon": "icons/items/fire_bomb",
  "labels": [{ "name_key": "label.flaming.name", "level": 2, "mode": "boost", "tags": ["fire"] }],
  "throw": { "condition": "burn", "area": 2, "tags": ["fire", "bomb"] } }
```
A Carta de Item ([docs/06 §7](06-sistemas-de-jogo.md#7-itens)). `icon` é a imagem da Carta e da mochila. `slot` (`weapon`, `armor`, `shield`, `amulet`) diz onde se equipa; a arma aponta o tipo em `weapon`. Os Rótulos (`labels`) têm Nível e modo: `boost` reforça o Poder final, `help` soma na rolagem nas `situations` dele, `allow` só permite. `treats` trata a pior Condição com uma destas tags: com `power`, sem rolar (poção); sem, rolando *tratar* (Kit, que gasta um dos `uses`). `tool_for`, só no Kit: as situações em que ele serve de ferramenta; a criação o sugere a quem tem Aspectos que somam nelas. `throw` é o que acontece ao arremessar; `returns`, se volta à mão. `trap` é a Condição e a área da armadilha.

**Regras da evolução** (`data/rules/evolution.json`): os Sucessos de cada grau, os necessários (Aspecto novo e por Nível), o Nível máximo do Treino, os espaços por Tema, a trava da Cena, o que o PE dá, o máximo e o inicial de PE, o XP por Nível, os pontos de barra e, da Realização, os marcos de cada lado da trilha, o PE, o XP, o Nível do Aspecto novo e o máximo de Temas ([docs/06 §5](06-sistemas-de-jogo.md#5-evolução)).

**Regras da ficha** (`data/rules/characters.json`): Temas, Aspectos por Tema, o Nível máximo na criação, os Níveis dos Defeitos, os pontos e Defeitos de cada Idade, os Backgrounds, os Limites e as tags de cada Espécie. Da criação: os itens comuns que ela oferece (`starting_items`), quantos se escolhem (`item_picks`, `kit_picks`), as Pratas por dado (`silver_per_die`), quantos companheiros se criam junto (`companions`), o Laço entre eles (`bond_level`) e os retratos do Cartão (`portraits`).

**Ficha** (`data/config/test_party.json`, e no save): `themes` (três a cinco, com Aspectos, um Defeito, que a Realização pode tirar (`null`), os espaços de Treino, `training`, com `aspect` ou `form` e `successes`, e o Objetivo, `goal`, com `model`, `target`, `name` e `track`), `backgrounds`, `age`, `voluntary`, `items` (com `uses` e `equipped`), `forms`, `conditions`, `bonds` (os Laços: id do outro e Nível), `level`, `xp`, `story_points`, `bar_points` e `marks` (as Cicatrizes e o Defeito herdado, com Nível). `check_content.py` confere a ficha com as regras da criação.

**Forma de Magia** (`data/magic/elementalism.json`)
```json
{
  "id": "lightning",
  "school": "elementalism",
  "grade": 1,
  "name_key": "form.lightning.name",
  "tags": ["lightning"],
  "methods": {
    "en": { "text_key": "form.lightning.en.text", "reach": "self", "extra_action": true, "split": [{ "condition": "imbued", "share": 1.0, "carries_tags": true }] },
    "po": { "text_key": "form.lightning.po.text", "reach": "ranged", "range": 12, "area": 2, "split": [{ "condition": "burn", "share": 1.0 }] },
    "in": { "text_key": "form.lightning.in.text", "reach": "touch", "split": [{ "condition": "stunned", "share": 0.5 }, { "condition": "burn", "share": 0.5 }] }
  }
}
```
`methods` tem só os Métodos que a Forma aceita; sem nenhum, ela aparece como "ainda não disponível". `split` é a divisão padrão do Poder final, e `carries_tags` faz a Condição levar as tags da Forma. `range` e `area` em quadrados; `tags` de um Método somam às da Forma; `push` empurra. O bônus da magia e a duração da zona estão em `rules/magic.json` ([docs/06 §14](06-sistemas-de-jogo.md#14-magia)).

**Condição** (`data/conditions/body.json`)
```json
{
  "id": "burning",
  "name_key": "condition.burning.name",
  "limit": "body",
  "tags": ["burning", "wound"],
  "duration": "growing",
  "growth": { "every": "round", "amount": 2 },
  "treated_by": ["water", "heal"]
}
```
`duration` é `fades` (passageira), `treat` ou `growing` ([docs/09](09-combate.md#limites-e-condições)). As `tags` decidem em que rolagens ela pesa. `opposite` liga um par de opostas, que se consomem: as duas apontam uma para a outra, uma positiva e uma negativa.

**Arma** (`data/items/weapons.json`)
```json
{ "id": "sword", "name_key": "weapon.sword.name", "attacks": ["slash", "pierce"], "range": 2, "area": 2, "tags": ["metallic"] }
```
O tipo de arma: os jeitos de atacar (`slash`, `pierce`, `crush`, `shoot`), o alcance e o lado da área, em quadrados, e as tags que ela leva ao golpe. O Nível fica em quem a carrega (`{ "id": "sword", "level": 2 }`) e reforça o Poder final. Com Rótulos e Nível, a arma é uma Carta de Item, em `items.json`.

**Criatura** (`data/creatures/beasts.json`)
```json
{
  "id": "wolf",
  "name_key": "creature.wolf.name",
  "portrait": "portraits/creature/wolf",
  "size": 3,
  "level": 2,
  "limits": { "body": 4, "mind": 3, "spirit": 4 },
  "aspects": [
    { "name_key": "creature.label.attack", "level": 4, "supports": ["strike", "shoot"] },
    { "name_key": "creature.label.defense", "level": 3, "supports": ["block", "dodge", "resist"] }
  ],
  "weapon": { "id": "bite", "level": 1 },
  "behavior": "hunter"
}
```
`size` é o Passo de Tamanho ([docs/09](09-combate.md#grade-dinâmica)); `armor`, `shield` e `tags` são opcionais. Os valores seguem a tabela de força do [docs/09](09-combate.md#força-dos-inimigos). Um chefe tem `boss`: a categoria e uma Fase por linha, com o texto, a tag que conta para o Limite dela (`counts`), a escala do Limite e as Condições que ganha ao entrar. `portrait` é o retrato do token. O chefe também pode ter `traits` (Características Lendárias: `weapon` e `armor` que somam, `durability` e o item de `loot`), `flaws` (Defeitos escondidos: `level`, as `tags` que o exploram ou `flank`, e o `text_key` que a tela mostra) e `lair` (os Rótulos do Covil, no formato dos de `data/story/`, só Condição, zona ou armadilha). As regras estão no [docs/09](09-combate.md#chefes); o Minotauro, em `data/creatures/bosses.json`, é o exemplo.

<a id="bandos"></a>
**Bando** (`data/encounters/forest.json`)
```json
{
  "id": "sandbox_wolves",
  "map": "sandbox",
  "hostile": true,
  "members": [
    { "creature": "wolf", "floor": 0, "at": [21, 9] },
    { "creature": "wolf", "floor": 0, "at": [26, 8] }
  ]
}
```
Quem está no mapa, em metros, como os moradores. `hostile` (o padrão) começa a luta quando o grupo vê alguém do bando; sem ele, o bando só assiste, até ser atingido ([docs/09](09-combate.md#turnos)). Vencido, a flag `"<mapa>.<bando>"` o tira do mapa para sempre.

**Comportamento** (`data/behaviors/behaviors.json`)
```json
{ "id": "coward", "target": "best", "flee_below": 0.5 }
```
`target` é `nearest` (quem está mais perto) ou `best` (o ataque que rende mais). `flee_below` faz fugir quando o Corpo que resta cai abaixo dessa parte.

**Regras do combate** (`data/rules/combat.json` e `data/rules/bosses.json`): ações por turno, o cansaço da Reação, o teste de tempo, os quadrados de esquiva, empurrão e andar, as zonas que machucam, a tabela de lugar do ferimento e as Condições de cada regra; e, por categoria de chefe, os dados, as Fases, o Limite por personagem e as ações.

**Evento de viagem** (`data/events/forest.json`)
```json
{
  "id": "broken_cart",
  "regions": ["forest"],
  "weight": 10,
  "cooldown_days": 20,
  "when": [{ "type": "influence_below", "value": 50 }],
  "image": "events/broken_cart",
  "text_key": "event.broken_cart.text",
  "choices": [
    {
      "text_key": "event.broken_cart.repair",
      "challenge": { "level": 6, "rounds": 2, "ways": ["survival", "impact", "craft"] },
      "success": [{ "type": "give_coins", "amount": 60 }, { "type": "change_stance", "with": "merchants", "amount": 1 }],
      "failure": [{ "type": "advance_time", "periods": 1 }]
    },
    { "text_key": "event.broken_cart.leave", "effects": [] }
  ]
}
```

## Condições e efeitos compartilhados
Costumes de NPCs, Defeitos, eventos, diálogos, missões, mapas e itens usam **o mesmo vocabulário**. Implementado uma vez no domínio, serve a todos.

| Condições (`when`) | Efeitos |
|--------------------|---------|
| `has_flag` · `not_flag` | `set_flag` · `clear_flag` |
| `influence_above` · `influence_below` | `change_influence` |
| `quest_state` | `start_quest` · `advance_quest` · `fail_quest` |
| `has_item` · `has_coins` | `give_item` · `take_item` · `give_coins` · `take_coins` |
| `party_has_tag` · `companion_in_party` | `recruit` · `change_bond` · `apply_condition` · `treat_condition` |
| `stance_above` · `stance_below` · `renown_at_least` · `bond_at_least` | `change_stance` · `raise_renown` · `grant_title` · `mark_goal` · `gain_story_point` |
| `has_background` · `has_scar` · `path_mark` | `add_path_mark` · `tag_choice` · `make_promise` · `keep_promise` · `break_promise` · `gain_xp` |
| `season` · `period` · `weather` · `region` | `advance_time` · `start_encounter` · `move_to_map` |
| `action_has_tag` · `place_has_tag` · `target_has_tag` | `set_activity` · `spread_rumor` |
| `all_of` · `any_of` · `not` | `add_tag` · `remove_tag` |

Tipo novo só quando duas peças de conteúdo precisarem dele. Cada um tem teste.

`give_item` põe um item na mochila do primeiro do grupo (`{ "type": "give_item", "item": "fire_bomb" }`), e `has_background` testa se alguém do grupo tem o Background (`"background": "deserter"`): os moradores da vila reagem assim. Hoje os dois funcionam nos diálogos.

`mark_goal` conta um evento aos Objetivos do grupo: `{ "type": "mark_goal", "event": "clue", "target": "<id do segredo>" }` anda a trilha de quem tem esse alvo, para o lado que o modelo diz. Hoje funciona nos diálogos; o aviso na tela entra com o sistema que o usar.

## Mapas
Feitos no editor do jogo ([docs/14 §6](14-mapas-andares-e-visao.md#6-o-editor-de-mapas)). Um arquivo por mapa, com `"schema": 1` e o nome igual ao `id`. Posições em metros, a partir do canto superior esquerdo; ângulos em graus, no sentido do relógio.

```json
{
  "schema": 1,
  "id": "forest_village",
  "size": [60, 40],
  "floors": [
    {
      "name_key": "map.forest_village.ravine",
      "base": { "image": "maps/forest_village/floor_0" },
      "walls": [{ "id": "w1", "kind": "wall", "shape": "line", "points": [[23.5, 0], [25.6, 8.7]] }],
      "zones": [{ "id": "z1", "shape": "polygon", "points": [[28, 0], [31, 0], [30, 40], [26, 40]], "tags": ["water"] }],
      "stamps": [],
      "props": [{ "id": "p1", "prop": "barrel", "at": [22, 30], "rotation": 15 }]
    },
    {
      "name_key": "map.forest_village.clearing",
      "base": { "texture": "textures/forest/grass" },
      "paint": { "mask": "maps/forest_village/paint_1", "textures": ["textures/forest/dirt", "textures/forest/leaves"] },
      "walls": [
        { "id": "w2", "kind": "wall", "shape": "circle", "center": [17, 14.6], "radius": 0.4 },
        { "id": "d1", "kind": "door", "shape": "line", "points": [[41.2, 17.9], [41.2, 20]], "open": false }
      ],
      "zones": [{ "id": "z2", "shape": "circle", "center": [10, 30], "radius": 5, "tags": ["flammable", "organic"] }],
      "stamps": [{ "prop": "rock_large", "at": [12, 8], "rotation": 40, "scale": 1.2, "flip": false, "tint": "#C8C0B0" }],
      "props": [{ "id": "p2", "prop": "campfire", "at": [14, 22] }],
      "points": [{ "id": "bed_1", "kind": "bed", "at": [6, 12] }]
    }
  ],
  "links": [{ "id": "l1", "kind": "ladder", "from": { "floor": 1, "at": [24, 24] }, "to": { "floor": 0, "at": [25, 24] } }],
  "entries": { "road": { "floor": 1, "at": [2, 20] } }
}
```

- `base`, `paint` e `stamps` são fundidos numa imagem ao abrir o mapa; `props` são os objetos vivos ([docs/14 §11](14-mapas-andares-e-visao.md#11-como-um-andar-é-montado)).
- `points` são os lugares da rotina dos NPCs ([docs/15](15-mundo-vivo-e-npcs.md)): `bed`, `work`, `tavern`, `temple`, `square` ou `patrol`. O morador cita o id.
- `base` é uma ilustração (`image`) ou uma textura repetida (`texture`). Sem `base`, o andar só existe onde há pincelada ou carimbo; o resto é abertura.
- Na máscara de `paint`, cada canal (R, G, B, A) é o peso de uma das até 4 `textures`, na ordem.
- O tamanho de um carimbo vem do prop, vezes `scale`; `tint` multiplica as cores.
- As aberturas vêm da transparência do andar fundido, calculadas ao abrir o mapa ([ADR-0019](decisoes.md#adr-0019)). O mapa não guarda máscara delas.
- O estado que muda (porta aberta, barril destruído, névoa explorada) fica no save, não no mapa. Portas e objetos que se usam guardam o estado em flags ([docs/14 §2](14-mapas-andares-e-visao.md#portas-baús-e-alavancas)).
- A porta pode ter `"locked": true` (não abre com a mão) e `"flag"` (a de uma alavanca, por exemplo). O objeto vivo pode ter `text_key`, o que aparece quando é usado, e `items`, os ids de `data/items/` que o grupo leva no primeiro uso (o baú escondido do sótão do moinho, na vila).
- As formas são próximas das do VTT do Pedro, o que permite escrever um importador, se um dia fizer falta.

**Prop** (`data/props/forest.json`)
```json
{ "id": "log", "image": "props/forest/log", "size": [3, 0.8], "wall": "low", "tags": ["flammable"] }
```
`size` em metros é o tamanho no mapa, qualquer que seja a resolução da imagem. `wall` é o tipo de parede da peça ([docs/14 §2](14-mapas-andares-e-visao.md#2-paredes)); sem ele, não bloqueia nada. A colisão é uma cápsula ao longo do lado maior, com a metade do lado menor de raio. `"cover": true` faz da peça uma cobertura ([docs/14 §1](14-mapas-andares-e-visao.md#1-peças-de-um-mapa)), que só entra no mapa como objeto vivo. `use` (`open` ou `toggle`) faz dela algo que se usa, e `used_image` é como ela fica depois: `{ "id": "chest", "image": "props/common/chest", "used_image": "props/common/chest_open", "size": [1, 0.7], "wall": "window", "use": "open" }`.

**Mapas de encontro**: `data/maps/templates/` guarda os 6. Eles marcam **pontos de variação**, e a semente escolhe objetos, inimigos e tesouros a cada visita. O mesmo chão serve a vários.

**Morador** (`data/npcs/forest.json`)
```json
{
  "id": "baker_tonia",
  "name_key": "npc.baker_tonia.name",
  "portrait": "baker_tonia",
  "habits": ["early_riser", "devout"],
  "home_map": "forest_village",
  "points": { "bed": "bed_3", "work": "oven_1" },
  "dialogue": "baker_tonia",
  "shop": "bakery"
}
```
`points` cita os pontos do `home_map`, e `work` é obrigatório: até a rotina, o morador fica parado nele. `habits` e `shop` entram com a F3-01 e a F3-07.

**Diálogo** (`data/dialogues/baker_tonia.json`)
```json
{
  "id": "baker_tonia",
  "start": "hello",
  "nodes": [
    {
      "id": "hello",
      "lines": [
        { "text_key": "dialogue.baker_tonia.hello_again", "when": [{ "type": "has_flag", "flag": "met_tonia" }] },
        { "text_key": "dialogue.baker_tonia.hello" }
      ],
      "choices": [
        { "text_key": "dialogue.baker_tonia.ask_bread", "next": "bread" },
        {
          "text_key": "dialogue.baker_tonia.tell_wolf",
          "when": [{ "type": "has_flag", "flag": "saw_wolf" }],
          "unavailable_key": "dialogue.baker_tonia.find_wolf_first"
        },
        { "text_key": "dialogue.baker_tonia.bye", "effects": [{ "type": "set_flag", "flag": "met_tonia" }] }
      ]
    },
    { "id": "bread", "lines": [{ "text_key": "dialogue.baker_tonia.bread" }] }
  ]
}
```
Vale a primeira fala cujo `when` vale; a última não tem condição. Uma escolha aparece se o `when` dela vale; senão some, ou aparece apagada se tiver `unavailable_key`. Escolher aplica os `effects` e vai ao `next`; sem `next`, ou num nó sem escolhas, a conversa acaba. Até 4 escolhas por nó ([docs/08](08-mundo-e-narrativa.md#diálogo)).

## Saves
- Local: `%APPDATA%\ZehenyaChronicles\saves\`: `auto.json` e um arquivo por espaço (`slot_1.json`…). Quantos espaços e de quanto em quanto tempo salvar sozinho ficam em `data/rules/saves.json`.
- Conteúdo: `format_version`, `game_version`, `saved_at`, `play_seconds`, `rng` (o estado de cada gerador de sorte, por finalidade) e `state`, o `GameState`: flags, o mapa, o líder e o lugar de cada membro, a memória da névoa de cada mapa visitado (um texto por andar), as fichas do grupo (`party`, com os Laços, a evolução, as Habilidades e as marcas de cada um), as Pratas (`silver`) e a mortalidade (`mortality`). Formato 8; o 1 ganha grupo vazio e 0 Pratas, e o jogo põe o grupo de `test_party.json`; o 2 chega sem Laços; o 3, sem as mãos; o 4, no Nível 1, sem Treinos nem PE; o 5, sem Habilidades; o 6, sem marcas e na mortalidade normal; o 7, sem Objetivos.
- **Gravação segura**: escreve em `.tmp`, confere a leitura, guarda o anterior como `.bak` e troca num passo só. Um save ilegível não toma o lugar de um `.bak` bom.
- **Leitura**: com limite de tamanho, e campo desconhecido é erro. Ilegível oferece o `.bak`; de versão mais nova aparece apagado, com o motivo (docs/02, "Erros").
- **Migrações**: uma função por versão, `v1_to_v2`, aplicadas em sequência (`MIGRATIONS` em `content/saves.py`). Nunca se edita uma migração publicada.
- **Saves de exemplo**: cada versão publicada deixa um em `tests/fixtures/saves/`, para sempre.
- Id removido de `data/` entra em `data/config/renamed_ids.json`, com o substituto.
- Salva-se na exploração e no mapa-múndi, pelo menu do Esc. Em combate, não: o automático ocorre logo antes.
- **Automático**: no novo jogo, a cada `autosave_minutes` de exploração (se ninguém estiver numa escada, numa queda ou numa conversa) e ao sair para o título. Também antes de cada combate (F2-01) e ao trocar de mapa (F3-03).
- **Continuar**, no título, carrega o save mais recente, de qualquer espaço.

## O que o `check_content.py` confere
Roda no job `qualidade` do CI, com o mesmo leitor que o jogo usa ao abrir.

1. Todo arquivo entra no modelo, sem campo desconhecido, e nenhum JSON fica sem leitor.
2. Todo id citado existe e nenhum se repete no seu tipo. As imagens, quem confere é o `check_assets.py`.
3. Toda chave de texto existe; as sem uso saem como aviso.
4. Nos mapas, entradas e pontas de ligação caem num ponto livre e se alcançam a partir da primeira entrada. Um vão mais estreito que um token no caminho aparece como lugar inalcançável. Cobertura não é asset fixo.
5. Nos diálogos, todo nó se alcança do começo e chega a um fim. O morador cita um mapa, pontos desse mapa (do tipo certo) e um diálogo que existem.
6. Toda tag de Forma de Magia chega em ao menos duas combinações.
7. No combate, as Condições opostas formam pares; a arma e o comportamento de cada criatura existem; as Condições e tags citadas em `rules/combat.json` existem; cada chefe tem as Fases da sua categoria e no máximo as Características Lendárias dela, com saque que existe; o Covil e os Defeitos citam tags e Condições que existem.
8. Cada integrante de bando cita uma criatura e um andar que existem e está num ponto livre do mapa.
9. As fichas de `config/test_party.json` seguem as regras da criação (`rules/characters.json`: Temas, pontos, Níveis, Defeitos, Backgrounds) e citam itens, Formas e Condições que existem, também nos espaços de Treino; o Objetivo cita um modelo que existe e um alvo que ele aceita. As Habilidades da ficha cabem no Aspecto e no Nível dele. As regras da evolução valem e dão Sucessos a todo grau. Os itens comuns da criação existem e não são Kits. Aspectos, Defeitos e Backgrounds citam situações, tags, armas e Condições que existem. Cicatrizes citam tags que existem e não repetem id de Defeito; Rótulos citam tags e Condições que existem; a Condição do Luto (`rules/death.json`) existe. Um modelo de Objetivo sem `waits_key` tem um alvo que o jogo lista.

Entram com os dados que conferem:
- transições para outros mapas num ponto livre (F3-03);
- a tag `light`, hoje com uma combinação; a segunda, revelar quem está `Oculto` (Pedro), entra com a furtividade (F3-02);
- missões que podem ser concluídas e têm resultado para a falha (F3-05);
- quantidades comparadas com o teto do `docs/01` (F4-01).

## Receita: criar um inimigo
1. Escreva a entrada em `data/creatures/` e os textos em `pt_br.json`.
2. Gere o provisório: `uv run python tools/make_placeholder.py`.
3. Ponha-o num encontro de `data/encounters/`.
4. Rode `check_content.py` e o simulador (`tools/simulate_combat.py`).
5. Jogue o encontro. Nenhuma linha de Python deve mudar.
