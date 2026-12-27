# Podar

Remove caules (e tudo que cresce neles) por nível, espessura, sorte ou volume.

## TL;DR

1. Arraste **Podar** de **Nodes** para o **Grafo**.
2. Ligue a saída de **Galhos** à entrada `skeleton`.
3. Ligue a saída `skeleton` a **Regra do raio**.
4. Em **Propriedades**, comece por **Caules**, **Raio mínimo** e **Remover ao acaso**.
5. Veja o resultado no **Preview** e as mensagens em **Problemas**.

## Como usar

No arquivo `.askrgarden` e nas ferramentas do MCP este node se chama `prune`. Uma ligação só une portas que levam o mesmo tipo de valor: veja [Como o grafo funciona](../building/graph.md).

| Porta | Sentido | Leva | O que faz |
| --- | --- | --- | --- |
| `skeleton` | entrada | `skeleton` | Caules a podar. |
| `keep_inside` | entrada (opcional) | `volume` | Opcional: caules quase todos fora dele são removidos. |
| `skeleton` | saída | `skeleton` | O que sobrou. |

## Principal {#main}

| Ajuste | Padrão | Faixa | O que faz |
| --- | --- | --- | --- |
| **Caules** `select` | `"all"` | `newest_level`, `all`, `not_trunk`, `level_0`, `level_1`, `level_2`, `level_3`, `level_4` | Quais caules podem ser removidos. |
| **Raio mínimo** `min_radius` | `0` | `0 … 1` | Remove caules mais finos que isso na base, em metros. |
| **Nível máximo** `max_level` | `10` | `0 … 10` | Remove caules mais profundos que esse nível (0 = tronco). |
| **Remover ao acaso** `knockout` | `0` | `0 … 1` | Fração de caules removidos ao acaso. |
| **Fração dentro** `inside_fraction` | `0.5` | `0 … 1` | Com volume: mantém o caule quando pelo menos essa fração dos pontos está dentro. |

## Avançado {#advanced}

| Ajuste | Padrão | Faixa | O que faz |
| --- | --- | --- | --- |
| **Sortear de novo** `seed_offset` | `0` | `0 … 1000000` | Muda só o sorteio deste node; os outros nodes mantêm o resultado. |

## Relacionados

- [Modificadores](../building/modifiers.md)
- [Copas que preenchem uma forma](../building/crown-shapes.md)
- [Galhos](./branches.md)
- [Regra do raio](./radius-rule.md)
- [Todos os nodes](./index.md)
