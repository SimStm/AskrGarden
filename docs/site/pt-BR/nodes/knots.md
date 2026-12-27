# Nós

Adiciona protuberâncias e nós aos caules escolhidos.

## TL;DR

1. Arraste **Nós** de **Nodes** para o **Grafo**.
2. Ligue a saída de **Tronco** à entrada `skeleton`.
3. Ligue a saída `mesh` a **Saída da árvore**.
4. Em **Propriedades**, comece por **Caules**, **Quantidade** e **Tamanho**.
5. Veja o resultado no **Preview** e as mensagens em **Problemas**.

## Como usar

No arquivo `.askrgarden` e nas ferramentas do MCP este node se chama `knots`. Uma ligação só une portas que levam o mesmo tipo de valor: veja [Como o grafo funciona](../building/graph.md).

| Porta | Sentido | Leva | O que faz |
| --- | --- | --- | --- |
| `skeleton` | entrada | `skeleton` | Caules que levam os nós. |
| `material` | entrada (opcional) | `material` | Material da casca. |
| `mesh` | saída | `mesh` | Malha dos nós. |

## Principal {#main}

| Ajuste | Padrão | Faixa | O que faz |
| --- | --- | --- | --- |
| **Caules** `select` | `"level_0"` | `newest_level`, `all`, `not_trunk`, `level_0`, `level_1`, `level_2`, `level_3`, `level_4` | Quais caules levam nós. |
| **Quantidade** `count` | `4` | `0 … 64` | Protuberâncias por caule escolhido. |
| **Início** `range_start` | `0.15` | `0 … 1` | Onde os nós começam no caule (0 base, 1 ponta). |
| **Fim** `range_end` | `0.85` | `0 … 1` | Onde os nós terminam no caule. |
| **Tamanho** `size` | `1` | `0.1 … 3` | Raio da protuberância como múltiplo do raio local do caule. |
| **Altura** `height` | `0.7` | `0.1 … 3` | Quanto cada protuberância sai para fora, como múltiplo do seu raio. |
| **Lados** `segments` | `8` | `3 … 24` | Lados em volta de cada protuberância. |
| **Nó de origem** `source_node` | `""` | — | Só caules crescidos por este nó levam nós; vazio = qualquer um. |

## Avançado {#advanced}

| Ajuste | Padrão | Faixa | O que faz |
| --- | --- | --- | --- |
| **Posições salvas** `saved` | `[]` | — | Lugares guardados de um arquivo importado: caule, depois x, y, z em metros. Substituem a quantidade e o trecho. |
| **Sortear de novo** `seed_offset` | `0` | `0 … 1000000` | Muda só o sorteio deste node; os outros nodes mantêm o resultado. |

## Relacionados

- [Materiais e texturas](../building/materials.md)
- [Tronco](./trunk.md)
- [Saída da árvore](./tree-output.md)
- [Todos os nodes](./index.md)
