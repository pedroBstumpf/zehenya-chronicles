# 05 — Arte e áudio

Cenários ilustrados com tokens, como numa mesa virtual de RPG. **Até a F5-03, todo asset é provisório, gerado por Python**; este documento diz como fazer o definitivo e como trocar um pelo outro.

## Trocar os assets
**Em uma frase**: ponha o arquivo novo em `assets/game/`, com o mesmo id do provisório, e abra o jogo. Nenhuma linha de código muda.

### Como funciona
O código e os dados pedem um **id**, como `portraits/forest_wolf`. Nunca um caminho, uma extensão ou um tamanho em pixels. O `AssetStore` procura nas camadas, em ordem:

```text
assets/game/portraits/forest_wolf.*          1º  arte definitiva
assets/placeholder/portraits/forest_wolf.*   2º  gerado por Python
quadriculado magenta, com aviso no log       3º  não existe
```
A ordem fica em `data/config/assets.json` (`"layers": ["game", "placeholder"]`). Acrescentar uma camada no começo troca o jogo inteiro de estilo, sem apagar nada.

### O que deixa a troca segura
| Regra | Por quê |
|-------|---------|
| O **tamanho na tela vem dos dados**, não da imagem: metros no mapa, unidades na interface | um retrato de 128 px e um de 1024 px ocupam o mesmo lugar |
| **Colisão, cobertura e tags ficam em `data/props/`** | trocar o desenho da pedra não muda o mapa |
| Muda a resolução; **não muda a proporção** | o `check_assets.py` recusa uma imagem achatada |
| Imagem parada e WebP animado são **o mesmo tipo** para o código | uma fogueira pode ganhar animação depois |
| Nenhuma regra lê cor ou pixel. Exceção: a abertura de um andar vem da transparência | ao trocar a ilustração de um andar, regrave o mapa no editor |
| Som segue igual: id, camadas, volume nos dados | música provisória também se troca |
| Cores e fontes da interface em `palette.json` e `fonts.json` | mudar o visual dos menus é mudar dados |

### Passo a passo
1. `uv run python tools/check_assets.py --missing` lista o que ainda é provisório, do mais visto ao menos visto, com id, proporção e tamanho sugerido.
2. Faça a imagem, em PNG ou WebP, e salve em `assets/game/<id>`.
3. `uv run python tools/check_assets.py --fix` converte para WebP (sem perda nas máscaras de `maps/`), pede origem, autor e licença para o `CREDITS.csv` e confere tudo, a proporção também.
4. Abra o jogo com `uv run zehenya --map <id> --watch-assets`: ele recarrega a imagem meio segundo depois de cada vez que você salva, e refaz os andares que a usam.
5. Não gostou? Apague o arquivo: o provisório volta.

### Os provisórios
`tools/make_placeholder.py` lê `data/` e gera **tudo o que falta**: texturas, objetos, retratos com iniciais e cor da família, ícones, bordas e sons curtos. O mesmo id dá sempre a mesma imagem. São legíveis, e não bonitos: bastam para jogar e testar. Nunca se retoca um provisório à mão; ou se muda o gerador, ou se faz o definitivo.

- **Como ele acha os ids**: todo texto de `data/` que começa por uma pasta de `assets/game/` (`ui/`, `portraits/`, `icons/`…) é um id de asset.
- **Desenho**: ids com receita própria no gerador (`ui/panel`) ganham um desenho pensado; os outros, um retângulo na cor do id, com as iniciais, no tamanho de "Dimensões".
- **Assets de mapa**: o tamanho sai dos dados, então o definitivo só precisa da mesma proporção.
  - Prop: peça com fundo transparente, no tamanho de `data/props/` (metros × 48 px).
  - Textura: 512 × 512 px, que se repete sem emenda.
  - Ilustração de andar: o tamanho do mapa, com grade de 1 m; acima do andar 0, só uma faixa.
  - Máscara de pincelada: um ponto a cada 4 px, um canal (R, G, B, A) por textura.
- Prop animado: o gerador o reconhece pelo nome (`campfire`, `torch`, `flag`) e faz um WebP animado de 8 quadros.
- Os provisórios são PNG, salvo os animados, e ficam no Git, para o jogo abrir direto de um clone. Rode o gerador depois de citar um id novo; ele também apaga o que `data/` não cita mais.

**A prova**: um teste abre o jogo só com `placeholder`, e outro com uma camada de imagens de tamanhos diferentes. Os dois percorrem a mesma jornada. Se um id, tamanho ou extensão escapar para o código, o teste quebra. Nasce na F0-04 com a tela de título e cresce com cada jornada do smoke.

**Ordem de troca na F5-03**: interface e título → retratos → kit da Floresta → demais kits → eventos e mapa-múndi.
## Direção
**Uma mesa de RPG que ganhou vida.** O mapa parece uma ilustração feita à mão, vista de cima: é montado no editor com texturas, pinceladas e assets desenhados no mesmo estilo. Os personagens são tokens. A interface é o grimório do cartógrafo: capa de couro, filetes de ouro, páginas de pergaminho.

**Três palavras**: artesanal, acolhedor, legível. A ameaça aparece aos poucos: cores mais frias, sombras mais longas, roxo nas bordas.

**Evitar**: foto, 3D renderizado, textura de ruído genérica, brilho de néon, vidro fosco.

## Cenários
- Vista **de cima**, ortográfica. Nenhuma fachada aparece; paredes são vistas pelo topo.
- Traço e pincelada visíveis. Contorno mais escuro nos obstáculos, para o jogador entender onde não passa.
- Luz do alto à esquerda; sombras suaves para baixo e à direita.
- Contraste **baixo no chão** e alto nos obstáculos: os tokens precisam se destacar.
- Nada de texto, personagem ou objeto que mude de estado dentro da pintura.

### Três jeitos de fazer um andar
| Jeito | Quando usar |
|-------|-------------|
| **Texturas + pincel + assets**, no editor | quase sempre: rápido, reutilizável, fácil de mudar |
| **Ilustração inteira** como fundo | lugares marcantes: bosque sagrado, cratera, final |
| **Os dois** | ilustração no fundo, assets por cima |

Os três convivem no mesmo mapa ([docs/14 §11](14-mapas-andares-e-visao.md#11-como-um-andar-é-montado)). O risco dos assets é parecer colagem. Evita-se com **um só estilo**: mesma luz, mesmo contorno, mesma escala (48 px por metro) e sombra suave aplicada pelo editor, não desenhada no asset.

### O que fica fixo e o que é vivo
| Fixo, fundido no andar | Objeto vivo |
|---------------------|----------------------|
| terreno, caminhos, rios | baús, barris, portas, alavancas |
| rochas, móveis, árvores comuns | tudo que queima, quebra ou se move |
| decoração que nunca muda | fogueira, água corrente, bandeira: animados |
| sombras fixas | copas e telhados, que somem ao entrar |

### Andares
Todos os andares de um mapa têm o **mesmo tamanho** e são alinhados. Onde nada foi pintado é abertura. O editor pode desenhar sozinho a borda da abertura: contorno escuro e um pouco de lateral, para parecer espessura.

## Dimensões
| Asset | Tamanho | Formato |
|-------|---------|---------|
| Textura de pincel | 512 × 512 px, repete sem emenda | WebP |
| Ilustração de andar, quando houver | até 4096 px de lado; típico 2880 × 1920 | WebP; com transparência acima do andar 0 |
| Asset animado | até 256 × 256 px, até 24 quadros | WebP animado |
| Objeto pequeno | 96 × 96 px | WebP com transparência |
| Objeto grande, árvore | 192 a 384 px | WebP com transparência |
| Retrato do token | 512 × 512 px, rosto no centro | WebP |
| Criatura enorme, token | 768 × 768 px | WebP |
| Ícone de tag ou item | 64 × 64 px | WebP com transparência |
| Ilustração de evento | 1280 × 720 px | WebP |
| Mapa-múndi | 3840 × 2160 px | WebP |

48 px = 1 metro ([docs/14](14-mapas-andares-e-visao.md)). O arquivo original, em alta resolução e com camadas, fica fora do repositório, numa pasta sua com backup.

## Tokens
Círculo com o retrato, borda e sombra. Nenhuma folha de animação é necessária.

| Parte | Significado |
|-------|-------------|
| Borda clara | aliado |
| Borda de lacre (vermelha) | inimigo |
| Borda de pergaminho | neutro |
| Anel de ouro | selecionado |
| Barra acima | o Limite mais perto de 0; some quando está tudo cheio |
| Ícones abaixo | estados, até 3 e um "+N" |
| Selo ▲ ▼ | está em outro andar |
| Retrato cinza e deitado | fora de ação; com um véu escuro, morto |

Aliado e inimigo também diferem pela **forma** da borda, lisa ou dentada, para não depender só da cor.

### Movimento dos tokens
Tudo por código, igual para todos:

| Momento | Animação |
|---------|----------|
| Andar | desliza, com leve balanço e som de passo |
| Golpe | investida curta até o alvo e volta |
| Disparo | recuo e efeito do projétil |
| Dano | tremor, clarão e número |
| Cura, magia | aura na cor da tag |
| Queda de andar | encolhe, some e reaparece embaixo |
| Cair | gira, perde a cor |

### Variedade com pouco trabalho
| Técnica | Ganho |
|---------|-------|
| Um retrato por personagem | Personagem novo custa uma imagem |
| Bordas trocáveis | Elite, chefe e corrompido sem nova arte |
| Matiz ajustado por código | Segunda variação de cada família de inimigos |
| Assets por bioma | Um conjunto serve a todos os mapas da região; girar, espelhar e mudar a cor multiplica |
| Efeitos por tag | Toda ação usa os mesmos |

Na criação, o jogador escolhe entre **12 retratos**, uma borda e uma cor.

## Interface: o grimório do cartógrafo
É o visual do seu VTT, descrito em `docs/regras/design-system.md` do DiceTag, com os mesmos valores.

**60/30/10**: couro escuro nas barras e painéis, pergaminho nas páginas de leitura e **ouro só no destaque**: ação principal, seleção e foco.

| Id | Cor | Uso |
|----|-----|-----|
| `leather_950` | `#1F140D` | fundo e névoa |
| `leather_900` | `#2B1C12` | painéis |
| `leather_800` | `#3A2618` | campos, elevação |
| `leather_700` | `#4E3422` | trilhos |
| `leather_600` | `#6B4A30` | bordas fortes |
| `gold_300` | `#E8C97A` | foco |
| `gold_400` | `#D9B25F` | destaque |
| `gold_500` | `#B8903F` | filetes |
| `gold_700` | `#8A6A2A` | ouro sobre pergaminho |
| `parchment_50` | `#F4EAD3` | página |
| `parchment_200` | `#E3D2AC` | página, sombra |
| `parchment_400` | `#C9B48E` | vinheta |
| `text` | `#FFFFFF` | texto sobre couro |
| `seal` | `#A33A2A` | inimigo, erro |
| `seal_light` | `#E07A5F` | ferimento e Limite |
| `moss` | `#7F9A62` | sucesso, cura |
| `ink` | `#5C7FA3` | informação, água |

Fonte única: `data/config/palette.json`. **A paleta vale para a interface.** Os cenários são livres, com um guia de cores por bioma.

**Fontes**: Cinzel (títulos), EB Garamond (nomes e leitura), Inter (interface) e JetBrains Mono (medidas). Vão em arquivo no jogo, com a licença registrada no `THIRD_PARTY_NOTICES.md`.

Painéis com cantos de 10 px, filete dourado e textura leve de couro. A interface nunca cobre o centro do mapa.

## Fluxo de um mapa
```mermaid
flowchart LR
  A[Planta no papel] --> B[Rascunho jogável<br/>texturas lisas e paredes]
  B --> C{Divertido?}
  C -->|não| B
  C -->|sim| D[Pincel e assets<br/>no editor]
  D --> E{Lugar marcante?}
  E -->|não| G[Jogar e revisar]
  E -->|sim| F[Exportar a planta<br/>e ilustrar o fundo]
  F --> G
  G --> H[Commit com origem]
```

1. **O jogo nunca espera pela arte.** O rascunho usa texturas lisas: chão, água, parede, abertura.
2. Assets com IA: gere **em lote, com a mesma referência de estilo**, e confira vista de cima, luz e fundo transparente.
3. Para um lugar marcante, o editor exporta a planta do andar, com paredes e escala, para guiar a ilustração.
4. Para trocar o provisório, veja [Trocar os assets](#trocar-os-assets).
5. Um mapa só está pronto depois de jogado.

### Kit de bioma
- 4 texturas de pincel;
- 25 assets fixos;
- 8 objetos vivos, dos quais 4 reagem a tags e 3 são animados;
- 1 ilustração de andar, para o lugar marcante;
- 3 coberturas (copas ou telhados);
- guia de cores com 8 amostras;
- 1 música, 1 som ambiente e 2 sons de passo.

**Noite e estações não pedem arte nova**: são camadas de cor e matiz sobre o mesmo mapa, com neve e folhas como pinceladas opcionais.

**O kit da Floresta vem primeiro e define o padrão dos outros.** Vale a pena aprovar o estilo antes de fazer o segundo.

## Pastas e nomes
```text
assets/
├── references/      # imagens aprovadas, não vão para o build
├── placeholder/     # gerados por Python, mesma estrutura de game/
├── game/
│   ├── textures/    # forest/grass.webp
│   ├── props/       # forest/barrel.webp, forest/campfire.webp (animado)
│   ├── maps/        # ilustrações de andar e máscaras de pincel
│   ├── portraits/   # hero_01.webp, forest_wolf.webp
│   ├── frames/      # ally.webp, elite.webp
│   ├── effects/
│   ├── icons/       # tag_fire.webp, item_rope.webp
│   ├── events/
│   ├── world/       # world_map.webp
│   └── ui/
├── audio/           # music/, ambience/, sfx/
├── fonts/
└── CREDITS.csv
```
Nomes em inglês, `snake_case`.

**`CREDITS.csv`**: `file,origin,author_or_tool,date,license,notes`. A coluna `origin` é `hand`, `ai`, `ai_edited` ou `third_party`. Lojas podem pedir essa informação na publicação.

**Não imite** o estilo de um artista vivo pelo nome, nem personagens ou mapas de outros jogos.

## O que o `check_assets.py` confere
Roda no job `qualidade` do CI.

- Todo id citado em `data/` existe em alguma camada.
- Formato (PNG ou WebP) e até 5 MB por arquivo.
- Retratos quadrados.
- Nome no padrão e linha no `CREDITS.csv`, para cada arquivo de `assets/game/`.
- Nenhum caminho ou extensão de asset dentro de `src/` e `data/`: só ids. A exceção é o `AssetStore`.
- Proporção igual à do provisório.
- Texturas com 512 × 512 px, sem emenda visível ao se repetirem.
- Ilustrações de andar do mesmo mapa com o mesmo tamanho e a proporção do mapa.
- Cada fonte do `fonts.json` existe em `assets/fonts/`.
- Animados só em WebP, com até 24 quadros e 256 px de lado; até 60 objetos vivos animados por mapa.
- Com `--missing`, a lista do que ainda é provisório, na ordem de troca da F5-03.
- Com `--fix`, o passo 3 de [Passo a passo](#passo-a-passo), antes de conferir.

## Áudio
Instrumentos medievais com a sensação de uma história moderna e acolhedora. *Kingdom Hearts* e *The Legend of Zelda* são referência de emoção, não de melodia.

- **Formato**: OGG. Música em loop de 60 a 120 s.
- **Música da v1.0.0**: título, 4 regiões, combate e chefe (7 faixas).
- **Ambiente**: por bioma, com dia e noite, e por **zona de som** no mapa: mais alto perto do centro, como no VTT.
- **Efeitos**: passos por terreno, um por família de tag e a interface. Com tokens, o som carrega boa parte do impacto: não deixe para o fim.
- Diálogo sem dublagem, com um som curto por personagem.
