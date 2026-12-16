# ADR-0012 — Mapas montados no editor e fundidos ao abrir

- **Status**: Aceito (Pedro, 2026-12-15)
- **Data**: 2026-12-15

## Contexto
O Pedro perguntou se os mapas devem ser imagens prontas sobrepostas, um conjunto de assets (PNG, GIF) ou texturas pintadas com pincel, e se um editor dentro do jogo pode servir a ele e aos jogadores.

O que pesa no Pygame **não é a origem** do mapa, e sim quanto se desenha a cada quadro. Medições de 15/12/2026, em 1080p, pela CPU: 1.500 assets soltos custam 23 ms por quadro; os mesmos, fundidos numa imagem, 1 ms. Fundir leva 66 ms, uma vez.

| Método | Vantagens | Desvantagens |
|--------|-----------|--------------|
| **Ilustração inteira** | O visual mais bonito e único | Lenta de fazer; qualquer mudança refaz a pintura; paredes marcadas à mão; arquivos maiores; poucos jogadores saberiam fazer |
| **Assets soltos** | Rápido, reutilizável; traz colisão e tags; fácil para jogadores; aceita animação | Repetição; pode parecer colagem; chão liso sem outra técnica; pesado se não for fundido |
| **Pincel de texturas** | Chão orgânico, transições suaves, arquivo mínimo | Só faz superfícies; precisa de texturas sem emenda; mais código no editor |

## Decisão
- **Os três juntos**, em camadas: fundo, pinceladas, assets fixos, objetos vivos.
- As camadas fixas são **fundidas numa imagem por andar** ao abrir o mapa. O arquivo guarda a receita, não o resultado.
- Montagem no editor como padrão. Ilustração inteira só em lugares marcantes, cerca de 4.
- Animados em **WebP animado**. GIF é aceito na importação.
- Mapas de jogadores usam o mesmo formato e chegam na `v1.1.0`.

## Consequências
- O desempenho não depende de quantas peças fixas o mapa tem.
- Trocar uma textura ou asset atualiza todos os mapas que o usam.
- Os pincéis entram na própria tarefa do editor (F1-02).
- A produção muda de "pintar 22 andares" para "produzir 4 kits e montar 22 andares".
- O que muda durante o jogo precisa ser objeto vivo.

## Alternativas consideradas
- **Só ilustrações**: prende o ritmo do jogo ao da pintura.
- **Só assets**: funciona, com chão pobre.
- **Guardar o andar já fundido**: abre um pouco mais rápido, mas ocupa espaço e envelhece quando um asset muda.
- **Mapas de jogadores já na v1.0.0**: atrasa o lançamento para um público que ainda não existe.
