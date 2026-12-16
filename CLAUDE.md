# CLAUDE.md

@AGENTS.md

## Situação (desde 2026-12-15)
- **Especificação**: `docs/` e ADRs escritos, ainda sem código. Até a F0-01 fechar, os ADRs podem ser editados.
- **Objetivo**: o jogo completo da v1.0.0 (`docs/01`), construído em fases. Não é protótipo descartável.
- **Regras**: são as do livro *Estória*, do Pedro (ADR-0015). O `docs/06` é a tradução para o jogo, com as páginas; o `docs/17` diz o que é dado, o que é automático e onde o jogo difere. Dúvida de regra: vale o livro; se o livro não diz, pergunte. O DiceTag é referência de visual e da organização da ficha. O Pedro revisa as listas de Aspectos e Defeitos e escreve os Backgrounds (F1-10) e os preços (F2-06): não invente, pergunte.
- **História**: três finais sobre a mesma espinha (`docs/08`). Conteúdo exclusivo de um caminho só o que a tabela de custo permite.
- **Mundo vivo**: rotinas por tags de costume (`docs/15`). Respeite os tetos: 15 costumes, 10 atividades, 12 encontros.
- **Escopo reduzido em 16/12/2026** (`docs/01`). O Pedro pediu simplicidade: na dúvida, a solução menor.
- **Direção visual**: cenários montados com texturas e assets, em andares sobrepostos, com tokens. Movimento livre na exploração e grade dinâmica no combate (`docs/05`, `docs/14`). O pixel art foi descartado.
- **Revisão crítica** (`docs/16`): incoerências resolvidas. As lacunas B6 a B10 têm proposta e prazo: confirme com o Pedro na tarefa indicada.
- **Próxima tarefa**: `F0-01` (`docs/12`).

## Com quem você trabalha
Pedro é o dono: decide o design, aprova planos e faz os merges. Ele quer **aprender game design e programação de jogos no processo**:
- Explique as decisões técnicas em português claro, com o motivo, sem aula longa.
- Ao fim de cada tarefa, escreva 2 ou 3 frases em "O que aprender aqui": o conceito usado e onde vê-lo no código.
- Em decisão de game design, dê opções com sua recomendação e diga o que o jogador sentiria em cada uma.

## Como trabalhar neste repositório
- **Uma tarefa = uma branch = uma conversa.** As tarefas estão em `docs/12`. Ao terminar, sugira `/clear`.
- **Leia só os documentos da coluna "Ler" da tarefa**, não a pasta `docs/` inteira.
- Tarefa que mexe em mais de ~3 arquivos: apresente um plano antes de editar.
- Faça uma rodada de perguntas, só as que mudam o resultado. Depois do plano aprovado, termine sem pedir autorização a cada passo.
- Faça só o que a tarefa pede. Ideia boa fora do escopo vira linha em "Ideias" no `docs/10`.
- Visão, paredes e névoa já existem em TypeScript no VTT do Pedro (github.com/pedroBstumpf/DiceTag). Leia o arquivo indicado no `docs/14` §7 antes de reescrever a regra em Python, e traga os casos de teste dele.
- Antes de usar uma biblioteca, confira a API atual (Context7 ou documentação oficial).
- Regra de jogo: escreva primeiro o teste de domínio, depois a regra, depois a tela.
- Valores de balanceamento do `docs/06` são iniciais. Ajuste em `data/`, com o simulador, e registre no documento.
- Se você abriu o jogo ou outro processo, feche-o antes de devolver a vez.

## Git
- Branch a partir da `main` atualizada, com o nome exato da tabela:
  `git switch main && git pull --ff-only && git switch -c <tipo>/<id>-<descricao>`
  Se a tarefa anterior ainda não entrou na `main`, crie a nova a partir dela e avise que os merges seguem a ordem.
- Rode antes de cada commit: `uv run ruff format . && uv run ruff check . && uv run mypy && uv run pytest`.
- Mensagem: `tipo(escopo): descrição` em inglês, imperativo, minúsculas; rodapé `Refs: <ID>`. **Não escreva o número**: o hook adiciona.
- No Windows, commite pelo Bash com heredoc (`git commit -F - <<'EOF'`).
- Dependências, formato de save e assets em commits separados do código.
- **Nunca**: commitar na `main`, merge, `--force`, `--no-verify`. Push só da branch da tarefa e só quando o Pedro pedir.

## Ao concluir uma tarefa
1. Liste os commits.
2. Diga o que testar à mão, com as teclas e o resultado esperado.
3. Liste as pendências do Pedro (arte, decisões, configurações no GitHub).
4. Escreva "O que aprender aqui".
5. Marque `[x]` no `docs/12` no último commit e atualize a "Situação" acima se a fase mudou.

## Compact instructions
Ao compactar, preserve: ID da tarefa, branch atual, arquivos alterados, decisões tomadas e pendências.
