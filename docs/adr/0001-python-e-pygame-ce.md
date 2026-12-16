# ADR-0001 — Python 3.13 e pygame-ce

- **Status**: Proposto
- **Data**: 2026-12-15

## Contexto
O GDD de outubro previa Godot 4. O brief de dezembro escolheu Python com Pygame, sem engine, para aprender construindo os sistemas. Há duas edições da biblioteca, usadas com o mesmo `import pygame`. No PyPI, em 15/12/2026:

| Pacote | Última versão | Data | Pacotes prontos para Windows |
|--------|---------------|------|------------------------------|
| `pygame` | 2.6.1 | 29/09/2024 | até Python 3.13 |
| `pygame-ce` | 2.5.8 | 09/08/2026 | Python 3.10 a 3.15 |

## Decisão
- **Python 3.13**, fixado no projeto.
- **`pygame-ce`**, a edição da comunidade, que segue recebendo versões. Nunca instalar as duas juntas: ocupam o mesmo nome de módulo.
- Dependências do jogo: só `pygame-ce`, `pydantic` e `numpy`. O numpy entrou pelo cálculo de visão: com 150 paredes, caiu de 80 ms para 2,1 ms por personagem no experimento do `docs/14`. Outra exige justificativa na PR.

## Consequências
- Os tutoriais de Pygame servem quase sempre. Em dúvida, vale a documentação da `ce`.
- O que o Godot daria pronto (editor, animação, interface) é construído por nós, só no necessário.
- Desempenho pede cuidado: ver o [ADR-0011](0011-desenho-pela-placa-de-video.md).

## Alternativas consideradas
- **Godot 4**: mais rápido para produzir e com editor. Não atende ao objetivo de aprender construindo com código.
- **`pygame` original**: funciona, mas sem versão nova há mais de dois anos.
- **Python 3.14**: também é compatível. A 3.13 é mais conservadora e foi a versão em que as configurações do `docs/13` foram testadas.
