# Galhos

Cria caules filhos nos caules escolhidos: posição, ângulo, comprimento e raio podem variar ao longo do pai.

![Galhos: efeito dos ajustes na árvore](/images/renders/branch-angle.png)

## TL;DR

1. Arraste **Galhos** de **Nodes** para o **Grafo**.
2. Ligue a saída de **Tronco** à entrada `parent`.
3. Ligue a saída `skeleton` a **Regra do raio**.
4. Em **Propriedades**, comece por **Quantidade**, **Ângulo** e **Comprimento do pai**.
5. Veja o resultado no **Preview** e as mensagens em **Problemas**.

## Como usar

No arquivo `.askrgarden` e nas ferramentas do MCP este node se chama `branches`. Uma ligação só une portas que levam o mesmo tipo de valor: veja [Como o grafo funciona](../building/graph.md).

| Porta | Sentido | Leva | O que faz |
| --- | --- | --- | --- |
| `parent` | entrada | `skeleton` | Caules onde os galhos nascem. |
| `skeleton` | saída | `skeleton` | A entrada mais os caules novos. |

## Principal {#main}

| Ajuste | Padrão | Faixa | O que faz |
| --- | --- | --- | --- |
| **Nascer em** `select` | `"newest_level"` | `newest_level`, `all`, `not_trunk`, `level_0`, `level_1`, `level_2`, `level_3`, `level_4` | Quais caules recebem filhos (padrão: o nível mais novo). |
| **Nó de origem** `source_node` | `""` | — | Nasce só em caules criados por este nó; vazio = qualquer um. |
| **Disposição** `placement` | `"spiral"` | `spiral`, `alternate`, `opposite`, `whorled`, `random`, `saved` | spiral = ângulo áureo; alternate = alternado; opposite = pares; whorled = anéis; random = aleatório; saved = como no arquivo importado. |
| **Quantidade** `count` | `12` | `0 … 500` | Filhos por caule pai (usado quando a densidade é 0). Aceita ± variação ou uma curva. |
| **Densidade** `density` | `0` | `0 … 200` | Filhos por metro do pai; substitui a quantidade quando maior que 0. |
| **Por anel** `per_whorl` | `3` | `2 … 12` | Filhos por anel quando a disposição é whorled. |
| **Início** `range_start` | `0.3` | `0 … 1` | Onde os filhos começam no pai (0 base, 1 ponta). |
| **Fim** `range_end` | `0.95` | `0 … 1` | Onde os filhos terminam no pai. |
| **Variação da posição** `position_jitter` | `0.3` | `0 … 1` | Deslocamento aleatório de cada filho ao longo do pai. |
| **Ângulo** `angle` | `50` | `0 … 180` | Ângulo entre filho e pai, em graus. Aceita ± variação ou uma curva. |
| **Variação do giro** `roll_jitter` | `15` | `0 … 180` | Giro aleatório em volta do pai, em graus. |
| **Comprimento** `length` | `0` | `0 … 60` | Parte absoluta do comprimento do filho, em metros. Aceita ± variação ou uma curva. |
| **Comprimento do pai** `length_of_parent` | `0.4` | `0 … 3` | Parte do comprimento do filho como fração do comprimento do pai. Aceita ± variação ou uma curva. |
| **Menor perto da ponta** `limit_to_parent_rest` | `true` | — | Limita os filhos perto da ponta ao comprimento do pai que sobra acima deles. |
| **Proporção do raio** `radius_ratio` | `0.55` | `0 … 2` | Raio da base do filho como fração do raio do pai onde ele nasce. Aceita ± variação ou uma curva. |
| **Raio** `radius` | `0` | `0 … 4` | Parte fixa do raio da base do filho, em metros, somada à proporção. Aceita ± variação ou uma curva. |
| **Raio da ponta** `tip_radius_ratio` | `0.15` | `0 … 1` | Raio da ponta do filho como fração do raio da base. |
| **Perfil do raio** `radius_profile` | `[]` | — | Pontos [posição 0-1, multiplicador] que moldam o raio da base ao longo do caule; vazio = afina reto até o raio da ponta. |
| **Curvar para cima** `up_bend` | `15` | `-180 … 180` | Curvatura total em direção ao céu ao longo do filho, em graus. Aceita ± variação ou uma curva. |
| **Gravidade** `gravity` | `10` | `0 … 180` | Curvatura total em direção ao chão ao longo do filho, em graus. Aceita ± variação ou uma curva. |
| **Ondulação** `wobble` | `0.12` | `0 … 1` | Quanto os filhos ondulam para os lados. |
| **Frequência da ondulação** `wobble_frequency` | `0.8` | `0 … 10` | Ondas de ondulação por metro. |
| **Segmentos** `segments` | `8` | `1 … 100` | Pontos ao longo de cada filho. |
| **Raio mínimo** `min_radius` | `0` | `0 … 1` | Filhos mais finos que isso na base não são criados. |
| **Espaço em volta** `clearance` | `0` | `0 … 2` | Acima de 0, um galho que chega mais perto que isso de outro fica de fora: fica o mais velho, depois o mais grosso. 0 deixa os galhos se cruzarem. |
| **Bifurcar pontas** `split_tip` | `0` | `0 … 1` | Chance de um filho se bifurcar em dois caules curtos na ponta. |

## Forma {#shape}

| Ajuste | Padrão | Faixa | O que faz |
| --- | --- | --- | --- |
| **Raio da esfera** `ball_radius` | `0` | `0 … 3` | Acima de 0, os filhos param numa esfera em volta do pai em vez de ter comprimento próprio; fração do comprimento do pai. |
| **Posição da esfera** `ball_position` | `0.75` | `0 … 1` | Onde fica o centro da esfera no pai (0 base, 1 ponta). |
| **Preenchimento** `ball_fill` | `1` | `0.05 … 1.5` | Parte do caminho até a esfera que os filhos ocupam; deixe espaço para o que cresce neles. |

## Avançado {#advanced}

| Ajuste | Padrão | Faixa | O que faz |
| --- | --- | --- | --- |
| **Curtos não afinam** `stubby` | `0` | `0 … 10` | Acima de 0, caules curtos para o próprio raio perdem menos dele até a ponta; 1 = efeito completo. Precisa de um perfil do raio. |
| **Posições salvas** `saved` | `[]` | — | Pontos de encaixe guardados de um arquivo importado, usados quando a disposição é saved: pai, depois x, y, z em metros. |
| **Sorteios salvos** `saved_draws` | `[]` | — | Números sorteados pelo programa de onde veio o arquivo, usados quando a disposição é saved: o nome de um parâmetro, depois um número de 0 a 1 por linha salva, no lugar dos sorteios do próprio nó. |
| **Edições à mão** `edits` | `[]` | — | Galhos movidos, escondidos ou desenhados à mão na vista 3D, um por linha; as regras fazem o resto. |
| **Sortear de novo** `seed_offset` | `0` | `0 … 1000000` | Muda só o sorteio deste node; os outros nodes mantêm o resultado. |

## Relacionados

- [Tronco e galhos](../building/trunk-and-branches.md)
- [Editar galhos um a um](../building/hand-editing.md)
- [Tronco](./trunk.md)
- [Regra do raio](./radius-rule.md)
- [Todos os nodes](./index.md)
