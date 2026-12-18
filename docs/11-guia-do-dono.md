# 11 — Guia do dono

O que **você**, Pedro, faz. O resto é tarefa do Claude.

## 1. Preparar o computador (uma vez)
| Programa | Para quê | Como conferir no terminal |
|----------|----------|---------------------------|
| [Git for Windows](https://git-scm.com/download/win) | versões; inclui o Git Bash | `git --version` |
| [uv](https://docs.astral.sh/uv/getting-started/installation/) | instala o Python certo e as bibliotecas | `uv --version` |
| Cursor + extensão Claude Code | escrever o jogo | a extensão aparece na barra lateral |
| GitHub Desktop | revisar e enviar | — |
| [Krita](https://krita.org) ou o programa de pintura que preferir | ilustrar andares com transparência, a partir da F5-03 | — |

Não precisa instalar o Python à parte: o `uv` cuida disso.

## 2. Configurar o GitHub (uma vez)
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
| Require status checks to pass | `qualidade`, `testes (windows-latest)` |

O GitHub muda nomes de tela às vezes. Se não achar um campo, procure pelo nome na busca das configurações. As regras podem não ser aplicadas em repositório privado no plano gratuito.

## 3. Primeira tarefa
No Cursor: *File › Open Folder* → a pasta do projeto → painel do Claude Code → conversa nova, em **modo de planejamento**:

> Leia o CLAUDE.md e faça a tarefa F0-01 do docs/10. A pasta já tem a documentação e o commit 0001 existe na main: gere o projeto nesta mesma pasta sem sobrescrever esses arquivos. Mostre o plano antes de editar.

## 4. Rotina de cada tarefa
1. Conversa nova: *"Faça a tarefa F0-04 do docs/10"*.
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

## 5. Suas decisões e seu trabalho manual
| Quando | O quê |
|--------|-------|
| F0-01 | Ler as [decisões](decisoes.md) e mudar o que não concordar: depois do código, fica mais caro |
| F1-02 em diante | Montar os mapas no editor |
| **Antes de cada Escola (F3-09 a F3-13)** | Aprovar o que cada Forma faz, por Método, e quais servem de Ação Extra, a partir da proposta do Claude |
| **Antes da F2-01** | Recomendado: uma sessão de teste das regras na mesa (abaixo) |
| **Antes da F2-03** | Revisar Aspectos e Defeitos ([docs/12](12-aspectos-e-defeitos.md)) e escrever os Backgrounds |
| Fim da Fase 2 | Organizar o teste com 3 pessoas |
| **Antes da F3-06** | Definir os 4 companheiros prontos |
| **Antes da F3-07** | Definir o preço das montarias |
| **Antes da F3-08** | Definir o vilão, os 3 tenentes e os finais |
| Fase 4 | Ler todos os textos e aprovar cada região |
| F5-03, ou quando quiser | Trocar os assets provisórios ([docs/05](05-arte-e-audio.md#trocar-os-assets)) |
| F5-05 | Organizar o teste com 5 pessoas e decidir onde publicar |

**Sessão na mesa**: 3 personagens criados pelo [docs/06 §12](06-sistemas-de-jogo.md#12-protagonista-e-criação), 3 lutas num mapa quadriculado, uma com dois andares. O mestre **só aplica as regras**, sem interpretar: faz o papel do computador. Anote a duração, as Reações por rodada e quando alguém ficou sem boa opção. É o teste mais barato do maior risco do projeto.

## 6. Se algo der errado
| Problema | O que fazer |
|----------|-------------|
| O commit foi recusado | Leia a última linha vermelha: formato da mensagem ou lint. Peça ao Claude para corrigir |
| O CI falhou por rede | *Re-run failed jobs* |
| O jogo não abre | Copie o erro do terminal para o Claude, com o que você fez antes |
| Quero desfazer a tarefa | Não faça merge. Volte à `main` e apague a branch |
| A `main` quebrou depois do merge | Peça: *"crie uma branch fix que reverta a tarefa X"* |
| Conflito na PR | Não clique em *Update branch*. Peça ao Claude para fazer o rebase |
