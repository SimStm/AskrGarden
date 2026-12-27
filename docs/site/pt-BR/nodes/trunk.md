# Tronco

Cria os caules que saem do chão (um tronco ou vários).

![Tronco: efeito dos ajustes na árvore](/images/renders/trunk-lean.png)

## TL;DR

1. Arraste **Tronco** de **Nodes** para o **Grafo**.
2. Ligue a saída `skeleton` a **Galhos**.
3. Em **Propriedades**, comece por **Altura**, **Raio da base** e **Caules**.
4. Veja o resultado no **Preview** e as mensagens em **Problemas**.

## Como usar

No arquivo `.askrgarden` e nas ferramentas do MCP este node se chama `trunk`. Uma ligação só une portas que levam o mesmo tipo de valor: veja [Como o grafo funciona](../building/graph.md).

| Porta | Sentido | Leva | O que faz |
| --- | --- | --- | --- |
| `skeleton` | saída | `skeleton` | Os caules do tronco. |

## Principal {#main}

| Ajuste | Padrão | Faixa | O que faz |
| --- | --- | --- | --- |
| **Disposição** `placement` | `"ring"` | `ring`, `saved` | ring = em volta do centro; saved = onde estavam no arquivo importado. |
| **Caules** `count` | `1` | `1 … 12` | Quantos caules saem do chão. |
| **Altura** `length` | `8` | `0.1 … 80` | Comprimento de cada caule em metros. Aceita ± variação ou uma curva. |
| **Raio da base** `base_radius` | `0.25` | `0.005 … 4` | Raio junto ao chão, em metros. Aceita ± variação ou uma curva. |
| **Raio da ponta** `tip_radius_ratio` | `0.15` | `0 … 1` | Raio no topo como fração do raio da base. |
| **Perfil do raio** `radius_profile` | `[]` | — | Pontos [posição 0-1, multiplicador] que moldam o raio da base ao longo do caule; vazio = afina reto até o raio da ponta. |
| **Segmentos** `segments` | `16` | `2 … 200` | Pontos ao longo do caule; mais pontos seguem melhor as curvas. |
| **Inclinação** `lean_angle` | `0` | `0 … 80` | Inclinação em relação à vertical, em graus. Aceita ± variação ou uma curva. |
| **Direção da inclinação** `lean_direction` | `0` | `-360 … 360` | Direção da inclinação na bússola, em graus. |
| **Ondulação** `wobble` | `0.08` | `0 … 1` | Quanto o caule ondula para os lados. |
| **Frequência da ondulação** `wobble_frequency` | `0.25` | `0 … 5` | Ondas de ondulação por metro. |
| **Alargamento da raiz** `flare` | `0.6` | `0 … 4` | Raio extra bem na base (0,6 = 60% mais largo). |
| **Altura do alargamento** `flare_height` | `0.6` | `0.01 … 10` | Altura em metros em que o alargamento some. |

## Vários troncos {#multi-stem}

| Ajuste | Padrão | Faixa | O que faz |
| --- | --- | --- | --- |
| **Afastamento** `spread` | `0.3` | `0 … 10` | Com vários caules: distância de cada base até o centro, em metros. |
| **Ângulo de abertura** `spread_angle` | `12` | `0 … 80` | Com vários caules: inclinação extra para fora, em graus. |

## Avançado {#advanced}

| Ajuste | Padrão | Faixa | O que faz |
| --- | --- | --- | --- |
| **Curtos não afinam** `stubby` | `0` | `0 … 10` | Acima de 0, caules curtos para o próprio raio perdem menos dele até a ponta; 1 = efeito completo. Precisa de um perfil do raio. |
| **Posições salvas** `saved` | `[]` | — | Pontos de encaixe guardados de um arquivo importado, usados quando a disposição é saved: pai, depois x, y, z em metros. |
| **Sorteios salvos** `saved_draws` | `[]` | — | Números sorteados pelo programa de onde veio o arquivo, usados quando a disposição é saved: o nome de um parâmetro, depois um número de 0 a 1 por linha salva, no lugar dos sorteios do próprio nó. |
| **Edições à mão** `edits` | `[]` | — | Galhos movidos, escondidos ou desenhados à mão na vista 3D, um por linha; as regras fazem o resto. |
| **Sortear de novo** `seed_offset` | `0` | `0 … 1000000` | Muda só o sorteio deste node; os outros nodes mantêm o resultado. |

## Relacionados

- [Tronco e galhos](../building/trunk-and-branches.md)
- [Editar galhos um a um](../building/hand-editing.md)
- [Galhos](./branches.md)
- [Todos os nodes](./index.md)
