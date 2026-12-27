# Regra do raio

Recalcula todos os raios das pontas para a base com o modelo de tubos, para o pai ter a grossura que os filhos pedem.

![Regra do raio: efeito dos ajustes na árvore](/images/renders/radius-exponent.png)

## TL;DR

1. Arraste **Regra do raio** de **Nodes** para o **Grafo**.
2. Ligue a saída de **Galhos** à entrada `skeleton`.
3. Ligue a saída `skeleton` a **Folhas**.
4. Em **Propriedades**, comece por **Expoente**, **Raio mínimo da ponta** e **Alargamento da raiz**.
5. Veja o resultado no **Preview** e as mensagens em **Problemas**.

## Como usar

No arquivo `.askrgarden` e nas ferramentas do MCP este node se chama `radius_rule`. Uma ligação só une portas que levam o mesmo tipo de valor: veja [Como o grafo funciona](../building/graph.md).

| Porta | Sentido | Leva | O que faz |
| --- | --- | --- | --- |
| `skeleton` | entrada | `skeleton` | Caules. |
| `skeleton` | saída | `skeleton` | Caules com raios novos. |

## Principal {#main}

| Ajuste | Padrão | Faixa | O que faz |
| --- | --- | --- | --- |
| **Método** `method` | `"pipe"` | `pipe`, `keep` | pipe = grossura pelos filhos; keep = a grossura que cada gerador deu. |
| **Expoente** `exponent` | `2.3` | `1.5 … 3.5` | 2 = regra de da Vinci; 2-3 na prática. Maior deixa os pais mais finos. |
| **Raio mínimo da ponta** `min_tip_radius` | `0.004` | `0.0005 … 0.2` | Menor raio em qualquer ponta, em metros. |
| **Afinamento** `taper` | `1` | `0.05 … 4` | Multiplicador ao longo de cada caule (use uma curva em along_stem). Aceita ± variação ou uma curva. |
| **Alargamento da raiz** `flare` | `0` | `0 … 4` | Raio extra na base dos troncos. |
| **Altura do alargamento** `flare_height` | `0.6` | `0.01 … 10` | Altura em que o alargamento some, em metros. |
| **Escala** `scale` | `1` | `0.05 … 10` | Multiplica todos os raios no fim. |

## Avançado {#advanced}

| Ajuste | Padrão | Faixa | O que faz |
| --- | --- | --- | --- |
| **Sortear de novo** `seed_offset` | `0` | `0 … 1000000` | Muda só o sorteio deste node; os outros nodes mantêm o resultado. |

## Relacionados

- [Modificadores](../building/modifiers.md)
- [Tronco e galhos](../building/trunk-and-branches.md)
- [Galhos](./branches.md)
- [Folhas](./leaves.md)
- [Todos os nodes](./index.md)
