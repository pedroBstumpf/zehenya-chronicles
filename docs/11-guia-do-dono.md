# 11 — Guia do dono

O que **você**, Pedro, faz. O resto é tarefa do Claude.

## 1. Preparar o computador (uma vez)
| Programa | Para quê | Como conferir no terminal |
|----------|----------|---------------------------|
| [Git for Windows](https://git-scm.com/download/win) | versões; inclui o Git Bash | `git --version` |
| [uv](https://docs.astral.sh/uv/getting-started/installation/) | instala o Python certo e as bibliotecas | `uv --version` |
| Cursor + extensão Claude Code | escrever o jogo | a extensão aparece na barra lateral |
| GitHub Desktop | revisar e enviar | — |
| [Krita](https://krita.org) ou o programa de pintura que preferir | ilustrar andares com transparência, a partir da F1-12 | — |

Não precisa instalar o Python à parte: o `uv` cuida disso.

## 2. Colocar a documentação no repositório (uma vez)
1. GitHub Desktop → *File › Clone repository* → `pedroBstumpf/zehenya-chronicles`.
2. Copie **o conteúdo** do `.zip` para a pasta clonada. `README.md` e `CLAUDE.md` ficam na raiz; a pasta `.github` também vai.
3. Leia as [decisões em aberto](01-produto.md#decisões-em-aberto) e os [ADRs](adr/README.md). Mude o que não concordar agora: depois do código, mudar fica mais caro.
4. No GitHub Desktop, resumo do commit: `0001 docs(docs): add project documentation and agent instructions`.
5. *Commit to main* e *Push origin* (ou *Publish branch*).

Esse é o único commit direto na `main`. O número vai à mão porque o hook ainda não existe.

**O repositório é público**, como você decidiu: ao enviar, qualquer pessoa pode ler o GDD.

## 3. Configurar o GitHub (uma vez)
Em `github.com/pedroBstumpf/zehenya-chronicles/settings`:

| Onde | Campo | Valor | Por quê |
|------|-------|-------|---------|
| General › Pull Requests | Allow merge commits | desligado | histórico em linha reta |
| | Allow squash merging | desligado | mantém os commits numerados |
| | Allow rebase merging | **ligado** | único modo de integrar |
| | Automatically delete head branches | **ligado** | sem branches velhas |
| Advanced Security (ou Code security) | Push protection | **ligado** | barra chaves em commits |

Depois da F0-02, em *Rules › Rulesets › New branch ruleset*:

| Campo | Valor |
|-------|-------|
| Name | `main` |
| Enforcement status | Active |
| Target branches | Include default branch |
| Restrict deletions | ligado |
| Block force pushes | ligado |
| Require a pull request before merging | ligado, com 0 aprovações |
| Require status checks to pass | `qualidade`, `testes (windows-latest)`, `testes (ubuntu-latest)` |

O GitHub muda nomes de tela às vezes. Se não achar um campo, procure pelo nome na busca das configurações. As regras podem não ser aplicadas em repositório privado no plano gratuito.

## 4. Primeira tarefa
No Cursor: *File › Open Folder* → a pasta do projeto → painel do Claude Code → conversa nova, em **modo de planejamento**:

> Leia o CLAUDE.md e faça a tarefa F0-01 do docs/12. A pasta já tem a documentação e o commit 0001 existe na main: gere o projeto nesta mesma pasta sem sobrescrever esses arquivos. Use as configurações do docs/13. Mostre o plano antes de editar.

## 5. Rotina de cada tarefa
1. Conversa nova: *"Faça a tarefa F0-04 do docs/12"*.
2. Leia o plano e responda às perguntas.
3. **Jogue** o que foi feito, seguindo a lista que o Claude entrega.
4. Leia "O que aprender aqui" e abra os arquivos citados.
5. GitHub Desktop: revise, *Push origin*, *Create Pull Request*.
6. No GitHub, com tudo verde: *Rebase and merge*.
7. GitHub Desktop: volte à `main` e *Pull origin*.
8. `/clear` e a próxima.

### Frases úteis
| Você quer | Diga |
|-----------|------|
| Entender algo | *"Me explique `resolve_attack` com um exemplo, sem mudar nada."* |
| Decidir design | *"Antes de fazer, me dê 2 opções e diga o que o jogador sentiria em cada uma."* |
| Guardar uma ideia | *"Anote em Ideias no docs/10 e continue."* |
| Corrigir | *"Isso contradiz o docs/06. Corrija e crie um teste."* |
| Depois da v1.0.0 | *"Novo update: …"* |

## 6. Suas decisões e seu trabalho manual
| Quando | O quê |
|--------|-------|
| F0-01 | Aprovar os ADRs |
| F0-03 | Rodar a medição no seu PC e enviar o resultado ao Claude |
| F1-02 em diante | Montar os mapas no editor |
| F1-12 | Produzir texturas e assets da Floresta e aprovar o estilo: ele define o padrão de todas |
| Fim da Fase 1 | Organizar o teste com 3 pessoas |
| F2-03 e F2-05 | Aprovar missões e definir os 4 companheiros prontos |
| **Antes da F2-07** | Definir o vilão, os 3 tenentes e os três finais |
| **Antes da F1-10** | Revisar os Aspectos e os Defeitos, e escrever os Rótulos de Background |
| **Antes da F2-06** | **Definir os preços** de montarias, casas e lojas. Itens seguem a fórmula do livro |
| F3-01 | Revisar os Aspectos depois do teste com jogadores: cortar, renomear, ajustar |
| Fase 3 | Texturas e assets de cada bioma, cerca de 4 ilustrações de andar, uns 60 retratos (12 do protagonista, 30 de moradores, 18 de criaturas, companheiros e chefes) e a leitura de todos os textos |
| F4-03 | Organizar o teste com 5 pessoas |
| F4-03 | Decidir onde publicar |

## 7. Se algo der errado
| Problema | O que fazer |
|----------|-------------|
| O commit foi recusado | Leia a última linha vermelha: formato da mensagem ou lint. Peça ao Claude para corrigir |
| O CI falhou por rede | *Re-run failed jobs* |
| O jogo não abre | Copie o erro do terminal para o Claude, com o que você fez antes |
| Quero desfazer a tarefa | Não faça merge. Volte à `main` e apague a branch |
| A `main` quebrou depois do merge | Peça: *"crie uma branch fix que reverta a tarefa X"* |
| Conflito na PR | Não clique em *Update branch*. Peça ao Claude para fazer o rebase |
