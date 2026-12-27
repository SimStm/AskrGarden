# Sistema-L

Cresce uma planta ramificada a partir de um sistema de Lindenmayer (L-system) com tartaruga: samambaias, arbustos e árvores ramificadas. Símbolos: F/G desenham um passo, f anda sem desenhar, + - giram, & ^ inclinam, / \ rolam, | vira 180°, [ ] iniciam e terminam um ramo; outras letras são ignoradas. Baseado em Prusinkiewicz & Lindenmayer, The Algorithmic Beauty of Plants (1990).

## TL;DR

1. Arraste **Sistema-L** de **Nodes** para o **Grafo**.
2. Ligue a saída `skeleton` a **Malha da casca**.
3. Em **Propriedades**, comece por **Gramática**, **Iterações** e **Ângulo**.
4. Veja o resultado no **Preview** e as mensagens em **Problemas**.

## Como usar

No arquivo `.askrgarden` e nas ferramentas do MCP este node se chama `lsystem`. Uma ligação só une portas que levam o mesmo tipo de valor: veja [Como o grafo funciona](../building/graph.md).

| Porta | Sentido | Leva | O que faz |
| --- | --- | --- | --- |
| `skeleton` | saída | `skeleton` | Os caules desenhados pela tartaruga. |

## Principal {#main}

| Ajuste | Padrão | Faixa | O que faz |
| --- | --- | --- | --- |
| **Gramática** `grammar` | `"binary_tree"` | `binary_tree`, `fern`, `bush`, `custom` | Gramática pronta (binary_tree, fern, bush) ou custom (usa axioma e regras). |
| **Axioma** `axiom` | `"F"` | — | Texto inicial, usado quando a gramática é custom. |
| **Regras** `rules` | `"F=FF+[+F-F-F]-[-F+F+F]"` | — | Usado quando a gramática é custom: regras SÍMBOLO=SUBSTITUIÇÃO separadas por quebras de linha ou ponto e vírgula; uma regra posterior para o mesmo símbolo vence. |
| **Iterações** `iterations` | `3` | `1 … 7` | Passos de reescrita (vale para gramáticas prontas e custom). |
| **Ângulo** `angle` | `25` | `5 … 90` | Ângulo de giro em graus para + - & ^ / \(vale para gramáticas prontas e custom). |
| **Comprimento do passo** `length` | `0.5` | `0.01 … 5` | Comprimento de um passo F na profundidade 0, em metros. |
| **Decaimento do comprimento** `length_decay` | `0.85` | `0.3 … 1` | Multiplicador do comprimento por profundidade de colchete: comprimento * decaimento^profundidade. |
| **Raio da base** `base_radius` | `0.03` | `0.001 … 1` | Raio da base dos caules de nível 0, em metros. |
| **Escala do raio** `radius_scale` | `0.65` | `0.2 … 1` | O raio da base de um caule de nível L é base_radius * radius_scale^L (fração do raio da base do nível anterior). |
| **Raio da ponta** `tip_radius_ratio` | `0.15` | `0 … 1` | Raio na ponta como fração da base do caule. |
| **Variação do ângulo** `angle_jitter` | `0` | `0 … 45` | Graus extras aleatórios de giro por + -, com semente; 0 = L-system puro. |
| **Curvar para cima** `up_bend` | `0` | `-60 … 60` | Curvatura total em direção ao céu ao longo de cada caule, em graus; 0 = tartaruga crua. |
| **Ondulação** `wobble` | `0` | `0 … 1` | Quanto os caules ondulam para os lados. |
| **Frequência da ondulação** `wobble_frequency` | `0.8` | `0 … 10` | Ondas de ondulação por metro. |

## Avançado {#advanced}

| Ajuste | Padrão | Faixa | O que faz |
| --- | --- | --- | --- |
| **Edições à mão** `edits` | `[]` | — | Galhos movidos, escondidos ou desenhados à mão na vista 3D, um por linha; as regras fazem o resto. |
| **Sortear de novo** `seed_offset` | `0` | `0 … 1000000` | Muda só o sorteio deste node; os outros nodes mantêm o resultado. |

## Relacionados

- [Como o grafo funciona](../building/graph.md)
- [Tronco e galhos](../building/trunk-and-branches.md)
- [Malha da casca](./bark-mesher.md)
- [Todos os nodes](./index.md)
