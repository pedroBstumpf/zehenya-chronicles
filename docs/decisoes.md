# Decisões

Uma entrada por decisão técnica ou de design que custaria caro mudar: o que foi decidido, por quê e o que foi descartado. Até a F0-01 fechar, editam-se à vontade. Depois, **uma decisão não se reescreve**: cria-se outra, que diz qual substitui. No texto e nos commits, cite `ADR-0003`.

## ADR-0001
**Python 3.13 e pygame-ce** (Pedro · Claude: edição `ce`)

O brief pediu Python com Pygame, sem engine, para aprender construindo. O `pygame` original não tem versão desde 09/2024; o `pygame-ce` segue ativo (2.5.8 em 08/2026) e usa o mesmo `import pygame`. Dependências do jogo: só `pygame-ce`, `pydantic` e `numpy`, que levou a visão de 80 ms para 2,1 ms.

*Descartado*: Godot (não atende ao objetivo de aprender com código); Python 3.14 (menos conservador).

## ADR-0002
**Camadas com domínio puro** (Claude, do playbook)

O domínio recebe **comandos** e devolve **novo estado e eventos**; a cena só anima. Assim se testa e simula o combate sem abrir janela. O `import-linter` barra quem cruza a fronteira ([docs/02](02-arquitetura.md)).

*Descartado*: ECS completo (feito para milhares de entidades); herdar de `pygame.sprite.Sprite` (prende as regras ao Pygame).

## ADR-0003
**Exploração livre, grade no combate, hexágonos no mundo** (Pedro)

Quadrados de 75 cm, token comum em 2 × 2. Áreas e distâncias ficam exatas, e o tamanho das criaturas passa a importar. Cada quadrado são 3 × 3 células da malha interna, então parede torta funciona sem trabalho extra.

*Descartado*: Sem grade (difícil de ler e equilibrar); quadrado de 1,5 m por token (cenário quadrado demais).

## ADR-0004
**Motor de tags dirigido por dados** (Pedro · Claude: adaptações)

Uma só lista de tags para personagens, itens, terreno, clima e ações. Combinação = tag que chega + tag presente → efeito. Aspectos vêm de lista fechada, porque o computador não julga texto livre. Teto de 30 tags, cada uma com ao menos duas combinações.

*Descartado*: Aspectos escritos pelo jogador; somar quantos couberem (sempre valeria somar tudo).

## ADR-0005
**Conteúdo em JSON e editor próprio** (Pedro: mapas como no VTT · Claude: formato)

Modelos em pydantic, campo desconhecido é erro, tudo conferido no CI. O editor é uma cena do jogo: o que se vê é o que se joga.

*Descartado*: Exportar do VTT (faltam aberturas, zonas e ligações); Tiled (feito para tiles); YAML; SQLite.

## ADR-0006
**Saves versionados e sorte com semente** (Claude)

JSON com `format_version`, gravação segura e migrações nunca editadas. Compatível a partir da v0.2.0. Uma semente por finalidade (combate, eventos, mapas, mundo), guardada no save: bug se repete, e recarregar não muda a sorte.

*Descartado*: `pickle` (executa código de arquivo baixado); formato cifrado (trapaça não importa aqui).

## ADR-0007
**Um jogador na v1.0.0** (Pedro)

Rede dobra o custo de quase tudo. A porta fica aberta: comandos e eventos são objetos simples, e o domínio não conhece a tela.

*Descartado*: Cooperativo desde o início.

## ADR-0008
**Repositório público, Windows, uv** (Pedro: público e Cursor · Claude: uv e hooks)

Sem licença de uso: todos os direitos reservados. CI em Windows e Linux. Hooks em Python, que aceitam o BOM do PowerShell. Assets até 5 MB no Git comum. Spoilers podem ficar fora do repositório.

*Descartado*: pip + venv; hooks em Node, como no playbook.

## ADR-0009
**Personagens como tokens** (Pedro)

Um retrato redondo serve ao mapa, ao diálogo e à ficha. Movimento, golpe e queda por código. O token não mostra direção: nenhuma regra depende de "estar de costas".

*Descartado*: Sprites em camadas (44 desenhos por personagem); figuras vistas de cima.

## ADR-0010
**Verticalidade por andares sobrepostos** (Pedro · Claude: paralaxe e linha do olho)

De 1 a 3 andares, 3 m entre eles. A transparência da imagem diz por onde se vê e se cai. Regras no [docs/14](14-mapas-andares-e-visao.md).

*Descartado*: Vista isométrica (achata a ilustração); trocar de imagem ao subir (perde ver um andar do outro); 3D.

## ADR-0011
**Desenho pela placa de vídeo** (Claude · medido na F0-03)

Três andares em 1080p levaram 25,2 ms pela CPU; o limite é 16,7 ms. Todo desenho passa pelo `Renderer` do SDL, dentro de `engine/canvas.py`. Esse módulo do pygame-ce é experimental, por isso a versão é fixada. **Critério**: 95% dos quadros em até 12 ms, em 1080p, com 3 andares e 40 tokens. **Resultado**: 10,0 ms numa placa integrada ([docs/14 §8](14-mapas-andares-e-visao.md#8-medições-do-experimento)).

Sem placa de vídeo, o próprio SDL desenha pela CPU, com o mesmo código: 19,4 ms em 720p, abaixo de 60 fps. Aceito, porque quase todo PC com Windows tem uma placa que serve.

Montar imagens fora da tela não é um segundo caminho de desenho: a fusão dos andares ([ADR-0012](#adr-0012)) cola, gira e escala peças pela CPU, uma vez ao abrir o mapa, em `engine/floors.py`, e entrega ao `Canvas` uma imagem por andar.

*Descartado*: dois códigos de desenho, um para a placa e outro para a CPU (dobra os testes, e o da CPU guardava cópias de cada andar, 449 MB); moderngl com shaders (desnecessário).

## ADR-0012
**Mapas montados no editor e fundidos ao abrir** (Pedro · Claude: método misto)

Fundo, pinceladas e assets fixos viram uma imagem por andar ao abrir: 1.500 peças soltas custam 23 ms por quadro; fundidas, 1 ms. O arquivo guarda a receita, então trocar um asset atualiza todos os mapas.

*Descartado*: Só ilustrações (ritmo da pintura); só assets (chão pobre); guardar o andar fundido (envelhece).

## ADR-0013
**Mundo vivo por tags de costume** (Pedro · Claude: limites)

NPCs agem por regras em dados, calculadas uma vez por período. Longe, só hexágono e atividade; perto, o token anda. O relógio corre na exploração e no combate, e para em diálogo e menus ([docs/15](15-mundo-vivo-e-npcs.md)).

*Descartado*: Árvores de comportamento; modelo de linguagem; horário fixo; simular a cada quadro.

## ADR-0014
**Reação com teste de tempo** (Pedro · Claude: números e modos)

Todo alvo reage, e o turno do inimigo vira jogo. O teste muda só a **rolagem**, não o Poder. O domínio recebe o grau do acerto, nunca segundos. Modos normal, calmo e desligado. Nunca se salva com uma Reação pendente ([docs/09](09-combate.md#reação)).

*Descartado*: Dificuldade fixa do alvo (passiva); teste também no ataque (dobra as interrupções).

## ADR-0015
**O Estória é o sistema de regras** (Pedro)

O livro manda. O papel do Narrador se divide em dado, regra automática e escolha do jogador ([docs/16](16-estoria-sem-narrador.md)). Onde o Pedro decidiu diferente para o jogo, a diferença está registrada lá.

*Descartado*: Regras próprias; copiar sem adaptar; IA generativa como Narrador (imprevisível, cara, não se testa).

## ADR-0016
**Assets por id e por camadas** (Pedro: provisórios em Python, trocados depois · Claude: método)

O código e os dados pedem um **id**, nunca um arquivo, extensão ou tamanho em pixels. O `AssetStore` procura nas camadas, em ordem: `game`, depois `placeholder`. Trocar arte é soltar um arquivo ([docs/05](05-arte-e-audio.md#trocar-os-assets)).

*Descartado*: Caminho fixo no código (cada troca vira tarefa); sobrescrever o provisório (não dá para voltar nem saber o que falta).

## ADR-0017
**Editor: desfazer por fotos e borracha só de pincelada** (Pedro: borracha · Claude: método)

Cada edição gera um mapa novo, validado, e o histórico guarda até 50 fotos, com as máscaras pintadas. Desfazer é voltar uma foto ([docs/14 §6](14-mapas-andares-e-visao.md#6-o-editor-de-mapas)). A borracha só apaga pincelada: o fundo (`base`) cobre o andar inteiro, e a abertura vem de andar sem fundo ou de ilustração com transparência. Assim o andar 0 nunca fura por engano.

*Descartado*: Comandos com "desfazer" próprio (cada um pode errar a volta); máscara de buracos sobre o fundo (mais uma imagem por andar, e fura sem querer).

## ADR-0018
**Testes da CI só no Windows** (Pedro) · substitui a CI em Linux da ADR-0008

O jogo sai só para Windows, e toda falha da CI deve se repetir no PC do Pedro. A conferência de lint, tipos e dados (`qualidade`) continua no Linux, que não depende do sistema.

*Descartado*: Testes também no Linux (pegam erros de memória que o Windows esconde, como o do `Canvas.close` na F1-02, mas dão falhas que não se repetem no Windows).

## ADR-0019
**Aberturas calculadas ao abrir o mapa** (Pedro · Claude: método)

Onde um andar tem chão sai da transparência do andar fundido, numa grade de células de 25 cm, quando o mapa abre ([docs/14 §4](14-mapas-andares-e-visao.md#4-movimento)). O domínio recebe essa grade pronta e nunca abre imagens. O mapa não ganha arquivo; o F5 do editor vale para o mapa não gravado; trocar a arte muda as aberturas junto. O `check_content.py` funde os andares sem janela para conferir os mapas.

*Descartado*: máscara gravada pelo editor no Ctrl+S (fica velha quando a arte muda, até alguém gravar o mapa de novo).

## ADR-0020
**O estado de portas e objetos do mapa é uma flag** (Pedro: só abre com E ou clique · Claude: método)

Porta, baú e alavanca guardam o estado numa flag do `GameState`, `"<mapa>.<id>"`; a flag inverte o que o mapa diz ([docs/14 §2](14-mapas-andares-e-visao.md#portas-baús-e-alavancas)). Uma alavanca abre um portão porque os dois citam a mesma flag, e um diálogo pode fazer o mesmo com `set_flag`. Os diálogos leem o que aconteceu com `has_flag`, e o save guarda tudo junto com as outras flags. O caminho do clique não atravessa porta fechada: abrir é sempre um gesto do jogador.

*Descartado*: Estado próprio por objeto, com um tipo de condição novo para lê-lo (mais vocabulário, e a alavanca ainda precisaria apontar para a porta); porta que abre sozinha no caminho (o jogador deixa de pensar nas portas, que vão importar na furtividade).

## ADR-0021
**A magia vem das cinco Escolas** (Pedro · Claude: divisão das tarefas) · substitui os Aspectos com nome de Forma do docs/06 §14

Elementarística, Ilusão, Arcanismo, Conjuração e Taumaturgia são Aspectos; cada Nível ensina uma Forma de Grau igual ou menor, que entra no Grimório ([docs/06 §14](06-sistemas-de-jogo.md#14-magia)). Os outros Aspectos mágicos só somam nas Formas do seu tema. Três Métodos, En, Po e In. O Poder se escolhe **antes** de rolar, até a Escola + outro Aspecto mágico, e se paga mesmo na Falha: cada magia é uma aposta. Todas as Formas entram nos dados na F2-00; os efeitos, uma Escola por tarefa (F3-09 a F3-13), e as difíceis ficam para a v1.1.0.

*Descartado*: Poder escolhido depois de rolar (decisão de 16/12/2026: mais controle, sem perder Mana, mas sem a aposta); os quatro Métodos do livro (Assimilar repetia o En); as 71 Formas prontas na v1.0.0 (muitas tarefas, risco de magias rasas).

## ADR-0022
**Mãos e barra rápida no lugar da arma equipada** (Pedro · Claude: método)

Cada personagem tem duas mãos e seis espaços de uso rápido; a armadura e o amuleto continuam em uso ([docs/06 §7](06-sistemas-de-jogo.md#7-itens-e-equipamento)). Um item está em no máximo um lugar, e as regras de lugar ficam em `domain/hands.py`, as mesmas para a ficha e para a luta. Os ataques e o Bloquear saem da mão escolhida; Trocar a arma traz da barra; o resto da mochila fica fora da luta. A tela troca as abas Itens e Combate e o painel de Reação pela barra ([docs/04](04-cenas-e-componentes.md#tela-de-combate)). Saves antigos põem a arma e o escudo equipados nas mãos ao carregar, porque a migração não conhece os itens.

*Descartado*: uma arma equipada e o escudo na mão livre (não deixa escolher com que mão bloquear nem guardar uma arma de reserva à mão); a mochila inteira no combate (lista longa, e a troca de arma deixa de ser escolha).

## ADR-0023
**Reação só com os dados** (Pedro · Claude: a lista com teclas). Substitui o [ADR-0014](#adr-0014).

O jogador escolhe a Reação, e o resultado sai só da rolagem, como no livro e como para os inimigos. O painel lista as opções com a tecla de cada uma, o que se recebe em cada grau e a chance de sair ileso; teclas, setas e Enter ou clique escolhem ([docs/04](04-cenas-e-componentes.md#reação)). Sai o marcador, com os modos e a tecla F8. Nunca se salva com uma Reação pendente ([docs/09](09-combate.md#reação)).

*Descartado*: manter o teste de tempo desligado por padrão (código e opção que ninguém pediria); só as teclas, sem lista (esconde as opções de quem joga com o mouse).

