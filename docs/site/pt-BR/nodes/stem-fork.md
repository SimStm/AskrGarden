# Bifurcação do caule

Corta os caules escolhidos e divide cada um em vários ramos principais de mesma força, que começam com grossura contínua (carvalhos, figueiras, acácias, mangueira).

## TL;DR

1. Arraste **Bifurcação do caule** de **Nodes** para o **Grafo**.
2. Ligue a saída de **Tronco** à entrada `skeleton`.
3. Ligue a saída `skeleton` a **Galhos**.
4. Em **Propriedades**, comece por **Altura da bifurcação**, **Ramos** e **Ângulo de abertura**.
5. Veja o resultado no **Preview** e as mensagens em **Problemas**.

## Como usar

No arquivo `.askrgarden` e nas ferramentas do MCP este node se chama `stem_fork`. Uma ligação só une portas que levam o mesmo tipo de valor: veja [Como o grafo funciona](../building/graph.md).

| Porta | Sentido | Leva | O que faz |
| --- | --- | --- | --- |
| `skeleton` | entrada | `skeleton` | Caules a bifurcar. |
| `skeleton` | saída | `skeleton` | Caules cortados mais os ramos novos. |

## Principal {#main}

| Ajuste | Padrão | Faixa | O que faz |
| --- | --- | --- | --- |
| **Bifurcar** `select` | `"newest_level"` | `newest_level`, `all`, `not_trunk`, `level_0`, `level_1`, `level_2`, `level_3`, `level_4` | Quais caules são cortados e divididos. |
| **Altura da bifurcação** `at` | `0.65` | `0.05 … 0.99` | Onde cada caule escolhido bifurca (0 base, 1 ponta). |
| **Ramos** `count` | `3` | `2 … 8` | Ramos principais por bifurcação. |
| **Ângulo de abertura** `angle` | `32` | `0 … 85` | Graus que cada ramo se abre a partir da direção do pai. |
| **Proporção do comprimento** `length_ratio` | `0.9` | `0.1 … 1.5` | Comprimento do ramo como fração da parte de cima removida. |
| **Decaimento da repetição** `decay` | `0.75` | `0.2 … 1` | Multiplicador de comprimento para cada nível de bifurcação repetida. |
| **Repetir bifurcações** `repeat` | `0` | `0 … 3` | Níveis extras de bifurcação nos ramos novos. |
| **Expoente do tubo** `radius_exponent` | `2.3` | `1.5 … 3.5` | Expoente do modelo de tubos: cada ramo começa com raio = raio do pai no corte vezes count^(-1/expoente), então pai^e = soma dos ramos^e. |
| **Raio da ponta** `tip_radius_ratio` | `0.15` | `0 … 1` | Raio da ponta do ramo como fração do raio da base. |
| **Curvar para cima** `up_bend` | `12` | `-90 … 90` | Curvatura total em direção ao céu ao longo de cada ramo, em graus. |
| **Gravidade** `gravity` | `8` | `0 … 180` | Curvatura total em direção ao chão ao longo de cada ramo, em graus. |
| **Torção** `twist` | `30` | `0 … 360` | Graus de rotação do anel de ramos em cada bifurcação repetida. |
| **Ondulação** `wobble` | `0.08` | `0 … 1` | Quanto os ramos ondulam para os lados. |
| **Frequência da ondulação** `wobble_frequency` | `0.8` | `0 … 10` | Ondas de ondulação por metro. |
| **Segmentos** `segments` | `6` | `1 … 60` | Pontos ao longo de cada ramo. |

## Avançado {#advanced}

| Ajuste | Padrão | Faixa | O que faz |
| --- | --- | --- | --- |
| **Sortear de novo** `seed_offset` | `0` | `0 … 1000000` | Muda só o sorteio deste node; os outros nodes mantêm o resultado. |

## Relacionados

- [Modificadores](../building/modifiers.md)
- [Tronco](./trunk.md)
- [Galhos](./branches.md)
- [Todos os nodes](./index.md)
