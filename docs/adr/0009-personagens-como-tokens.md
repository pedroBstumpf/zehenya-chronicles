# ADR-0009 — Personagens como tokens

- **Status**: Proposto
- **Data**: 2026-12-15 (revisto no mesmo dia: antes previa sprites em camadas)

## Contexto
A primeira versão previa sprites de pixel art em camadas, com 44 desenhos por folha. O Pedro preferiu tokens, como num VTT, por facilidade de produção e liberdade de estilo.

## Decisão
- Personagem, criatura e objeto móvel são **tokens**: um retrato redondo, com borda, sombra e indicadores.
- Nenhuma animação quadro a quadro. Movimento, golpe, dano e queda são feitos por código.
- O mesmo retrato serve ao token, ao diálogo e à ficha.
- Variedade por borda, matiz e retrato. O protagonista escolhe entre 12 retratos.

## Consequências
- Um personagem novo custa **uma imagem**, e qualquer estilo de ilustração serve.
- O token não mostra direção nem arma. Regras não podem depender de "estar de costas".
- O impacto do combate depende de efeitos, som e tempo. Eles entram já na Fase 1.
- Os retratos precisam de um guia único: enquadramento, luz e fundo.

## Alternativas consideradas
- **Sprites em camadas**: mais vida na tela, muito mais produção.
- **Figuras recortadas vistas de cima**: mais imersivas, mas exigem desenhar cada uma nesse ângulo, difícil de manter com IA.
