# Idade

A mesma árvore quando era mais nova: mais baixa e fina, sem os galhos que ainda não nasceram. Coloque depois dos últimos galhos e antes das folhas.

![Idade: efeito dos ajustes na árvore](/images/renders/age.png)

## TL;DR

1. Arraste **Idade** de **Nodes** para o **Grafo**.
2. Ligue a saída de **Galhos** à entrada `skeleton`.
3. Ligue a saída `skeleton` a **Folhas**.
4. Em **Propriedades**, comece por **Idade**, **Grossura** e **Copa sobe**.
5. Veja o resultado no **Preview** e as mensagens em **Problemas**.

## Como usar

No arquivo `.askrgarden` e nas ferramentas do MCP este node se chama `age`. Uma ligação só une portas que levam o mesmo tipo de valor: veja [Como o grafo funciona](../building/graph.md).

| Porta | Sentido | Leva | O que faz |
| --- | --- | --- | --- |
| `skeleton` | entrada | `skeleton` | A árvore adulta. |
| `skeleton` | saída | `skeleton` | A árvore nessa idade. |

## Principal {#main}

| Ajuste | Padrão | Faixa | O que faz |
| --- | --- | --- | --- |
| **Idade** `age` | `0.5` | `0.02 … 1` | 0 = acabou de brotar, 1 = como os outros nodes a fizeram. |
| **Altura primeiro** `height_first` | `0.6` | `0.1 … 1` | Parte da vida que um caule leva para ter o comprimento final; depois disso só engrossa. |
| **Grossura** `thickness` | `1` | `0.2 … 3` | Quão tarde os caules engrossam: acima de 1, a árvore nova é mais esguia. |
| **Copa sobe** `crown_rises` | `0.8` | `0 … 1` | 0 = os galhos nascem onde vão ficar, 1 = existem desde o começo e sobem com o tronco. |

## Avançado {#advanced}

| Ajuste | Padrão | Faixa | O que faz |
| --- | --- | --- | --- |
| **Sortear de novo** `seed_offset` | `0` | `0 … 1000000` | Muda só o sorteio deste node; os outros nodes mantêm o resultado. |

## Relacionados

- [Fases de crescimento: da muda à árvore](../tutorials/4-growth-stages.md)
- [Modificadores](../building/modifiers.md)
- [Galhos](./branches.md)
- [Folhas](./leaves.md)
- [Todos os nodes](./index.md)
