# CLAUDE.md

@AGENTS.md

## Situação (21/12/2026)
- **Fase 0 completa.** Base: uv, lint, tipos, testes, fronteiras e hooks (F0-01); CI com testes no Windows (ADR-0018) e `.zip` por tag (F0-02); `Canvas` pela placa de vídeo (F0-03); laço com `dt`, pilha de cenas, `InputMap`, `AssetStore` por camadas, `Theme`, `Panel`, `Label`, `MenuList`, provisórios e `check_assets.py` (F0-04); regras puras em `domain/` (F0-05); `content/loader.py`, `check_content.py` e `GameContext` (F0-06).
- **F1-01 feita.** Formato do mapa em `domain/maps.py` e props em `data/props/`. `Camera`, `FloorBaker` (fusão pela CPU, ao abrir) e `FloorRenderer` (paralaxe, `data/rules/floors.json`). `MapView` e a cena `exploration`, aberta com `uv run zehenya --map sandbox`.
- **F1-02 feita.** Editor com `uv run zehenya --editor <id>`: cena `map_editor` (ferramentas em `tools.py`), edição pura e desfazer por fotos em `domain/map_editing.py` (ADR-0017), gravação em `content/writer.py`, pincel em `engine/brush.py`. Objetos vivos, parados ou animados (`AnimatedImage`), no editor e na exploração. Teclas do editor na seção `editor` do `input.json`. `check_assets.py` confere animados e tem `--fix`; `--watch-assets` recarrega a arte.
- **F1-03 feita.** Colisão por cápsulas e chão em `domain/movement.py`; malha de 25 cm e A* entre andares em `domain/navigation.py`; grupo, rastro, ligações e queda em `domain/exploration.py` (`Party`). Aberturas calculadas ao abrir o mapa (ADR-0019, `MapView.grounds`). `Tween`, `TokenSprite`, `CharacterView`; coberturas são props com `cover`. Grupo de teste em `data/config/test_party.json`, valores em `data/rules/movement.json`. `check_content.py` confere entradas e ligações livres e alcançáveis. A queda só mostra a Ameaça: aplicar o dano espera os personagens (F2-03).
- **F1-04 feita.** Visão em `domain/vision.py`: polígono do VTT com numpy, numa grade de 25 cm; linha do olho entre andares; `sees()` simétrico para tokens, que mostra os moradores; memória em `Explored`. `FogRenderer` multiplica a tela; `MapView.set_fog`. Visão do grupo somada; andar de cima translúcido inteiro. F6 no editor vê como jogador. Valores em `data/rules/vision.json`; o `escuro` (6 m) entra com a F3-01. Cabana com porta e janela no `sandbox`.
- **F1-05 feita.** Portas, baús e alavancas em `domain/interaction.py`: o estado é uma flag `"<mapa>.<id>"` que inverte o mapa (ADR-0020); porta `locked` e `flag` dividida com alavanca; prop com `use` e `used_image`. Diálogos em `domain/dialogue.py` (`data/dialogues/`), moradores em `domain/npcs.py` (`data/npcs/`), parados no ponto `work`. `DialogueBox` na exploração; E ou clique usa. Itens no baú esperam a F2-03. No `sandbox`: cercado com portão, alavanca, baú e o eremita Odo.
- **F1-06 feita. Fase 1 completa.** Saves em `content/saves.py` (`SaveRepository`: gravação segura com `.tmp` e `.bak`, migrações em `MIGRATIONS`, `save_corrupted` e `save_newer`). O `GameState` guarda o lugar do grupo (`Location`) e a névoa de cada mapa (`Explored.dump`); o `Rng` dá e retoma o estado. `GameContext` faz `new_game`, `load`, `save` e `autosave`; `SceneManager.reset` troca a pilha. Cenas `pause` (Esc na exploração) e `saves`; `ConfirmDialog` na `ui/`. Novo jogo abre o mapa de `data/config/new_game.json`; automático no novo jogo, a cada `autosave_minutes` e ao sair para o título (`data/rules/saves.json`). O F5 do editor usa a cena `map_test`, que não salva. Nos testes, `APPDATA` aponta para uma pasta temporária. `renamed_ids.json` entra com o primeiro id removido. Em seguida, o Pedro definiu a magia (ADR-0021).
- **F2-00 feita.** Magia em `domain/magic.py`: `FormDef` e `MethodDef` (En, Po, In; divisão, alcance, área, `push`, Ação Extra), `cast` com o Poder escolhido antes de rolar (custo sempre, sem o piso de 2; `minimum` em `power_result`), `inflictions`, e o `Grimoire` (`pick` por Nível, `read_book` em qualquer Nível). As 71 Formas em `data/magic/`, uma por Escola; prontas, as seis do Grau 1 da Elementarística. 23 tags e as 17 combinações em `data/tags/` (efeitos novos `ignore_armor` e `invert_item`), Condições de magia em `data/conditions/`, `rules/magic.json`. `check_content.py` pede 2 combinações por tag de Forma. Sem tela: a Magia aparece com o combate.
- **F2-01 feita.** Combate no domínio, sem tela. Grade de 75 cm sobre a malha de 25 cm em `domain/grid.py` (`CombatGrid.from_map`: linha de visão, cobertura, muretas, andares, saídas, busca). `Battle` em `domain/combat.py`: turnos alternados, ordens (`Order`) com prévia, `Pending`/`Reply` para a Reação do jogador, eventos em `battle.log`, as ações de `data/actions/`, armas de `data/items/weapons.json`, Ação Extra, magia, chefe com Fases, dados próprios e Ação Lendária. Regras em `rules/combat.json` e `rules/bosses.json`. IA em `domain/combat_ai.py`, com comportamentos de `data/behaviors/`. Seis criaturas em `data/creatures/`. Condições opostas se consomem (`opposite`); positiva repetida fica com o maior Nível; `Protegido` vale uma Reação. `tools/simulate_combat.py` mede as metas do docs/09.
- **F2-02 feita.** Combate no mapa, como modo da exploração: `CombatMode` em `scenes/exploration/combat.py`. Bandos em `data/encounters/` (`domain/encounters.py`): ver um hostil começa a luta, os outros ficam de fora até serem atingidos e entram com o bando contra quem os atingiu; vencido, não volta (flag). O cenário reage (`Scenery`/`Piece`): a grama queima e passa o fogo, o barril `explosive` explode e some (`gone_flag`), o raio salta em cadeia, a água molha. A IA anda um passo por vez (`combat_ai.step`), esperando o `EventAnimator`. `ActionPreview`, `GridOverlay`, `EffectPlayer`, `TokenMarks`, `TabBar`, `LimitBar`, `Tooltip`, `ReactionPanel`, `TimingBar`, `DiceTray` e `PowerSlider`; tamanhos, cores e efeitos em `data/ui/combat.json`. Sem pausa nem salvamento durante a luta; derrota volta ao título.
- **F2-03 feita** (a metade do domínio; as telas são a F2-03b). Ficha em `domain/characters.py` (`Character`, `problems` com as regras da criação de `rules/characters.json`) e Cartas de Item em `domain/items.py`. 74 Aspectos (com filtros em `domain/aspects.py`: `Support`, `Context`, `applies`, `adds`), 30 Defeitos (`when`, `voluntary`) e 20 Backgrounds em `data/aspects/` e `data/backgrounds/`; itens em `data/items/items.json`. O `GameState` guarda o grupo e as Pratas (save formato 2); `GameContext.ensure_party` põe o `test_party.json`. O combate lê a ficha (`fighter_from_character`, `sheet_after`): Defeitos, Backgrounds +2, Rótulos que ajudam, divisão do Poder com as Condições dos Aspectos (`Order.split`). Usar item e Kit, Arremessar, Armar armadilha e Furtar (Pratas pelo Poder). Na tela, Q troca o par (`Battle.fitting`) e F a divisão. Depois da luta, as Passageiras somem (até a F3-01) e quem caiu levanta com 1 (até a F2-04).
- **F2-03b feita.** Criação em `domain/creation.py` (`Draft` imutável: cada escolha devolve outro rascunho ou recusa; `random_draft`, `finish` com Laços e Pratas) e na cena `character_creation` (passos em `steps.py`, Ctrl+R sorteia, um companheiro opcional). Novo jogo abre a criação; o `test_party.json` ficou para `--map`, teste do editor e saves sem fichas. Ficha na cena `party` (C e I na exploração; Enter equipa, G dá). Componentes da ficha na `ui/` e `presentation/item_view.py`; `InputMap` com modo de digitar (`TextField`) e a seção `menus`. Save formato 3 (`bonds`). Itens com `icon` e Kits com `tool_for`.
- **F2-03c feita.** Mãos e barra rápida (ADR-0022): regras de lugar em `domain/hands.py`, usadas pela ficha (`Carried.hand`, `.bar`; `hold`, `put_in_bar`) e pela luta (`Stock`). Arco, besta e lança pegam as duas mãos (`hands` em `weapons.json`). Ataque, Bloquear e Aparar saem da mão (`Order.hand`, `Reply.hand`); Trocar a arma traz da barra; o resto da mochila fica fora da luta. Resistir a golpe físico só com armadura. `MethodDef.reaction` e `Battle.reaction_forms` esperam a Barreira (F3-09). `QuickBar` no combate e na Mochila; o `ReactionPanel` saiu. Seção `combat` no `input.json`; o X não cancela. Save formato 4: `settle_hands` ao carregar. **Próxima tarefa**: `F2-04`, no `docs/10`.
- **Objetivo**: o jogo completo da v1.0.0 (`docs/01`), em seis fases. Não é protótipo.
- **Regras**: são as do livro *Estória*, do Pedro. `docs/06` e `docs/09` traduzem; `docs/16` diz o que é dado, o que é automático e onde o jogo difere. Se o livro não diz, pergunte.
- **Assets**: todos provisórios, gerados por Python, até a F5-03. Nenhuma tarefa espera arte (`docs/05`, "Trocar os assets").
- **Decisões do Pedro, não invente**: o efeito de cada Forma de Magia (F3-09 a F3-13), companheiros (F3-06), preço das montarias (F3-07), vilão e finais (F3-08).
- O Pedro pediu simplicidade: na dúvida, a solução menor.

## Com quem você trabalha
Pedro é o dono: decide o design, aprova planos e faz os merges. Ele quer **aprender game design e programação de jogos no processo**:
- Explique as decisões técnicas em português claro, com o motivo, sem aula longa.
- Em decisão de game design, dê opções com sua recomendação e diga o que o jogador sentiria em cada uma.

## Como trabalhar
- **Uma tarefa = uma branch = uma conversa.** Leia só os documentos da coluna "Ler" da tarefa, e deles só a seção indicada.
- Tarefa que mexe em mais de ~3 arquivos: apresente um plano antes de editar. Uma rodada de perguntas, só as que mudam o resultado; depois, termine sem pedir autorização a cada passo.
- Faça só o que a tarefa pede. Ideia boa fora do escopo vira item em "Ideias" no `docs/10`.
- Regra de jogo: primeiro o teste de domínio, depois a regra, depois a tela.
- Valores de balanceamento são iniciais. Ajuste em `data/`, com o simulador, e registre no documento.
- Visão, paredes e névoa já existem em TypeScript no VTT do Pedro (github.com/pedroBstumpf/DiceTag): veja o `docs/14` §7 antes de reescrever.
- Antes de usar uma biblioteca, confira a API atual (Context7 ou documentação oficial).
- Rode antes de cada commit: `uv run ruff format . && uv run ruff check . && uv run mypy && uv run pytest`.
- No Windows, commite pelo Bash com heredoc (`git commit -F - <<'EOF'`).
- Push só da branch da tarefa e só quando o Pedro pedir.
- Se você abriu o jogo ou outro processo, feche-o antes de devolver a vez.

## Documentação
- Cada fato mora em **um** lugar. Antes de escrever, procure onde ele já está; nos outros, ponha um link.
- Escreva o que vale **agora**. O que mudou e por quê fica no Git e em `docs/decisoes.md`, nunca como "antes era assim" no meio da regra.
- Quando uma lista vira dado (`data/`), apague-a do documento.
- Documento novo só se nenhum dos atuais servir.

## Ao concluir uma tarefa
1. Liste os commits e o que testar à mão, com as teclas e o resultado esperado.
2. Liste as pendências do Pedro.
3. Escreva "O que aprender aqui": 2 ou 3 frases com o conceito usado e onde vê-lo no código.
4. No último commit, marque `[x]` no `docs/10` e atualize a "Situação" acima. Sugira `/clear`.

## Compact instructions
Ao compactar, preserve: ID da tarefa, branch atual, arquivos alterados, decisões tomadas e pendências.
