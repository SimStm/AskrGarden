# Colonização do espaço

Faz galhos crescerem em direção a pontos espalhados num volume, disputando espaço (Runions et al. 2007).

![Colonização do espaço: efeito dos ajustes na árvore](/images/renders/colonization-attractors.png)

## TL;DR

1. Arraste **Colonização do espaço** de **Nodes** para o **Grafo**.
2. Ligue a saída de **Tronco** à entrada `skeleton`.
3. Ligue a saída `skeleton` a **Regra do raio**.
4. Em **Propriedades**, comece por **Atratores**, **Passo** e **Raio de remoção**.
5. Veja o resultado no **Preview** e as mensagens em **Problemas**.

## Como usar

No arquivo `.askrgarden` e nas ferramentas do MCP este node se chama `space_colonization`. Uma ligação só une portas que levam o mesmo tipo de valor: veja [Como o grafo funciona](../building/graph.md).

| Porta | Sentido | Leva | O que faz |
| --- | --- | --- | --- |
| `skeleton` | entrada | `skeleton` | Caules de onde partir. |
| `volume` | entrada | `volume` | Onde a copa pode crescer. |
| `skeleton` | saída | `skeleton` | A entrada mais os galhos crescidos. |

## Principal {#main}

| Ajuste | Padrão | Faixa | O que faz |
| --- | --- | --- | --- |
| **Atratores** `attractors` | `800` | `10 … 20000` | Pontos espalhados no volume; mais pontos dão copas mais densas. |
| **Passo** `step` | `0.3` | `0.02 … 5` | Comprimento de cada segmento novo (D), em metros. |
| **Raio de influência** `influence_radius` | `6` | `1 … 50` | Até onde um atrator puxa, em múltiplos do passo. |
| **Raio de remoção** `kill_radius` | `1.5` | `0.5 … 20` | Um atrator tão perto de um galho é consumido, em múltiplos do passo. |
| **Direção preferida** `bias` | `[0.0, 1.0, 0.0]` | — | Direção somada a cada passo de crescimento. |
| **Força da direção** `bias_strength` | `0.2` | `0 … 5` | Peso da direção preferida. |
| **Iterações máximas** `max_iterations` | `200` | `1 … 5000` | Limite de passos de crescimento. |
| **Partir de** `start_from` | `"newest_level"` | `newest_level`, `all`, `not_trunk`, `level_0`, `level_1`, `level_2`, `level_3`, `level_4` | Caules cujos pontos podem brotar galhos. |
| **Começar em** `start_at` | `0.5` | `0 … 1` | Só pontos acima dessa fração de cada caule de partida podem brotar. |
| **Expoente do tubo** `grow_radius_by` | `2.3` | `1.5 … 3.5` | Expoente do modelo de tubos: raio do pai^e = soma dos raios dos filhos^e (2 a 3). |
| **Raio da ponta** `tip_radius` | `0.008` | `0.0005 … 0.2` | Raio dos galhos mais finos, em metros. |

## Avançado {#advanced}

| Ajuste | Padrão | Faixa | O que faz |
| --- | --- | --- | --- |
| **Edições à mão** `edits` | `[]` | — | Galhos movidos, escondidos ou desenhados à mão na vista 3D, um por linha; as regras fazem o resto. |
| **Sortear de novo** `seed_offset` | `0` | `0 … 1000000` | Muda só o sorteio deste node; os outros nodes mantêm o resultado. |

## Relacionados

- [Copas que preenchem uma forma](../building/crown-shapes.md)
- [Tronco](./trunk.md)
- [Regra do raio](./radius-rule.md)
- [Todos os nodes](./index.md)
