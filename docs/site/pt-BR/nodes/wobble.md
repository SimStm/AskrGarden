# Ondular

Adiciona ondas suaves e aleatórias aos caules escolhidos.

## TL;DR

1. Arraste **Ondular** de **Nodes** para o **Grafo**.
2. Ligue a saída de **Galhos** à entrada `skeleton`.
3. Ligue a saída `skeleton` a **Regra do raio**.
4. Em **Propriedades**, comece por **Quantidade**, **Frequência** e **Caules**.
5. Veja o resultado no **Preview** e as mensagens em **Problemas**.

## Como usar

No arquivo `.askrgarden` e nas ferramentas do MCP este node se chama `wobble`. Uma ligação só une portas que levam o mesmo tipo de valor: veja [Como o grafo funciona](../building/graph.md).

| Porta | Sentido | Leva | O que faz |
| --- | --- | --- | --- |
| `skeleton` | entrada | `skeleton` | Caules. |
| `skeleton` | saída | `skeleton` | Caules ondulados. |

## Principal {#main}

| Ajuste | Padrão | Faixa | O que faz |
| --- | --- | --- | --- |
| **Quantidade** `amount` | `0.03` | `0 … 0.5` | Deslocamento lateral como fração do comprimento. |
| **Frequência** `frequency` | `0.5` | `0 … 10` | Ondas por metro. |
| **Caules** `select` | `"all"` | `newest_level`, `all`, `not_trunk`, `level_0`, `level_1`, `level_2`, `level_3`, `level_4` | Quais caules ondulam. |

## Avançado {#advanced}

| Ajuste | Padrão | Faixa | O que faz |
| --- | --- | --- | --- |
| **Sortear de novo** `seed_offset` | `0` | `0 … 1000000` | Muda só o sorteio deste node; os outros nodes mantêm o resultado. |

## Relacionados

- [Modificadores](../building/modifiers.md)
- [Galhos](./branches.md)
- [Regra do raio](./radius-rule.md)
- [Todos os nodes](./index.md)
