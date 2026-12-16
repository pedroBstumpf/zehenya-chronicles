# Zehenya Chronicles

RPG tático por turnos, em grupo, num mundo semiaberto de fantasia em que pessoas, animais e caravanas têm vida própria. O visual é o de uma mesa virtual de RPG: cenários com cara de ilustração, em andares sobrepostos, tokens, exploração livre e uma grade que só aparece no combate. Feito em Python com Pygame, sem engine pronta. Personagens, inimigos e cenário são descritos por **tags**, e as regras nascem do encontro entre elas.

**Situação**: especificação pronta, código ainda não iniciado. Próxima tarefa: `F0-01` em [docs/12](docs/12-git-e-branches.md).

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
| [01 Produto](docs/01-produto.md) | O que é o jogo, o que entra na v1.0.0 e os números a atingir |
| [02 Arquitetura](docs/02-arquitetura.md) | Camadas, quem importa quem, como as peças conversam |
| [03 Código e qualidade](docs/03-codigo-e-qualidade.md) | Pastas, nomes, testes, definição de pronto |
| [04 Cenas e componentes](docs/04-cenas-e-componentes.md) | Telas, controles e catálogo de componentes reutilizáveis |
| [05 Arte e áudio](docs/05-arte-e-audio.md) | Cenários ilustrados, tokens, interface e produção de assets |
| [06 Sistemas de jogo](docs/06-sistemas-de-jogo.md) | As regras do Estória no jogo: rolagem, Aspectos, combate, evolução |
| [07 Dados e conteúdo](docs/07-dados-e-conteudo.md) | Formato dos arquivos JSON, dos mapas e dos saves |
| [08 Mundo e narrativa](docs/08-mundo-e-narrativa.md) | Mapa-múndi, viagem, eventos, missões e finais |
| [09 Segurança e operação](docs/09-seguranca-e-operacao.md) | Saves, dependências, empacotamento e release |
| [10 Roadmap](docs/10-roadmap.md) | Fases, marcos, riscos e medições |
| [11 Guia do dono](docs/11-guia-do-dono.md) | O que você faz, com o valor de cada campo |
| [12 Git e branches](docs/12-git-e-branches.md) | Fluxo e **plano de tarefas até a v1.0.0** |
| [14 Mapas, andares e visão](docs/14-mapas-andares-e-visao.md) | Paredes, andares, campo de visão, névoa e editor de mapas |
| [15 Mundo vivo e NPCs](docs/15-mundo-vivo-e-npcs.md) | Rotinas, costumes, estações, rotas de comércio e encontros |
| [16 Revisão crítica](docs/16-revisao-critica.md) | Incoerências, lacunas e correções propostas |
| [17 O Estória no jogo](docs/17-estoria-no-jogo.md) | Quem faz o papel do Narrador, o que difere do livro e o que falta decidir |
| [13 Configurações](docs/13-configuracoes.md) | Arquivos de configuração prontos para a F0-01 e a F0-02 |
| [ADRs](docs/adr/README.md) | Decisões, motivos e alternativas |

Regras para quem escreve código, pessoa ou IA: [AGENTS.md](AGENTS.md).

## Licença
Regras adaptadas de *Estória — Livro Básico de Regras*, de Pedro Bianchi.

Todos os direitos reservados, até decisão em contrário ([ADR-0008](docs/adr/0008-repositorio-e-ambiente.md)). Materiais de terceiros: [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md).
