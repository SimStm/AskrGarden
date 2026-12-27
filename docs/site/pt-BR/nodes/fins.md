# Barbatanas

Coloca cartões planos em forma de barbatana ao longo dos caules escolhidos, abraçando e saindo em volta deles (troncos de palmeira, franjas).

## TL;DR

1. Arraste **Barbatanas** de **Nodes** para o **Grafo**.
2. Ligue a saída de **Tronco** à entrada `skeleton`.
3. Ligue a saída `foliage` a **Malha das folhas**.
4. Em **Propriedades**, comece por **Quantidade**, **Tamanho** e **Ângulo de saída**.
5. Veja o resultado no **Preview** e as mensagens em **Problemas**.

## Como usar

No arquivo `.askrgarden` e nas ferramentas do MCP este node se chama `fins`. Uma ligação só une portas que levam o mesmo tipo de valor: veja [Como o grafo funciona](../building/graph.md).

| Porta | Sentido | Leva | O que faz |
| --- | --- | --- | --- |
| `skeleton` | entrada | `skeleton` | Caules que levam as barbatanas. |
| `foliage` | entrada (opcional) | `foliage` | Posições de folhas existentes para manter e combinar. |
| `foliage` | saída | `foliage` | Posições das barbatanas. |

## Principal {#main}

| Ajuste | Padrão | Faixa | O que faz |
| --- | --- | --- | --- |
| **Nascer em** `select` | `"level_0"` | `newest_level`, `all`, `not_trunk`, `level_0`, `level_1`, `level_2`, `level_3`, `level_4` | Quais caules levam barbatanas. |
| **Quantidade** `count` | `12` | `1 … 500` | Cartões de barbatana por caule escolhido. |
| **Início** `range_start` | `0.05` | `0 … 1` | Onde as barbatanas começam no caule (0 base, 1 ponta). |
| **Fim** `range_end` | `0.95` | `0 … 1` | Onde as barbatanas terminam no caule. |
| **Tamanho** `size` | `0.25` | `0.005 … 10` | Comprimento do cartão (ao longo do caule) em metros; uma curva ao longo do caule dá a forma. Aceita ± variação ou uma curva. |
| **Ângulo de saída** `angle` | `45` | `0 … 180` | Inclinação de cada barbatana para fora da superfície do caule, em graus (0 = rente ao caule, 90 = saindo reto para fora). |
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
