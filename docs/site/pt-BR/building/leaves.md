# Folhas e forma da folha

As folhas são **cartões**: pequenos retângulos texturizados com uma folha recortada (ou um ramo de agulhas, um buquê de flores, uma fronde de palmeira) na textura. Dois nodes os criam, um para os lugares e um para os cartões.

## TL;DR

1. Adicione **Folhas** depois do último node **Galhos**, depois uma **Malha das folhas** ligada à **Saída da árvore**.
2. Ajuste **Quantidade** e **Tamanho** em **Folhas**, e **Início** para deixar nua a parte de dentro dos ramos.
3. Ligue um **Material PBR** com a imagem da folha, **Alpha** em `mask` e **Dois lados** ligado.
4. Aumente um pouco a **Dobra** e a **Curvatura**, para os cartões não parecerem papel.
5. Corte a parte vazia da imagem com **Contorno** em **Recorte e malha**.

## Como funciona {#how}

```text
(skeleton) ──► Leaves ──► Leaf mesher ──► Tree output
                              ▲
             PBR material ────┘   (leaf texture, alpha mask, two-sided)
```

- [Folhas](../nodes/leaves.md) decide **onde** os cartões ficam: em quais caules, quantos, de que tamanho, voltados para onde.
- [Malha das folhas](../nodes/leaf-mesher.md) decide **o que** cada cartão é: um plano ou dois cruzados, como as normais sombreiam e como ele é dobrado e enrolado.

## Colocando folhas {#placing}

| Campo | Chave | O que faz |
| --- | --- | --- |
| **Nascer em** | `select` | quais caules carregam folhas (padrão: o nível mais novo) |
| **Disposição** | `placement` | como nos galhos; `random` usa uma sequência de baixa discrepância, então mudar a quantidade não reembaralha as folhas que já estão lá |
| **Quantidade** / **Densidade** | `count`, `density` | folhas por caule, ou por metro de caule quando a densidade é maior que 0 |
| **Início** / **Fim** | `range_start`, `range_end` | a parte de cada caule que carrega folhas |
| **Tamanho** | `size` | altura do cartão, em metros (aceita variação) |
| **Ângulo** | `angle` | ângulo entre a folha e o caule, em graus |
| **Orientação** | `orientation` | `follow_stem` mantém o caule no plano do cartão; `face_up` vira os cartões para o céu; `face_out` para longe do caule |
| **Variação da inclinação** | `tilt` | giro aleatório de cada cartão em torno do próprio eixo, em graus |
| **Variantes do atlas** | `atlas_variants` | peso de cada região da textura da folha (um número por região) |
| **Tufo na ponta** | `tip_cluster` | folhas extras na ponta de cada caule |

### Quantidade {#count}

![Folhas por ramo: 4, 12 e 30](/images/renders/leaves-count.png)

### Tamanho {#size}

![Tamanho da folha 0,18 m, 0,34 m e 0,6 m](/images/renders/leaves-size.png)

## Cartões e normais {#cards}

| Campo | Chave | O que faz |
| --- | --- | --- |
| **Cartão** | `card` | `quad` = um plano; `cross` = dois planos cruzados (agulhas, grama); `custom` = a malha ligada à entrada opcional |
| **Pivô** | `pivot` | onde o cartão se prende: a base ou o centro |
| **Normais** | `normals` | `flat` = a normal do próprio cartão; `crown` = misturada em direção ao lado de fora da copa |
| **Mistura da copa** | `crown_amount` | quanto as normais da copa substituem as normais do cartão |
| **Agrupar abaixo de** | `cluster_below` | LODs com menos detalhe que isto juntam as folhas em alguns cartões maiores |

As **normais da copa** ajustam um elipsoide em volta da folhagem e curvam a normal de cada cartão para o lado de fora dele, então a copa é sombreada como um único volume suave em vez de muitos cartões planos. É o padrão.

Se um cartão mostra as duas faces é uma configuração do **material** (**Dois lados** no material PBR), não da malha.

## Forma da folha {#leaf-shape}

Cartões planos parecem papel vistos de lado. Os campos de **forma da folha** subdividem cada cartão `quad` ou `cross` e o curvam. Com todos em 0, o cartão continua um plano plano de 4 vértices, como antes.

![Plana, dobra 0,6, curvatura 0,7, concavidade 0,7, torção 0,7](/images/renders/leaf-shape.png)

| Campo | Chave | Faixa | O que faz |
| --- | --- | --- | --- |
| **Colunas** / **Linhas** | `subdiv_x`, `subdiv_y` | 1–8 | quads na largura e no comprimento de cada cartão; aumentados automaticamente quando uma forma precisa deles |
| **Dobra** | `fold` | −1 … 1 | dobra em V ao longo da nervura central; os lados sobem em direção à normal do cartão (cerca de 60° por lado em 1) |
| **Curvatura** | `curl` | −1 … 1 | curva o cartão ao longo do comprimento, com a ponta em direção à normal (até 90° em 1) |
| **Concavidade** | `cup` | −1 … 1 | curva o cartão na largura, uma dobra mais arredondada (até 120° no total em 1) |
| **Torção** | `twist` | −1 … 1 | torce o cartão em torno da nervura central, até 90° na ponta |
| **Variação de forma** | `shape_jitter` | 0 … 1 | variação aleatória de dobra, curvatura, concavidade e torção por folha, a partir da sequência aleatória do node |

O que vale saber:

- Cada forma adiciona triângulos: a dobra precisa de 2 colunas, a concavidade de 4, a curvatura, a torção e a variação de 3 linhas. LODs mais baixos usam menos linhas e colunas, e folhas juntadas em grupos ficam planas.
- Normais e tangentes seguem a superfície curvada, então a iluminação e os mapas de normais continuam corretos.
- Cartões `custom` nunca são deformados.
- O peso da vibração do vento vai de 0,5 na base da folha a 1 na ponta, então pontas enroladas se movem mais.

## A textura da folha {#texture}

Uma textura de folha normalmente é um **atlas**: várias folhas em uma imagem, cada uma em um retângulo. Defina os retângulos em **Regiões do atlas** do material da folha (o inspetor os desenha sobre a textura; **Dividir em grade** preenche uma grade) e a mistura em **Variantes do atlas** no node Folhas. Em cada região, a base da folha fica na borda de baixo.

O material da folha usa **Alpha** `mask` com **Limite do alpha** (0,5 por padrão) e **Dois lados** ligado. Mais em [Materiais e texturas](./materials#leaves).

## Recortar o cartão na folha {#cutout}

![O contorno de uma folha de carvalho no painel Recorte e malha](/images/editor/leaf-cutout.png)

Um retângulo em volta de uma folha é quase todo vazio, e a placa de vídeo paga pela parte vazia. Um recorte é uma malha justa na imagem. No ambiente **Materiais**, abra **Recorte e malha**:

- **Contorno** acha o recorte na imagem, com o número de cantos que você escolher;
- **Pontos**: arraste, dois cliques para criar, `Del` para apagar;
- **Dividir** põe pontos na nervura central, onde a folha dobra e curva;
- **Alinhar** diz onde a folha se prende (verde) e para onde ela aponta (amarelo), para imagens desenhadas inclinadas;
- **Cartão inteiro** volta ao retângulo.

Mais cantos dão menos espaço vazio e mais triângulos: uma folha com 8 cantos e uma dobra tem 8 triângulos em vez de 2. O painel mostra quanto da malha é folha. Cada região do atlas tem seu próprio recorte. LODs distantes usam o contorno sem os pontos de dentro.

## Folhas que entram umas nas outras {#room}

Dois campos do node **Folhas**, desligados no começo, tiram folhas que caem no lugar errado:

- **Espaço entre folhas**: quão perto duas folhas podem ficar, em tamanhos de folha. 0,5 pode tirar mais da metade de uma copa densa.
- **Fora da casca**: nenhuma folha dentro de outro galho.

## Folhas em malhas próprias, frutos {#custom}

Ligue um node [Malha importada](../nodes/mesh-input.md) (GLB, glTF, OBJ ou FBX) à entrada opcional de malha da Malha das folhas e defina **Cartão** como `custom`: cada posição de folha recebe então uma cópia dessa malha. Use para grupos de folhas feitos à mão, frutos ou flores.

## Solução de problemas

| O que você vê | Por quê | Solução |
| --- | --- | --- |
| As folhas são retângulos cheios | O material está em `opaque`, ou a imagem não tem alpha | Ponha **Alpha** em `mask` e use uma imagem de fundo transparente |
| As folhas somem vistas de um lado | **Dois lados** está desligado | Ligue no material PBR |
| A copa parece feita de cartões lisos | **Normais** está em `flat` | Use `crown`, o padrão, e aumente a **Mistura da copa** |
| Há triângulos demais | Um cartão por folha, ou **Dobra** e **Curvatura** altas em muitos cartões | Desenhe um raminho em cada cartão e diminua a **Quantidade** |
| A forma da folha não faz nada | Cartões `custom` nunca são deformados | Modele a própria malha, ou use `quad` ou `cross` |

## Relacionados

- [Folhas](../nodes/leaves.md)
- [Malha das folhas](../nodes/leaf-mesher.md)
- [Materiais e texturas](materials.md)
- [Estações](seasons.md)
