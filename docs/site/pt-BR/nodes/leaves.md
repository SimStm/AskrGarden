# Folhas

Coloca cartões de folha nos caules escolhidos.

![Folhas: efeito dos ajustes na árvore](/images/renders/leaves-count.png)

## TL;DR

1. Arraste **Folhas** de **Nodes** para o **Grafo**.
2. Ligue a saída de **Galhos** à entrada `skeleton`.
3. Ligue a saída `foliage` a **Malha das folhas**.
4. Em **Propriedades**, comece por **Quantidade**, **Tamanho** e **Início**.
5. Veja o resultado no **Preview** e as mensagens em **Problemas**.

## Como usar

No arquivo `.askrgarden` e nas ferramentas do MCP este node se chama `leaves`. Uma ligação só une portas que levam o mesmo tipo de valor: veja [Como o grafo funciona](../building/graph.md).

| Porta | Sentido | Leva | O que faz |
| --- | --- | --- | --- |
| `skeleton` | entrada | `skeleton` | Caules que levam folhas. |
| `parents` | entrada (opcional) | `foliage` | Folhas que levam estas folhas, quando a disposição é on_leaves. |
| `foliage` | saída | `foliage` | Posições das folhas. |

## Principal {#main}

| Ajuste | Padrão | Faixa | O que faz |
| --- | --- | --- | --- |
| **Nascer em** `select` | `"newest_level"` | `newest_level`, `all`, `not_trunk`, `level_0`, `level_1`, `level_2`, `level_3`, `level_4` | Quais caules levam folhas. |
| **Nó de origem** `source_node` | `""` | — | Usa só caules crescidos por este nó; vazio = qualquer um. |
| **Disposição** `placement` | `"random"` | `spiral`, `alternate`, `opposite`, `whorled`, `random`, `saved`, `on_leaves` | Como as folhas se espalham no caule; random usa uma sequência de baixa discrepância; saved = como no arquivo importado; on_leaves = nos encaixes de outras folhas. |
| **Quantidade** `count` | `10` | `0 … 500` | Folhas por caule (usado quando a densidade é 0). Aceita ± variação ou uma curva. |
| **Densidade** `density` | `0` | `0 … 500` | Folhas por metro de caule; substitui a quantidade quando maior que 0. |
| **Início** `range_start` | `0.2` | `0 … 1` | Onde as folhas começam no caule. |
| **Fim** `range_end` | `1` | `0 … 1` | Onde as folhas terminam no caule. |
| **Tamanho** `size` | `{"value": 0.35, "variance": 0.08}` | `0.005 … 10` | Altura do cartão, em metros. Aceita ± variação ou uma curva. |
| **Ângulo** `angle` | `55` | `0 … 180` | Ângulo entre a folha e o caule, em graus. Aceita ± variação ou uma curva. |
| **Orientação** `orientation` | `"face_up"` | `follow_stem`, `face_up`, `face_out`, `posed` | follow_stem mantém o caule no plano do cartão; face_up vira para o céu; face_out para fora do caule; posed começa em esquadro com o caule e aplica os valores de Pose. |
| **Variação da inclinação** `tilt` | `25` | `0 … 90` | Giro aleatório de cada cartão em torno do próprio eixo, em graus. |
| **Variantes do atlas** `atlas_variants` | `[1.0]` | — | Peso de cada região do atlas (um número por região do material da folha). |
| **Tufo na ponta** `tip_cluster` | `2` | `0 … 30` | Folhas extras na ponta de cada caule. |
| **Espaço entre folhas** `spacing` | `0` | `0 … 2` | Acima de 0, folhas mais próximas entre si que esta parte do tamanho são retiradas: menos cartões um dentro do outro, mesma copa. 0 mantém todas. |
| **Fora da casca** `clear_of_bark` | `false` | — | Folhas cujo meio fica dentro de outro galho ou do tronco ficam de fora. |

## Forma {#shape}

| Ajuste | Padrão | Faixa | O que faz |
| --- | --- | --- | --- |
| **Dobra** `fold` | `0` | `-3 … 3` | Curva o cartão na largura como um arco; 1 é um círculo completo por altura do cartão. Aceita ± variação ou uma curva. |
| **Curvatura** `curl` | `0` | `-3 … 3` | Curva o cartão no comprimento como um arco; 1 é um círculo completo. Aceita ± variação ou uma curva. |
| **Torção** `twist` | `0` | `-8 … 8` | Torce o cartão da base à ponta, em quartos de volta. Aceita ± variação ou uma curva. |
| **Largura do cartão** `card_width` | `1` | `0.01 … 10` | Fator na largura do cartão. Aceita ± variação ou uma curva. |
| **Comprimento do cartão** `card_length` | `1` | `0.01 … 10` | Fator no comprimento do cartão. Aceita ± variação ou uma curva. |

## Posição da folha {#pose}

| Ajuste | Padrão | Faixa | O que faz |
| --- | --- | --- | --- |
| **Virar para o céu** `to_sky` | `0` | `-2 … 2` | Quanto a face do cartão vira para o céu antes dos outros giros: 0 = nada, 1 = por completo. Usado quando a orientação é posed. Aceita ± variação ou uma curva. |
| **Dobrar para o céu** `sky_fold` | `0` | `-2 … 2` | Levanta cada lado do caule para o céu, como um galho dobrado em V. Usado quando a orientação é posed. Aceita ± variação ou uma curva. |
| **Encarar a ponta** `face` | `0` | `-720 … 720` | Gira o cartão em volta do próprio comprimento, espelhado nos dois lados do caule, em graus. Usado quando a orientação é posed. Aceita ± variação ou uma curva. |
| **Virar para o caule** `to_stem` | `0` | `-2 … 2` | Quanto a face do cartão vira para onde o caule aponta. Usado quando a orientação é posed. Aceita ± variação ou uma curva. |
| **Nivelar** `level` | `0` | `-2 … 2` | Rola o cartão em volta do próprio comprimento até ficar plano para o céu: 1 = por completo. Usado quando a orientação é posed. Aceita ± variação ou uma curva. |
| **Inclinação** `pitch` | `0` | `-720 … 720` | Levanta a ponta do cartão, em graus. Usado quando a orientação é posed. Aceita ± variação ou uma curva. |
| **Guinada** `yaw` | `0` | `-720 … 720` | Gira o cartão no próprio plano, para longe da ponta do caule, em graus. Usado quando a orientação é posed. Aceita ± variação ou uma curva. |
| **Rotação** `spin` | `0` | `-720 … 720` | Gira o cartão em volta do próprio comprimento no fim, espelhado nos dois lados, em graus. Usado quando a orientação é posed. Aceita ± variação ou uma curva. |
| **Afundar** `sink` | `0` | `-10 … 10` | Move o cartão para dentro do caule, em metros; negativo move para fora. Usado quando a orientação é posed. Aceita ± variação ou uma curva. |

## Avançado {#advanced}

| Ajuste | Padrão | Faixa | O que faz |
| --- | --- | --- | --- |
| **Encaixes** `anchors` | `[]` | — | Lugares da folha mãe onde estas folhas nascem (disposição on_leaves): x, y no cartão e a direção x, y. O cartão tem altura 1 e começa em y = 0. |
| **Posições salvas** `saved` | `[]` | — | Pontos de encaixe guardados de um arquivo importado, usados quando a disposição é saved: pai, depois x, y, z em metros. |
| **Sorteios salvos** `saved_draws` | `[]` | — | Números sorteados pelo programa de onde veio o arquivo, usados quando a disposição é saved: o nome de um parâmetro, depois um número de 0 a 1 por linha salva, no lugar dos sorteios do próprio nó. |
| **Sortear de novo** `seed_offset` | `0` | `0 … 1000000` | Muda só o sorteio deste node; os outros nodes mantêm o resultado. |

## Relacionados

- [Folhas e forma da folha](../building/leaves.md)
- [Estações](../building/seasons.md)
- [Galhos](./branches.md)
- [Malha das folhas](./leaf-mesher.md)
- [Todos os nodes](./index.md)
