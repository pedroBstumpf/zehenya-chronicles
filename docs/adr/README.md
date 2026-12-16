# Registros de decisão (ADR)

Cada arquivo guarda uma decisão, o motivo e o que foi descartado. **Até a F0-01 fechar, podem ser editados livremente.** Depois, um ADR aceito não é reescrito: cria-se outro, e o antigo vira "Substituído por ADR-XXXX".

"Proposto" é recomendação do Claude à espera da sua aprovação. Na F0-01, os que você não mudar passam a "Aceito".

| ADR | Decisão | Origem | Status |
|-----|---------|--------|--------|
| [0001](0001-python-e-pygame-ce.md) | Python 3.13 e pygame-ce | Pedro: Python e Pygame. Claude: edição `ce` | Proposto |
| [0002](0002-camadas-com-dominio-puro.md) | Camadas com domínio puro | Claude, a partir do playbook | Proposto |
| [0003](0003-grade-dinamica-e-hexagonos.md) | Exploração livre, grade dinâmica no combate, hexágonos no mundo | Pedro | Aceito |
| [0004](0004-motor-de-tags.md) | Motor de tags dirigido por dados | Pedro: regras do VTT e 9 arquétipos. Claude: adaptações | Aceito |
| [0005](0005-conteudo-em-json-e-editor-proprio.md) | Conteúdo em JSON e editor de mapas próprio | Pedro: criar mapas como no VTT. Claude: formato e editor | Proposto |
| [0006](0006-saves-e-aleatoriedade.md) | Saves em JSON versionado e sorte com semente | Claude | Proposto |
| [0007](0007-um-jogador.md) | Multiplayer fora da v1.0.0 | Aprovado pelo Pedro | Aceito |
| [0008](0008-repositorio-e-ambiente.md) | Repositório público, Windows, Cursor e uv | Pedro: GitHub e Cursor. Claude: uv e hooks | Proposto |
| [0009](0009-personagens-como-tokens.md) | Personagens como tokens | Pedro | Proposto |
| [0010](0010-andares-sobrepostos.md) | Verticalidade por andares sobrepostos | Pedro: andares. Claude: paralaxe e linha do olho | Proposto |
| [0011](0011-desenho-pela-placa-de-video.md) | Desenho pela placa de vídeo, com CPU de reserva | Claude; a F0-03 decide | Proposto |
| [0012](0012-mapas-montados-e-fundidos.md) | Mapas montados no editor e fundidos ao abrir | Pedro: editor com assets. Claude: método misto | Aceito |
| [0013](0013-mundo-vivo-por-tags.md) | Mundo vivo por tags de costume | Pedro: costumes por tags. Claude: limites e relógio | Aceito na ideia |
| [0014](0014-reacao-com-teste-de-tempo.md) | Reação com teste de tempo | Pedro: Reação, conta do dano. Claude: números e modos | Aceito na ideia |
| [0015](0015-estoria-como-sistema.md) | O Estória é o sistema de regras | Pedro: o livro como referência. Claude: a divisão do papel do Narrador | Aceito |

## Modelo
```markdown
# ADR-XXXX — Título curto

- **Status**: Proposto | Aceito | Substituído por ADR-YYYY
- **Data**: AAAA-MM-DD

## Contexto
O problema, as restrições e os fatos, com a data em que foram verificados.

## Decisão
O que foi decidido, de forma verificável.

## Consequências
O que fica mais fácil, o que fica mais difícil e o que passa a ser obrigatório.

## Alternativas consideradas
- **Alternativa**: por que não.
```
