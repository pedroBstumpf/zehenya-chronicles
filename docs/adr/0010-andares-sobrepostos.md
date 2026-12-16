# ADR-0010 — Verticalidade por andares sobrepostos

- **Status**: Proposto
- **Data**: 2026-12-15

## Contexto
O diferencial pedido pelo Pedro: cenários em imagens sobrepostas, por onde os personagens se movem e veem uns aos outros, com sensação de "em cima" e "em baixo". O VTT dele já empilha andares numa vista isométrica, com visão calculada só no andar em foco. Um experimento em pygame-ce testou a ideia vista de cima ([docs/14](../14-mapas-andares-e-visao.md)).

## Decisão
- Cada mapa tem de 1 a 3 andares, com 3 m entre eles.
- A **transparência da imagem** define por onde se vê e se cai.
- Vista de cima com **paralaxe**: andares de baixo menores, mais escuros e mais lentos.
- A visão atravessa andares pela **linha do olho**, igual nos dois sentidos.
- O andar de cima aparece translúcido para quem está embaixo.
- Cada andar tem as próprias paredes, zonas, objetos e memória da névoa.

## Consequências
- Pontes, varandas, poços e torres viram táticos sem física 3D.
- Um local pede de 2 a 3 andares montados e alinhados, e não um.
- O custo de desenho cresce com cada andar ([ADR-0011](0011-desenho-pela-placa-de-video.md)).
- Clique e desenho precisam da mesma conversão, porque andares têm escalas diferentes na tela.
- Altura contínua não existe: uma colina é uma zona `alto` ou um andar.

## Alternativas consideradas
- **Vista isométrica, como no VTT**: mostra bem a altura, mas gira e achata a ilustração, e o andar de cima esconde o de baixo.
- **Trocar de imagem ao subir**: o mais simples. Perde justamente ver um andar do outro.
- **3D com câmera de cima**: resolve tudo e muda o projeto inteiro.
