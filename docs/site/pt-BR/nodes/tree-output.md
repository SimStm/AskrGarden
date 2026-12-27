# Saída da árvore

O que é gerado e exportado: as malhas, a cadeia de LODs, os dados de vento e o impostor. Um grafo tem só um.

![Saída da árvore: efeito dos ajustes na árvore](/images/renders/lods.png)

## TL;DR

1. Arraste **Saída da árvore** de **Nodes** para o **Grafo**.
2. Ligue a saída de **Malha da casca** à entrada `meshes`.
3. Em **Propriedades**, comece por **LODs**, **Dados de vento** e **Impostor**.
4. Veja o resultado no **Preview** e as mensagens em **Problemas**.

## Como usar

No arquivo `.askrgarden` e nas ferramentas do MCP este node se chama `tree_output`. Uma ligação só une portas que levam o mesmo tipo de valor: veja [Como o grafo funciona](../building/graph.md).

| Porta | Sentido | Leva | O que faz |
| --- | --- | --- | --- |
| `meshes` | entrada (aceita várias ligações) | `mesh` | Malhas da árvore. |

## Principal {#main}

| Ajuste | Padrão | Faixa | O que faz |
| --- | --- | --- | --- |
| **Nome** `name` | `"tree"` | — | Nome base dos arquivos e malhas exportados. |
| **Espécie** `species` | `""` | — | Etiqueta livre gravada nos metadados de exportação (para ferramentas de espalhamento). |
| **Estação** `season` | `"none"` | `none`, `spring`, `summer`, `autumn`, `winter` | Estação em que a árvore é gerada e exportada. Cada material de folha diz como fica nela. |

## LODs {#lod}

| Ajuste | Padrão | Faixa | O que faz |
| --- | --- | --- | --- |
| **LODs** `lods` | `[1.0, 0.5, 0.2]` | — | Fração de detalhe de cada LOD, de 1,0 (tudo) para baixo. |
| **Tamanhos de troca** `lod_screen_sizes` | `[]` | — | Fração da altura da tela onde cada LOD termina (vazio = sugerido). |

## Engine {#engine}

| Ajuste | Padrão | Faixa | O que faz |
| --- | --- | --- | --- |
| **Dados de vento** `wind_data` | `true` | — | Grava dados de vento na cor de vértice e em UV2/UV3 (layout treegen_wind_v1). |
| **Juntar por material** `merge_by_material` | `true` | — | Uma parte de malha por material em cada LOD. |
| **Folhas como instâncias** `leaf_instances` | `false` | — | Os arquivos GLB, glTF e USD guardam cada forma de folha uma vez, com a lista de lugares onde ela aparece, em vez de todas as folhas em triângulos. Para folhas com muitos triângulos, em engines que desenham instâncias. O programa que abre o arquivo precisa conhecer a extensão EXT_mesh_gpu_instancing (glTF) ou o PointInstancer (USD). |
| **Malhas de sombra** `shadow_proxy` | `false` | — | Grava também uma malha de sombra mais barata por LOD. |
| **Cápsulas de colisão** `collision` | `true` | — | Grava cápsulas do tronco e dos galhos principais nos metadados de exportação. |
| **Cápsulas salvas** `collision_saved` | `[]` | — | Cápsulas gravadas no lugar das medidas, uma linha cada: x, y, z das duas pontas e o raio, em metros. Um arquivo importado preenche. Vazio = medidas do tronco e dos galhos. |

## Como a árvore responde ao vento {#wind}

| Ajuste | Padrão | Faixa | O que faz |
| --- | --- | --- | --- |
| **Árvore inteira: distância** `wind_sway` | `3` | `0 … 30` | Quanto o topo da árvore se inclina no vento máximo, em graus. |
| **Árvore inteira: frequência** `wind_sway_speed` | `0.25` | `0.02 … 3` | Balanços da árvore inteira por segundo. Árvores altas balançam devagar, plantas pequenas depressa. |
| **Galhos: distância** `wind_branch` | `12` | `0 … 60` | Quanto a ponta de um galho dobra em torno da base no vento máximo, em graus. |
| **Galhos: frequência** `wind_branch_speed` | `0.6` | `0.02 … 5` | Balanços de um galho por segundo; níveis mais finos vão um pouco mais rápido. |
| **Galhos: independência** `wind_independence` | `0.35` | `0 … 1` | 0 = todos os galhos dobram na direção do vento; 1 = cada um vai para um lado. |
| **Folhas: tremor** `wind_flutter` | `0.03` | `0 … 0.3` | Quanto a borda das folhas sobe e desce no vento máximo, em metros. |
| **Folhas: frequência** `wind_flutter_speed` | `2.5` | `0.1 … 12` | Movimentos das folhas por segundo. |
| **Folhas: giro** `wind_twist` | `0` | `0 … 0.3` | Quanto a borda das folhas balança para os lados, no próprio plano da folha, em metros. |

## Impostor {#impostor}

| Ajuste | Padrão | Faixa | O que faz |
| --- | --- | --- | --- |
| **Impostor** `impostor` | — | — | Impostor octaédrico: a árvore fotografada de muitas direções num único atlas, desenhada de longe como um só cartão que escolhe e mistura as vistas mais próximas. Troca milhares de triângulos por poucos. Cada campo abaixo tem a sua explicação. |

Campos de **Impostor**:

| Ajuste | Padrão | Faixa | O que faz |
| --- | --- | --- | --- |
| **Exportar o impostor** `enabled` | `false` | — | Inclui o impostor como último LOD em toda exportação (atlas, e o cartão em GLB/glTF). O preview consegue gerar e mostrar o impostor mesmo com isto desligado. |
| **Vistas por lado** `grid` | `8` | `6`, `8`, `12`, `16` | A árvore é fotografada de grid x grid direções: 8 = 64 vistas. Mais vistas = troca mais suave quando a câmera se move e folhas que quebram menos; o atlas cresce junto. 16 com 256 px fica melhor que 8 com 512 px, na mesma memória. 12 não tem cópias menores para a distância (mip maps), então pode cintilar. |
| **Direções cobertas** `layout` | `"hemi"` | `hemi`, `full` | hemi: só do horizonte para cima, o certo para tudo que fica no chão (todas as vistas são úteis). full: a esfera inteira, também por baixo, para objetos vistos de qualquer lado (metade das vistas olha de baixo). |
| **Pixels por vista** `frame_px` | `256` | `128`, `256`, `384`, `512`, `1024` | Lado de cada vista no atlas. O atlas tem grid x este valor: 8 x 256 = 2048 px. 512 fica bem mais nítido de perto, mas leva cerca de quatro vezes mais tempo para gerar e quatro vezes a memória. |
| **Tamanho do normal + profundidade** `normal_scale` | `0.5` | `0.25`, `0.5`, `1` | Tamanho do atlas de normal e profundidade em relação ao de cor: 0.5 = metade do lado (um quarto da memória). A luz e a paralaxe vêm dele; 1 fica mais nítido. |
| **Faixas do cartão** `strips` | `8` | `1`, `2`, `4`, `8` | O cartão é cortado nesse número de faixas horizontais, cada uma com a largura da árvore naquela altura, para a engine desenhar menos pixels vazios. 8 faixas = 16 triângulos; 1 = um quadrado simples de 2 triângulos. |
| **LOD fotografado** `source_lod` | `0` | `0 … 8` | Qual LOD da árvore é desenhado nas vistas. 0 = o mais detalhado. |
| **Atlas de máscara** `extra_maps` | `false` | — | Grava também um atlas de máscara (R oclusão, G rugosidade, B translucência) para shaders de engine que usam. |

## Ossos {#bones}

| Ajuste | Padrão | Faixa | O que faz |
| --- | --- | --- | --- |
| **Exportar ossos** `bones` | `false` | — | Exporta também um esqueleto e o peso de cada vértice (GLB, glTF e FBX), para engines que movem a árvore com física ou animação. O shader de vento não precisa disto. |
| **Até o nível** `bone_levels` | `1` | `0 … 4` | Último nível de galhos com ossos próprios: 0 = só o tronco. O resto acompanha o lugar onde nasce. |
| **Ossos por galho** `bones_per_stem` | `3` | `1 … 12` | Ossos no caule mais comprido; os mais curtos recebem menos. |
| **No máximo** `bones_max` | `64` | `2 … 256` | Ossos na árvore inteira; os galhos maiores recebem primeiro. |

## Avançado {#advanced}

| Ajuste | Padrão | Faixa | O que faz |
| --- | --- | --- | --- |
| **Sortear de novo** `seed_offset` | `0` | `0 … 1000000` | Muda só o sorteio deste node; os outros nodes mantêm o resultado. |

## Relacionados

- [LODs e dados de vento](../building/lods-and-wind.md)
- [Impostores](../building/impostors.md)
- [Formatos comparados](../export/index.md)
- [Malha da casca](./bark-mesher.md)
- [Todos os nodes](./index.md)
