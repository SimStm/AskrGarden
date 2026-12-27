# Malha das folhas

Transforma as posições de folha em cartões (quads, quads cruzados ou um cartão próprio).

![Malha das folhas: efeito dos ajustes na árvore](/images/renders/leaf-shape.png)

## TL;DR

1. Arraste **Malha das folhas** de **Nodes** para o **Grafo**.
2. Ligue a saída de **Folhas** à entrada `foliage`.
3. Ligue a saída `mesh` a **Saída da árvore**.
4. Em **Propriedades**, comece por **Cartão**, **Dobra** e **Normais**.
5. Veja o resultado no **Preview** e as mensagens em **Problemas**.

## Como usar

No arquivo `.askrgarden` e nas ferramentas do MCP este node se chama `leaf_mesher`. Uma ligação só une portas que levam o mesmo tipo de valor: veja [Como o grafo funciona](../building/graph.md).

| Porta | Sentido | Leva | O que faz |
| --- | --- | --- | --- |
| `foliage` | entrada | `foliage` | Posições das folhas. |
| `material` | entrada (opcional) | `material` | Material das folhas. |
| `custom_card` | entrada (opcional) | `mesh` | Cartão opcional: x de lado, y para cima a partir da base, z normal; altura 1. |
| `mesh` | saída | `mesh` | Malha das folhas. |

## Principal {#main}

| Ajuste | Padrão | Faixa | O que faz |
| --- | --- | --- | --- |
| **Nome da malha** `mesh_name` | `"leaves"` | — | Nome da malha nos arquivos exportados. |
| **Cartão** `card` | `"quad"` | `quad`, `cross`, `custom` | quad = um plano; cross = dois planos cruzados; custom = a malha conectada. |
| **Pivô** `pivot` | `"base"` | `base`, `center` | Onde o cartão se prende: na base ou no centro. |
| **Normais** `normals` | `"crown"` | `flat`, `crown` | flat = normal do cartão; crown = misturada para fora da copa para sombreamento suave. |
| **Mistura da copa** `crown_amount` | `0.6` | `0 … 1` | Quanto as normais da copa substituem as do cartão. |
| **Colunas** `subdiv_x` | `1` | `1 … 8` | Quads na largura de cada cartão (cartões quad e cross; malhas custom ficam como são). Sobe para 2 se houver dobra e para 4 se houver concavidade. |
| **Linhas** `subdiv_y` | `1` | `1 … 8` | Quads no comprimento de cada cartão. Sobe para pelo menos 3 se houver curvatura, torção ou variação de forma. |
| **Dobra** `fold` | `0` | `-1 … 1` | Dobra em V ao longo da nervura central: as laterais sobem para a normal do cartão (cerca de 60 graus por lado em 1; negativo dobra ao contrário). Precisa de 2 colunas; 1 coluna vira 2. |
| **Curvatura** `curl` | `0` | `-1 … 1` | Curva o cartão no comprimento como um arco, ponta para a normal (até 90 graus em 1). As linhas sobem para pelo menos 3. |
| **Concavidade** `cup` | `0` | `-1 … 1` | Curva o cartão na largura como um arco suave (uma dobra mais redonda, até 120 graus no total). As colunas sobem para pelo menos 4. |
| **Torção** `twist` | `0` | `-1 … 1` | Torce o cartão em volta da nervura central da base à ponta (até 90 graus na ponta). As linhas sobem para pelo menos 3. |
| **Variação de forma** `shape_jitter` | `0` | `0 … 1` | Variação aleatória por folha de dobra, curvatura, concavidade e torção (com semente, então a malha é repetível). LODs menores usam menos subdivisões e os agrupamentos ficam planos. |
| **Curvar ao longo do caule** `bend_along_stem` | `false` | — | Curva cartões personalizados ao longo do caule em que crescem, da base à ponta (como uma fronde de palmeira). |

## LODs {#lod}

| Ajuste | Padrão | Faixa | O que faz |
| --- | --- | --- | --- |
| **Agrupar abaixo de** `cluster_below` | `0.15` | `0 … 1` | LODs com detalhe abaixo disso juntam as folhas em poucos cartões grandes. |

## Avançado {#advanced}

| Ajuste | Padrão | Faixa | O que faz |
| --- | --- | --- | --- |
| **Sortear de novo** `seed_offset` | `0` | `0 … 1000000` | Muda só o sorteio deste node; os outros nodes mantêm o resultado. |

## Relacionados

- [Folhas e forma da folha](../building/leaves.md)
- [LODs e dados de vento](../building/lods-and-wind.md)
- [Folhas](./leaves.md)
- [Saída da árvore](./tree-output.md)
- [Todos os nodes](./index.md)
