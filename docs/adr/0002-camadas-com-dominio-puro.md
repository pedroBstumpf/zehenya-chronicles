# ADR-0002 — Camadas com domínio puro

- **Status**: Proposto
- **Data**: 2026-12-15

## Contexto
Em jogos pequenos, regra, desenho e entrada costumam acabar na mesma classe. Isso impede testar o combate sem abrir a janela, simular balanceamento e reutilizar peças. O playbook já usa domínio puro com fronteiras conferidas por ferramenta.

## Decisão
- Camadas `app → scenes → presentation → (ui | content) → (engine | domain)`, descritas no `docs/02`.
- O domínio recebe **comandos** e devolve **novo estado e eventos**. A cena anima eventos e não calcula regra.
- Objetos do mapa por **composição de peças**.
- `import-linter` quebra o CI se uma fronteira for cruzada.

## Consequências
- Milhares de combates podem ser simulados em segundos para balancear.
- IA, testes, prévia e jogador usam os mesmos comandos.
- Há um pouco mais de código de ligação. Uma funcionalidade pequena toca 2 ou 3 camadas.

## Alternativas consideradas
- **ECS completo**: poderoso para milhares de entidades. Temos dezenas, e seria mais difícil de aprender.
- **Herança de `pygame.sprite.Sprite`**: rápida no começo, mas prende as regras ao Pygame.
