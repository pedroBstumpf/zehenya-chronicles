# ADR-0013 — Mundo vivo por tags de costume

- **Status**: Aceito na ideia (Pedro, 2026-12-16); limites e números, Proposto
- **Data**: 2026-12-16

## Contexto
O Pedro quer um lado de simulador: moradores com rotina, animais e criaturas que viajam, rotas de comércio e eventos que surgem porque os personagens vivem. Quer que isso venha de **tags específicas de NPCs**, e não de uma IA. No mesmo pedido, quer um projeto mais curto.

## Decisão
- **Costumes** são tags só de NPCs. Cada um é uma lista de regras em dados: prioridade, condição e atividade.
- **Dez atividades** no código. O resto é combinação.
- O mundo é calculado **uma vez por período**, e não a cada quadro.
- Longe do jogador, só hexágono e atividade. Perto, o token anda.
- Encontros entre grupos usam uma tabela de até 12 regras.
- O relógio passa a correr durante a exploração, 1 período a cada 4 minutos, e também no combate. Para em diálogos e menus (Pedro, 2026-12-16).
- Estações de 10 dias, para caberem todas numa partida.

## Consequências
- Um morador novo é uma linha de dados com tags.
- Eventos escritos à mão caem de 40 para 16.
- O jogo inteiro pode ser simulado sem tela, para achar mundos que desandam.
- Lojas fecham à noite. Por isso existe a ação Esperar.
- O jogador vai ver coincidências estranhas. O limite de memória e de atividades mantém isso compreensível.

## Alternativas consideradas
- **Árvores de comportamento ou planejamento por objetivos**: mais espertos, mais difíceis de escrever e depurar.
- **Modelo de linguagem controlando NPCs**: imprevisível, com custo e internet. Descartado pelo próprio Pedro.
- **Horário fixo por NPC**: simples, mas repetitivo e sem reagir a estação ou perigo.
- **Simular tudo a cada quadro**: caro, e ninguém veria.
