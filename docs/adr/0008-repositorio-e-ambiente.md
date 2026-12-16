# ADR-0008 — Repositório público, Windows, Cursor e uv

- **Status**: Proposto
- **Data**: 2026-12-15

## Contexto
O repositório `pedroBstumpf/zehenya-chronicles` está público e vazio (15/12/2026). O desenvolvimento será no Windows, com Cursor e a extensão Claude Code. O playbook registra dois problemas a evitar: regras da `main` que não se aplicam em repositório privado no plano gratuito, e mensagens de commit recusadas por causa do PowerShell.

## Decisão
- **Repositório público** (confirmado pelo Pedro), sem arquivo de licença: todos os direitos reservados até decisão em contrário.
- **uv** para Python, dependências e comandos, com `uv.lock` no repositório.
- Hooks pelo **pre-commit**, com scripts em Python: funcionam igual no Windows e no Linux, e o leitor da mensagem aceita o BOM do PowerShell.
- CI em **Windows e Linux**. O build final é do Windows.
- Git comum para os assets finais, em WebP e com até 5 MB por arquivo. Os originais das ilustrações ficam fora. Git LFS só se o repositório passar de 500 MB.

## Consequências
- O GDD, os textos e a arte ficam visíveis. Spoilers importantes podem ficar num repositório privado à parte até o lançamento.
- Outras pessoas podem ler o código, mas sem licença não têm permissão de reutilizá-lo.
- Se o repositório virar privado, reveja o ruleset e a *push protection*.

## Alternativas consideradas
- **Privado**: protege a história, mas pode perder a aplicação das regras no plano gratuito.
- **pip + venv**: funciona, mas exige instalar o Python certo à mão e não trava versões sozinho.
- **lefthook e commitlint**, como no playbook: pedem Node, que este projeto não usa.
