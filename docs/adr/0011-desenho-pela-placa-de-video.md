# ADR-0011 — Desenho pela placa de vídeo, com a CPU como reserva

- **Status**: Proposto; a F0-03 decide com medição no PC do Pedro
- **Data**: 2026-12-15

## Contexto
Imagens grandes, transparência, paralaxe e névoa custam caro quando o processador desenha cada pixel, que é o modo comum do Pygame. No experimento, três andares em 1920×1080 levaram 25,2 ms por quadro; o limite para 60 fps é 16,7 ms.

O pygame-ce também desenha pela placa de vídeo, com `Window`, `Renderer` e `Texture`. No teste de 15/12/2026, na versão 2.5.8 e com o desenhista por software, andares e névoa saíram corretos. Não havia placa de vídeo para medir o ganho. A documentação oficial avisa que o módulo `pygame._sdl2.video` é **experimental e vai mudar**.

## Decisão
- Todo desenho passa por **uma interface nossa**, `engine/canvas.py`: imagem, imagem multiplicada, forma, texto. Nenhuma outra parte chama o Pygame para desenhar.
- Primeira opção: placa de vídeo, com a versão do pygame-ce **fixada exatamente** no `pyproject.toml`.
- Reserva: CPU com resolução interna de 1280×720, que ficou em 15,2 ms com três andares.
- A F0-03 mede as duas no PC do Pedro, com a cena do experimento, e registra o resultado aqui.

**Critério**: 95% dos quadros em até 12 ms em 1080p, com 3 andares e 40 tokens. Se a placa de vídeo não atingir ou falhar, fica a CPU em 720p.

## Consequências
- Trocar o modo de desenho muda um arquivo, não o jogo.
- Atualizar o pygame-ce vira uma tarefa própria, com teste visual.
- Testes no CI usam o desenhista por software.

## Alternativas consideradas
- **Só CPU em 1080p**: não cumpre a meta com três andares.
- **moderngl com shaders**: mais rápido e estável, porém pede aprender OpenGL. É o plano seguinte, se o módulo experimental falhar e 720p não agradar.
- **Trocar de biblioteca** (arcade, pyglet, raylib): contraria a escolha do Pygame.
