# ADR-0003 — Exploração livre, grade dinâmica no combate, hexágonos no mundo

- **Status**: Aceito (Pedro, 2026-12-16). Substitui a versão de 15/12, que não tinha grade nenhuma
- **Data**: 2026-12-16

## Contexto
A direção visual é de VTT, com cenários ilustrados e tokens. A revisão crítica apontou o combate sem grade como o plano mais difícil de ler e equilibrar. O Pedro pediu uma **grade dinâmica**: um token comum ocupa 4 espaços, e os ataques atingem áreas medidas em quadrados.

## Decisão
- **Exploração**: movimento livre, sem grade.
- **Combate**: aparece uma grade de quadrados de **75 cm**. O token humano ocupa **2 × 2**, ou 1,5 m.
- O tamanho da criatura define o espaço: 1 × 1, 2 × 2, 3 × 3 ou mais.
- Movimento, alcance e área são contados em quadrados.
- Ao começar, cada token se encaixa no espaço livre mais próximo. Ao terminar, volta a andar livre.
- Cada quadrado são 3 × 3 células da malha interna de 25 cm. Assim, paredes tortas viram quadrados bloqueados sem trabalho extra no editor.
- **Mapa-múndi**: hexágonos.

## Consequências
- Distâncias, alvos e áreas ficam exatos e fáceis de mostrar.
- Quadrados pequenos seguem bem o desenho do cenário e permitem criaturas de vários tamanhos.
- Uma criatura de 3 × 3 não passa num vão de 2. O `check_content.py` avisa.
- A IA escolhe entre quadrados, e os testes comparam números inteiros.

## Alternativas consideradas
- **Sem grade**: mais livre, mais difícil de ler e equilibrar.
- **Um token por quadrado de 1,5 m**: mais simples, mas o cenário ilustrado fica quadrado demais e tamanhos diferentes perdem a graça.
