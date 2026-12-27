# Frondes

Coloca cartões de folíolos em pares ao longo dos caules escolhidos (pairs) ou um cartão inteiro por caule esticado e curvado ao longo dele (spine), como uma folha de palmeira, samambaia ou grama.

## TL;DR

1. Arraste **Frondes** de **Nodes** para o **Grafo**.
2. Ligue a saída de **Galhos** à entrada `skeleton`.
3. Ligue a saída `foliage` a **Malha das folhas**.
4. Em **Propriedades**, comece por **Estilo**, **Pares** e **Tamanho**.
5. Veja o resultado no **Preview** e as mensagens em **Problemas**.

## Como usar

No arquivo `.askrgarden` e nas ferramentas do MCP este node se chama `fronds`. Uma ligação só une portas que levam o mesmo tipo de valor: veja [Como o grafo funciona](../building/graph.md).

| Porta | Sentido | Leva | O que faz |
| --- | --- | --- | --- |
| `skeleton` | entrada | `skeleton` | Caules que levam as frondes. |
| `foliage` | entrada (opcional) | `foliage` | Posições de folhas existentes para manter e combinar. |
| `foliage` | saída | `foliage` | Posições dos folíolos. |

## Principal {#main}

| Ajuste | Padrão | Faixa | O que faz |
| --- | --- | --- | --- |
| **Nascer em** `select` | `"newest_level"` | `newest_level`, `all`, `not_trunk`, `level_0`, `level_1`, `level_2`, `level_3`, `level_4` | Quais caules levam frondes. |
| **Estilo** `style` | `"pairs"` | `pairs`, `spine` | pairs = cartões de folíolos em pares; spine = um cartão inteiro por caule escolhido, esticado ao longo dele e curvado com ele (uma fronde de palmeira ou samambaia). |
| **Nó de origem** `source_node` | `""` | — | Usa só caules crescidos por este nó; vazio = qualquer um. |
| **Pares** `pairs` | `12` | `0 … 200` | Pares de folíolos por caule escolhido (0 = sem folíolos); só no estilo pairs. Aceita ± variação ou uma curva. |
| **Início** `range_start` | `0.08` | `0 … 0.99` | Onde os folíolos começam no caule (0 base, 1 ponta). |
| **Fim** `range_end` | `1` | `0.01 … 1` | Onde os folíolos terminam no caule (estilo pairs; spine sempre cobre o caule inteiro). |
| **Tamanho** `size` | `{"value": 0.5, "variance": 0.08}` | `0.005 … 10` | Estilo pairs: comprimento do folíolo (altura do cartão) em metros; estilo spine: múltiplo do comprimento do caule (1 = o cartão cobre o caule inteiro). Uma curva ao longo do caule dá a forma da fronde. Aceita ± variação ou uma curva. |
| **Ângulo** `angle` | `60` | `0 … 120` | Graus entre cada folíolo e a direção do caule. Aceita ± variação ou uma curva. |
| **Variação do ângulo** `angle_jitter` | `8` | `0 … 45` | Graus extras aleatórios por folíolo. |
| **Queda** `droop` | `0.25` | `0 … 1` | Curva cada folíolo em direção ao chão. |
| **Folíolo na ponta** `tip_leaf` | `false` | — | Adiciona um folíolo na ponta do caule continuando para frente. |
| **Variantes do atlas** `atlas_variants` | `[1.0]` | — | Peso de cada região do atlas (um número por região do material da folha). |

## Forma {#shape}

| Ajuste | Padrão | Faixa | O que faz |
| --- | --- | --- | --- |
| **Dobra** `fold` | `0` | `-2 … 2` | Levanta as duas metades da fronde em volta do caule, como um V: 1 fecha as duas. Uma curva vai da base à ponta. Só no estilo spine. Aceita ± variação ou uma curva. |
| **Giro** `roll` | `0` | `-8 … 8` | Gira a fronde em volta do caule, em meias voltas. Uma curva de 0 até um valor torce da base à ponta. Só no estilo spine. Aceita ± variação ou uma curva. |
| **Giro inteiro** `turn` | `0` | `-720 … 720` | Gira a fronde inteira em volta do caule, em graus. Só no estilo spine. Aceita ± variação ou uma curva. |
| **Largura** `width` | `1` | `0.01 … 10` | Fator na largura da fronde. Uma curva vai da base à ponta. Só no estilo spine. Aceita ± variação ou uma curva. |
| **Curvatura** `curl` | `0` | `-8 … 8` | Enrola as duas metades para a face de cima, em voltas. Uma curva vai do meio à borda. Só no estilo spine. Aceita ± variação ou uma curva. |
| **Peso** `hang` | `0` | `-40 … 40` | Puxa as duas metades para o chão conforme saem do caule; negativo levanta. Uma curva vai do meio à borda. Só no estilo spine. Aceita ± variação ou uma curva. |
| **Cobre desde** `cover_start` | `0` | `-1 … 1` | Onde a fronde começa no caule; abaixo de 0, antes dele. Só no estilo spine. |
| **Cobre até** `cover_end` | `1` | `0 … 1` | Onde a fronde termina no caule. Só no estilo spine. |
| **Espelhadas** `mirror` | `0` | `0 … 1` | Parte das frondes desenhadas espelhadas, para variar. Só no estilo spine. |

## Avançado {#advanced}

| Ajuste | Padrão | Faixa | O que faz |
| --- | --- | --- | --- |
| **Passos** `steps` | `19` | `1 … 60` | Pedaços retos do meio da fronde à borda que a curvatura e o peso viram. Só no estilo spine. |
| **Alcance** `reach` | `0` | `0 … 10` | Distância do meio em que a curvatura e o peso crescem, em comprimentos da fronde; 0 = metade da largura do cartão. Só no estilo spine. |
| **Só estes caules** `saved` | `[]` | — | Quais dos caules escolhidos levam uma fronde, contados de 0; vazio = todos. Só no estilo spine. |
| **Sorteios salvos** `saved_draws` | `[]` | — | Números sorteados pelo programa de onde veio o arquivo, usados quando a disposição é saved: o nome de um parâmetro, depois um número de 0 a 1 por linha salva, no lugar dos sorteios do próprio nó. |
| **Sortear de novo** `seed_offset` | `0` | `0 … 1000000` | Muda só o sorteio deste node; os outros nodes mantêm o resultado. |

## Relacionados

- [Folhas e forma da folha](../building/leaves.md)
- [Galhos](./branches.md)
- [Malha das folhas](./leaf-mesher.md)
- [Todos os nodes](./index.md)
