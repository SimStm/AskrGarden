# Força

Algo fora da árvore que puxa os caules escolhidos enquanto crescem, passo a passo. Encadeie vários para uma forma mais complexa.

## TL;DR

1. Arraste **Força** de **Nodes** para o **Grafo**.
2. Ligue a saída de **Galhos** à entrada `skeleton`.
3. Ligue a saída `skeleton` a **Regra do raio**.
4. Em **Propriedades**, comece por **Tipo**, **Força** e **Caules**.
5. Veja o resultado no **Preview** e as mensagens em **Problemas**.

## Como usar

No arquivo `.askrgarden` e nas ferramentas do MCP este node se chama `force`. Uma ligação só une portas que levam o mesmo tipo de valor: veja [Como o grafo funciona](../building/graph.md).

| Porta | Sentido | Leva | O que faz |
| --- | --- | --- | --- |
| `skeleton` | entrada | `skeleton` | Caules a puxar. |
| `skeleton` | saída | `skeleton` | Os caules depois da força. |

## Principal {#main}

| Ajuste | Padrão | Faixa | O que faz |
| --- | --- | --- | --- |
| **Tipo** `kind` | `"direction"` | `direction`, `magnet`, `planar`, `gnarl`, `curl` | direction = ao longo da seta; magnet = até um ponto; planar = achata, perpendicular à seta; gnarl = em volta da seta; curl = enrola cada caule sobre a própria face de cima. |
| **Força** `strength` | `1` | `-20 … 20` | Puxão no caule inteiro; 1 já curva bem, negativo empurra. Uma curva ao longo do caule ou do pai dá a forma. Aceita ± variação ou uma curva. |
| **Direção** `direction` | `[0.0, 1.0, 0.0]` | — | A seta usada por direction, planar e gnarl. |
| **Posição** `position` | `[0.0, 5.0, 0.0]` | — | O ponto usado por magnet, em metros. |
| **Caules** `select` | `"newest_level"` | `newest_level`, `all`, `not_trunk`, `level_0`, `level_1`, `level_2`, `level_3`, `level_4` | Quais caules são puxados; o que cresce neles acompanha. |
| **Nó de origem** `source_node` | `""` | — | Só caules criados por este nó; vazio = qualquer um. |

## Avançado {#advanced}

| Ajuste | Padrão | Faixa | O que faz |
| --- | --- | --- | --- |
| **Sortear de novo** `seed_offset` | `0` | `0 … 1000000` | Muda só o sorteio deste node; os outros nodes mantêm o resultado. |

## Relacionados

- [Modificadores](../building/modifiers.md)
- [Galhos](./branches.md)
- [Regra do raio](./radius-rule.md)
- [Todos os nodes](./index.md)
