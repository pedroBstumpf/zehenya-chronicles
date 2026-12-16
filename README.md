# Zehenya Chronicles

RPG tático por turnos, em grupo, num mundo semiaberto de fantasia em que pessoas, animais e caravanas têm vida própria. O visual é o de uma mesa virtual de RPG: cenários com cara de ilustração, em andares sobrepostos, tokens, exploração livre e uma grade que só aparece no combate. Feito em Python com Pygame, sem engine pronta. Personagens, inimigos e cenário são descritos por **tags**, e as regras nascem do encontro entre elas.

**Situação**: especificação pronta, código ainda não iniciado. Próxima tarefa: `F0-01` em [docs/10](docs/10-plano.md).

## Começar
Passo a passo completo para Windows e Cursor: [docs/11](docs/11-guia-do-dono.md).

Depois da tarefa F0-01:

```bash
uv sync                     # instala o Python do projeto e as dependências
uv run pre-commit install   # instala os hooks do Git
uv run zehenya              # abre o jogo
uv run pytest               # testes
```

## Documentação
| Doc | Responde |
|-----|----------|
| **O projeto** | |
| [01 Produto](docs/01-produto.md) | O que é o jogo, o que entra na v1.0.0, glossário e perguntas em aberto |
| [10 Plano](docs/10-plano.md) | As seis fases, as tarefas, o que cortar e os riscos |
| [11 Guia do dono](docs/11-guia-do-dono.md) | O que o Pedro faz, passo a passo |
| [Decisões](docs/decisoes.md) | Por que cada escolha foi feita, e o que foi descartado |
| **O jogo** | |
| [06 Regras](docs/06-sistemas-de-jogo.md) | O Estória no jogo: rolagem, personagem, evolução, itens, magia, morte |
| [09 Combate](docs/09-combate.md) | Turnos, grade, Reação, Limites, inimigos e chefes |
| [12 Aspectos e Defeitos](docs/12-aspectos-e-defeitos.md) | As listas. Viram dados na F2-03 |
| [16 O Estória sem Narrador](docs/16-estoria-sem-narrador.md) | O que o jogo define, o que é automático, o que o jogador escolhe |
| [08 Mundo e narrativa](docs/08-mundo-e-narrativa.md) | Mapa-múndi, viagem, missões, história e finais |
| [15 Mundo vivo](docs/15-mundo-vivo-e-npcs.md) | Rotinas, estações, comércio e encontros |
| **A construção** | |
| [02 Arquitetura](docs/02-arquitetura.md) | Camadas e como as peças conversam |
| [03 Código, Git e release](docs/03-codigo-git-e-release.md) | Pastas, testes, commits, segurança e lançamento |
| [04 Cenas e componentes](docs/04-cenas-e-componentes.md) | Telas, controles e catálogo de componentes |
| [05 Arte e áudio](docs/05-arte-e-audio.md) | Estilo, e **como trocar os assets provisórios** |
| [07 Dados](docs/07-dados-e-conteudo.md) | Formato dos JSON, dos mapas e dos saves |
| [14 Mapas e visão](docs/14-mapas-andares-e-visao.md) | Andares, paredes, névoa e editor |
| [13 Configurações](docs/13-configuracoes.md) | Temporário: a F0-02 apaga |

Regras para quem escreve código, pessoa ou IA: [AGENTS.md](AGENTS.md).

## Licença
Regras adaptadas de *Estória — Livro Básico de Regras*, de Pedro Bianchi.

Todos os direitos reservados, até decisão em contrário ([ADR-0008](docs/decisoes.md#adr-0008)). Materiais de terceiros: [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md).
