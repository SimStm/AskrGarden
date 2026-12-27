# Curvar

Curva os caules escolhidos em direção a uma direção, mais nas pontas.

## TL;DR

1. Arraste **Curvar** de **Nodes** para o **Grafo**.
2. Ligue a saída de **Galhos** à entrada `skeleton`.
3. Ligue a saída `skeleton` a **Regra do raio**.
4. Em **Propriedades**, comece por **Em direção a**, **Força** e **Caules**.
5. Veja o resultado no **Preview** e as mensagens em **Problemas**.

## Como usar

No arquivo `.askrgarden` e nas ferramentas do MCP este node se chama `bend`. Uma ligação só une portas que levam o mesmo tipo de valor: veja [Como o grafo funciona](../building/graph.md).

| Porta | Sentido | Leva | O que faz |
| --- | --- | --- | --- |
| `skeleton` | entrada | `skeleton` | Caules a curvar. |
| `skeleton` | saída | `skeleton` | Caules curvados. |

## Principal {#main}

| Ajuste | Padrão | Faixa | O que faz |
| --- | --- | --- | --- |
| **Em direção a** `direction` | `"gravity"` | `gravity`, `up`, `sun`, `custom` | gravity (para baixo), up (para cima), sun (para cima e um pouco de lado) ou um vetor próprio. |
| **Direção própria** `custom_direction` | `[1.0, 0.0, 0.0]` | — | Usado quando a direção é custom. |
| **Força** `strength` | `20` | `-180 … 180` | Ângulo de curvatura na ponta, em graus; uma curva ao longo do caule dá a forma. Aceita ± variação ou uma curva. |
| **Caules** `select` | `"newest_level"` | `newest_level`, `all`, `not_trunk`, `level_0`, `level_1`, `level_2`, `level_3`, `level_4` | Quais caules curvam. |

## Avançado {#advanced}

| Ajuste | Padrão | Faixa | O que faz |
| --- | --- | --- | --- |
| **Sortear de novo** `seed_offset` | `0` | `0 … 1000000` | Muda só o sorteio deste node; os outros nodes mantêm o resultado. |

## Relacionados

- [Modificadores](../building/modifiers.md)
- [Galhos](./branches.md)
- [Regra do raio](./radius-rule.md)
- [Todos os nodes](./index.md)
