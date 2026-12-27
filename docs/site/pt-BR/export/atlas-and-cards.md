# Atlas único e cartões de vegetação

Duas exportações opcionais, disponíveis na janela de exportação e na linha de comando. Elas se combinam: `--atlas --cards 3` grava a árvore unificada e os cartões. Ambas precisam de texturas; com `--no-textures` ficam de fora, com um aviso.

## TL;DR

1. Exporte com `--atlas` para juntar casca e folhas em um material e uma chamada de desenho.
2. Exporte com `--cards 3` para ter a planta desenhada em três planos cruzados, para grama e plantas distantes.
3. Deixe **Incluir texturas** ligado: as duas exportações precisam delas.
4. Só para os cartões, use `--cards-only`: ele gera só o LOD 0.

## Atlas único {#atlas}

**Para que serve:** um material e um draw call por árvore. As engines desenham uma malha com um material mais rápido do que a mesma malha com dois.

**O que acontece:** todos os materiais da árvore viram **um** material, `<name>_atlas`, com um conjunto de texturas (`<name>_Atlas_<slot>.png`), e as malhas de cada LOD viram uma malha só, com as UVs ajustadas. Todo formato o grava do jeito normal, e os dados de vento são copiados sem alteração.

| Antes | Depois |
| --- | --- |
| material da casca + material das folhas | um material `<name>_atlas` |
| 2 conjuntos de texturas | 1 conjunto de texturas, potência de dois, no máximo 4096 × 4096 |
| 2 partes de malha por LOD | 1 malha por LOD |

Como ele acomoda tudo:

- A **casca** (uma textura que se repete) recebe uma coluna de altura total, repetida para que a casca continue ladrilhando ao longo do caule com um sampler de repetição.
- Os **cartões de folha** são copiados em retângulos.
- Um material sem textura vira um pequeno trecho de 8 × 8 px da sua cor.
- Cada região tem 4 px de margem e a cor se espalha por baixo dos pixels transparentes.
- Os fatores dos materiais são multiplicados nos mapas; o material unificado é recortado se alguma origem for, e de dois lados se alguma origem for.

Limites:

- Mipmaps abaixo do nível 2, mais ou menos, misturam regiões vizinhas: é da natureza dos atlas.
- Quando os mapas não cabem em tamanho cheio, o empacotador reduz um pouco (com aviso abaixo de 90 %); se nada couber, a exportação volta para materiais separados, com um aviso.
- O impostor mantém os próprios atlas.

## Cartões de vegetação {#cards}

**Para que servem:** grama, plantas rasteiras, folhagem distante, texturas de detalhe de terreno e billboards simples. A planta é desenhada em alguns **planos cruzados** com cor, normal e recorte.

![Faixa de cor de 3 cartões (broadleaf_textured, quadros de 384 px)](/images/export/Card_BaseColor.png)

![Faixa de normais dos mesmos cartões (OpenGL, +Y para cima)](/images/export/Card_Normal.png)

| Planos | Forma | Uso |
| --- | --- | --- |
| 1 | um plano | uma textura de detalhe de terreno ou um billboard (só o quadro 0) |
| 2 | um X | o cartão clássico de grama ou arbusto |
| 3, 4 | uma estrela | mais redondo visto de qualquer lado |

A planta (LOD 0, respeitando texturas e alpha) é desenhada com o renderizador de impostor a partir de tantas direções quantos forem os planos, espalhadas por igual em 180°, com uma câmera nivelada e ortográfica; o chão (o vértice mais baixo) fica na borda inferior.

Arquivos:

| Arquivo | Conteúdo |
| --- | --- |
| `<name>_Card_BaseColor.png` | RGBA, sRGB: um quadro por plano, lado a lado, com vãos transparentes de 4 px |
| `<name>_Card_Normal.png` | as normais no espaço tangente de cada cartão, OpenGL (+Y para cima) |
| `<name>_Card.<ext>` | os planos em cada formato escolhido: 2 triângulos por plano, um material recortado, com dados de vento (oscilação de 0 no chão a 1 no topo) |

### Verso {#back}

Por padrão (`mirror`), quem olha por trás de um plano vê a imagem da frente espelhada, num material de dois lados. **Verso próprio** (`--card-back render`) desenha a planta pelo outro lado em cada plano:

| | `mirror` (padrão) | `render` |
| --- | --- | --- |
| Quadros no atlas | um por plano | dois por plano (quadros da frente, depois quadros do verso) |
| Triângulos por plano | 2 | 4 (um segundo quad com a ordem dos vértices invertida) |
| Material | dois lados | **um lado só**: deixe o back-face culling ligado |
| Tempo de desenho, largura do atlas | × 1 | × 2 |

### Limites {#limits}

- Um quadro guarda uma imagem do LOD 0, então a luz dentro da engine é a do cartão, não a da planta.
- Os quadros têm a largura do maior raio da planta, então uma planta alta e estreita ganha um quadro estreito.
- O mapa de normais de 8 bits de uma planta folhosa é ruidoso por natureza.
- **Só os cartões** (`--cards-only`) gera só o LOD 0 e não grava impostor.

## Solução de problemas

| O que você vê | Por quê | Solução |
| --- | --- | --- |
| O atlas ou os cartões não saíram | A exportação está sem texturas | Tire o `--no-textures` |
| A árvore continua com dois materiais | Os mapas não couberam em 4096 × 4096 | Use texturas menores; a exportação avisa quando isso acontece |
| As cores vazam de longe | Os mipmaps mais fundos misturam regiões do atlas | Exporte sem o atlas, ou limite os níveis de mip |
| O verso de um cartão parece espelhado | `mirror` mostra a imagem da frente por trás | Use `--card-back render` |

## Relacionados

- [A janela de exportação](dialog.md)
- [Impostores](../building/impostors.md)
- [Linha de comando](../reference/cli.md)
