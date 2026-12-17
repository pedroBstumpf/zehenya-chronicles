# AGENTS.md — Regras para quem (ou o que) escreve código neste repositório

Resumo para pessoas e assistentes de IA. Os detalhes estão em `docs/`.

## Antes de mudar qualquer coisa
1. Leia o documento da área (índice no [README](README.md#documentação)).
2. Se a mudança contradiz um documento ou ADR, **pare** e proponha a alteração no ADR (`docs/decisoes.md`).
3. Se falta uma decisão de game design, recomende uma opção com o motivo e pergunte. Não invente regra em silêncio.

## Regras inegociáveis
- **`domain/` e `content/` não importam `pygame`.** Regras do jogo são Python puro, testadas sem abrir janela.
- **`engine/` e `ui/` não conhecem as regras do jogo.** Recebem dados prontos para desenhar.
- **Uma cena não importa outra.** A troca passa pelo `SceneManager`.
- **Conteúdo é dado, não código.** Aspecto, inimigo, item, evento, missão e diálogo novos entram em `data/`. Um `if enemy_id == "wolf"` no código está errado: crie uma tag ou um efeito.
- **Ações são fixas e iguais para todos**: Itens, Combate, Magia, Movimento e Interação ([docs/06 §4](docs/06-sistemas-de-jogo.md#ações)). Nenhum Aspecto dá ação ou Reação própria.
- **Aspecto não muda regra**: soma no Poder onde a situação combina e aplica Condições condizentes com o nome. Só Habilidades mudam regras; efeitos específicos de magia vêm das Formas de Magia ([docs/06 §3](docs/06-sistemas-de-jogo.md#3-aspectos-temas-e-defeitos)).
- **NPC age por tags de costume**, nunca por código próprio. O mundo é calculado uma vez por período, não a cada quadro (ADR-0013).
- **Nenhum id órfão**: todo id citado em `data/` existe. `check_content.py` confere.
- **Aleatoriedade só pelo `Rng` do domínio**, que recebe semente. `random` é proibido no lint.
- **Toda regra de jogo nova tem teste de domínio.** Bug corrigido ganha teste que falhava antes.
- **Saves são JSON com `format_version`.** Nunca `pickle`. Mudou o formato: migração e teste com um save antigo.
- **Reutilize antes de criar**: consulte o catálogo do `docs/04`. Componente novo entra no catálogo no mesmo commit.
- **Textos da interface ficam em `data/text/pt_br.json`**, nunca no código.
- **Só `engine/canvas.py` desenha na tela** (ADR-0011). Montar uma imagem fora dela, como a fusão dos andares no `engine/floors.py`, é feito uma vez, ao abrir o mapa.
- **Exploração em metros, combate em quadrados de 75 cm**; pixels só existem no motor. Conversão entre tela e mapa só em `engine/camera.py`.
- **Mapas são dados**: nenhum script dentro deles, e todo arquivo de fora passa por validação.
- **A grade só existe no combate** (ADR-0003). A malha de 25 cm é interna e nunca aparece.
- **O que muda de estado é objeto, zona ou efeito**, nunca parte do andar fundido (ADR-0012).
- **Cores da interface só da paleta** (`docs/05`).
- **Asset se pede por id**, nunca por caminho, extensão ou tamanho em pixels. O tamanho na tela vem dos dados. Só o `AssetStore` abre arquivos, primeiro em `assets/game/`, depois em `assets/placeholder/` (ADR-0016).
- **Provisório sai do gerador** (`tools/make_placeholder.py`), nunca é retocado à mão e nunca vai para `assets/game/`.
- **Asset de terceiro ou de IA** tem origem registrada (`docs/05`). Não imite personagens ou mapas de outros jogos, nem o estilo de um artista vivo.
- **Movimento e animação usam `dt`**, nunca contagem de quadros.

## Git
Branch `<tipo>/<id>-<descricao>`, criada da `main` atualizada. Commits `tipo(escopo): descrição` em inglês, com rodapé `Refs: <ID>`; o hook põe o número. **Nunca** commitar na `main`, fazer merge, `--force` ou `--no-verify`. Detalhes no `docs/03`.

## Comandos
```bash
uv run zehenya                              # abre o jogo
uv run zehenya --map sandbox --watch-assets # abre um mapa e recarrega a arte salva
uv run zehenya --editor sandbox             # editor de mapas (id novo cria um mapa)
uv run pytest                               # testes
uv run ruff check . && uv run ruff format . # lint e formatação
uv run mypy                                 # tipos
uv run lint-imports                         # fronteiras de camadas
uv run python tools/check_content.py        # dados (a partir da F0-06)
uv run python tools/check_assets.py         # assets (a partir da F0-04)
```

## Definição de pronto
Lint, tipos, fronteiras e testes verdes · conteúdo e assets válidos · jogo aberto e a mudança vista na tela · documentação e catálogo atualizados se algo mudou.
