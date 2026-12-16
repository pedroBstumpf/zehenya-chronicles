# AGENTS.md — Regras para quem (ou o que) escreve código neste repositório

Resumo para pessoas e assistentes de IA. Os detalhes estão em `docs/`.

## Antes de mudar qualquer coisa
1. Leia o documento da área: `docs/02` arquitetura, `docs/03` código, `docs/04` cenas e componentes, `docs/05` arte e áudio, `docs/06` sistemas de jogo, `docs/07` dados, `docs/08` mundo, `docs/09` segurança e operação, `docs/14` mapas, andares e visão, `docs/15` mundo vivo e NPCs.
2. Se a mudança contradiz um documento ou ADR, **pare** e proponha a alteração no ADR (`docs/adr/`).
3. Se falta uma decisão de game design, recomende uma opção com o motivo e pergunte. Não invente regra em silêncio.

## Regras inegociáveis
- **`domain/` e `content/` não importam `pygame`.** Regras do jogo são Python puro, testadas sem abrir janela.
- **`engine/` e `ui/` não conhecem as regras do jogo.** Recebem dados prontos para desenhar.
- **Uma cena não importa outra.** A troca passa pelo `SceneManager`.
- **Conteúdo é dado, não código.** Aspecto, inimigo, item, evento, missão e diálogo novos entram em `data/`. Um `if enemy_id == "wolf"` no código está errado: crie uma tag ou um efeito.
- **NPC age por tags de costume**, nunca por código próprio. O mundo é calculado uma vez por período, não a cada quadro (ADR-0013).
- **Nenhum id órfão**: todo id citado em `data/` existe. `check_content.py` confere.
- **Aleatoriedade só pelo `Rng` do domínio**, que recebe semente. `random` é proibido no lint.
- **Toda regra de jogo nova tem teste de domínio.** Bug corrigido ganha teste que falhava antes.
- **Saves são JSON com `format_version`.** Nunca `pickle`. Mudou o formato: migração e teste com um save antigo.
- **Reutilize antes de criar**: consulte o catálogo do `docs/04`. Componente novo entra no catálogo no mesmo commit.
- **Textos da interface ficam em `data/text/pt_br.json`**, nunca no código.
- **Só `engine/canvas.py` desenha** com o Pygame (ADR-0011).
- **Exploração em metros, combate em quadrados de 75 cm**; pixels só existem no motor. Conversão entre tela e mapa só em `engine/camera.py`.
- **Mapas são dados**: nenhum script dentro deles, e todo arquivo de fora passa por validação.
- **A grade só existe no combate** (ADR-0003). A malha de 25 cm é interna e nunca aparece.
- **O que muda de estado é objeto, zona ou efeito**, nunca parte do andar fundido (ADR-0012).
- **Cores da interface só da paleta** (`docs/05`).
- **Provisório é visível**: asset sem arte final fica em `assets/placeholder/`. Nunca substitua arte final por provisória.
- **Asset de terceiro ou de IA** tem origem registrada (`docs/05`). Não imite personagens ou mapas de outros jogos, nem o estilo de um artista vivo.
- **Movimento e animação usam `dt`**, nunca contagem de quadros.

## Git
Uma tarefa = uma branch (`<tipo>/<id>-<descricao>`), criada da `main` atualizada. Commits pequenos no formato `NNNN tipo(escopo): descrição`, em inglês; o hook põe o número. Nunca commitar na `main`, fazer merge, `--force` ou `--no-verify`. Plano de tarefas: `docs/12`.

## Comandos
```bash
uv run zehenya                              # abre o jogo
uv run pytest                               # testes
uv run ruff check . && uv run ruff format . # lint e formatação
uv run mypy                                 # tipos
uv run lint-imports                         # fronteiras de camadas
uv run python tools/check_content.py        # dados (a partir da F0-06)
uv run python tools/check_assets.py         # assets (a partir da F0-04)
```

## Definição de pronto
Lint, tipos, fronteiras e testes verdes · conteúdo e assets válidos · jogo aberto e a mudança vista na tela · documentação e catálogo atualizados se algo mudou.
