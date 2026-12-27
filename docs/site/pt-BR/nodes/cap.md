# Topo

Fecha e alarga as pontas dos caules escolhidos com uma pequena cúpula (colar opcional abaixo da borda).

## TL;DR

1. Arraste **Topo** de **Nodes** para o **Grafo**.
2. Ligue a saída de **Tronco** à entrada `skeleton`.
3. Ligue a saída `mesh` a **Saída da árvore**.
4. Em **Propriedades**, comece por **Caules**, **Tamanho** e **Altura**.
5. Veja o resultado no **Preview** e as mensagens em **Problemas**.

## Como usar

No arquivo `.askrgarden` e nas ferramentas do MCP este node se chama `cap`. Uma ligação só une portas que levam o mesmo tipo de valor: veja [Como o grafo funciona](../building/graph.md).

| Porta | Sentido | Leva | O que faz |
| --- | --- | --- | --- |
| `skeleton` | entrada | `skeleton` | Caules cujas pontas recebem um topo. |
| `material` | entrada (opcional) | `material` | Material da casca. |
| `mesh` | saída | `mesh` | Malha dos topos. |

## Principal {#main}

| Ajuste | Padrão | Faixa | O que faz |
| --- | --- | --- | --- |
| **Caules** `select` | `"level_0"` | `newest_level`, `all`, `not_trunk`, `level_0`, `level_1`, `level_2`, `level_3`, `level_4` | Quais caules recebem um topo. |
| **Tamanho** `size` | `1` | `0.05 … 5` | Raio do topo como múltiplo do raio da ponta do caule (raio da base se a ponta for um ponto). |
| **Altura** `height` | `0.8` | `0 … 4` | Altura da cúpula como múltiplo do raio do topo. |
| **Altura do lábio** `lip_height` | `0` | `0 … 2` | Altura do colar abaixo da borda, como múltiplo do raio do topo (0 = nenhum). |
| **Espessura do lábio** `lip_thickness` | `0` | `0 … 2` | Alargamento do colar como fração do raio do topo. |
| **Achatamento** `slope` | `0` | `0 … 1` | Achata a cúpula: 0 = como uma semiesfera, 1 = mais chata, como um cone. |
| **Lados** `segments` | `8` | `3 … 24` | Lados em volta de cada topo. |
| **Anéis** `rings` | `4` | `1 … 8` | Faixas da borda ao topo; 1 = um cone simples. |
| **Fundo fechado** `bottom` | `true` | — | Fecha a parte de baixo. Desligue na ponta de caules, onde ninguém a vê. |
| **Nó de origem** `source_node` | `""` | — | Só tampa caules crescidos por este nó; vazio = qualquer um. |

## Avançado {#advanced}

| Ajuste | Padrão | Faixa | O que faz |
| --- | --- | --- | --- |
| **Só estes caules** `saved` | `[]` | — | Quais dos caules escolhidos recebem um topo, contados de 0; vazio = todos. |
| **Sortear de novo** `seed_offset` | `0` | `0 … 1000000` | Muda só o sorteio deste node; os outros nodes mantêm o resultado. |

## Relacionados

- [Materiais e texturas](../building/materials.md)
- [Tronco](./trunk.md)
- [Saída da árvore](./tree-output.md)
- [Todos os nodes](./index.md)
