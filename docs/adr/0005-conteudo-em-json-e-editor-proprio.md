# ADR-0005 — Conteúdo em JSON e editor de mapas próprio

- **Status**: Proposto
- **Data**: 2026-12-15 (revisto no mesmo dia: antes previa o Tiled)

## Contexto
O jogo terá centenas de definições, escritas por Pedro e Claude, e um erro de digitação não pode aparecer só no meio de uma partida. Com cenários ilustrados, o mapa deixou de ser feito de tiles: é imagem, paredes, zonas e ligações entre andares. O Pedro quer criar mapas como no VTT dele.

## Decisão
- Definições em **JSON**, com modelos em **pydantic** e campos desconhecidos proibidos.
- Mapas em JSON próprio, com formas parecidas com as do VTT: parede em linha, círculo e porta.
- **Editor como uma cena do jogo** (`--editor`), com as ferramentas e os atalhos do VTT. Usa o mesmo motor, então o que se vê é o que se joga.
- `check_content.py` valida tudo no CI.
- Condições e efeitos têm um vocabulário único, usado por eventos, diálogos, missões e mapas.

## Consequências
- Criar um inimigo, evento ou mapa não exige Python.
- O editor custa uma tarefa na Fase 1 e cresce com o jogo. Em troca, dispensa exportar, converter e conferir em outro programa.
- As peças do editor (alças, zoom, desfazer) também servem ao jogo.
- JSON não aceita comentários: a intenção vai para o campo opcional `note`.

## Alternativas consideradas
- **Usar o VTT como editor e exportar**: aproveita o que já existe. Mas ele não tem aberturas, tipos de parede, zonas com tags nem ligações, e roda com servidor e conta. Seria preciso mudar os dois projetos. Importar uma cena dele continua possível, pois as formas são parecidas.
- **Tiled**: excelente para tiles. Para imagens com paredes livres, sobra quase nada dele.
- **YAML**: mais agradável de escrever; pede outra dependência e tem conversões implícitas que confundem.
- **SQLite**: difícil de revisar numa PR.
