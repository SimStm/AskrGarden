# Decalques

Coloca cartões de mancha na casca dos caules escolhidos (musgo, líquen, casca quebrada), tangentes à superfície e com a normal apontando para fora.

## TL;DR

1. Arraste **Decalques** de **Nodes** para o **Grafo**.
2. Ligue a saída de **Tronco** à entrada `skeleton`.
3. Ligue a saída `foliage` a **Malha das folhas**.
4. Em **Propriedades**, comece por **Quantidade**, **Tamanho** e **Inclinação**.
5. Veja o resultado no **Preview** e as mensagens em **Problemas**.

## Como usar

No arquivo `.askrgarden` e nas ferramentas do MCP este node se chama `decals`. Uma ligação só une portas que levam o mesmo tipo de valor: veja [Como o grafo funciona](../building/graph.md).

| Porta | Sentido | Leva | O que faz |
| --- | --- | --- | --- |
| `skeleton` | entrada | `skeleton` | Caules que levam os decalques. |
| `foliage` | entrada (opcional) | `foliage` | Posições de folhas existentes para manter e combinar. |
| `foliage` | saída | `foliage` | Posições dos decalques. |

## Principal {#main}

| Ajuste | Padrão | Faixa | O que faz |
| --- | --- | --- | --- |
| **Nascer em** `select` | `"level_0"` | `newest_level`, `all`, `not_trunk`, `level_0`, `level_1`, `level_2`, `level_3`, `level_4` | Quais caules levam decalques. |
| **Quantidade** `count` | `6` | `0 … 500` | Cartões de decalque por caule escolhido. |
| **Início** `range_start` | `0.05` | `0 … 1` | Onde os decalques começam no caule (0 base, 1 ponta). |
| **Fim** `range_end` | `0.95` | `0 … 1` | Onde os decalques terminam no caule. |
| **Tamanho** `size` | `0.3` | `0.005 … 10` | Comprimento do cartão em metros; uma curva ao longo do caule dá a forma. Aceita ± variação ou uma curva. |
| **Inclinação** `tilt` | `0` | `-45 … 45` | Gira cada cartão de decalque no plano tangente ao caule, em graus. |
| **Variantes do atlas** `atlas_variants` | `[1.0]` | — | Peso de cada região do atlas (um número por região do material da folha). |

## Avançado {#advanced}

| Ajuste | Padrão | Faixa | O que faz |
| --- | --- | --- | --- |
| **Sortear de novo** `seed_offset` | `0` | `0 … 1000000` | Muda só o sorteio deste node; os outros nodes mantêm o resultado. |

## Relacionados

- [Folhas e forma da folha](../building/leaves.md)
- [Tronco](./trunk.md)
- [Malha das folhas](./leaf-mesher.md)
- [Todos os nodes](./index.md)
