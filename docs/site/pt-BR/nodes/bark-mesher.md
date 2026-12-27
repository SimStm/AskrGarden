# Malha da casca

Transforma caules em tubos de casca com UV repetida (ladrilhos inteiros em volta, comprimento real ao longo).

## TL;DR

1. Arraste **Malha da casca** de **Nodes** para o **Grafo**.
2. Ligue a saída de **Regra do raio** à entrada `skeleton`.
3. Ligue a saída `mesh` a **Saída da árvore**.
4. Em **Propriedades**, comece por **Lados (grosso)**, **Anéis por metro** e **Ladrilhos em volta**.
5. Veja o resultado no **Preview** e as mensagens em **Problemas**.

## Como usar

No arquivo `.askrgarden` e nas ferramentas do MCP este node se chama `bark_mesher`. Uma ligação só une portas que levam o mesmo tipo de valor: veja [Como o grafo funciona](../building/graph.md).

| Porta | Sentido | Leva | O que faz |
| --- | --- | --- | --- |
| `skeleton` | entrada | `skeleton` | Caules a transformar em malha. |
| `material` | entrada (opcional) | `material` | Material da casca. |
| `mesh` | saída | `mesh` | Malha da casca. |

## Principal {#main}

| Ajuste | Padrão | Faixa | O que faz |
| --- | --- | --- | --- |
| **Nome da malha** `mesh_name` | `"bark"` | — | Nome da malha nos arquivos exportados. |
| **Lados (fino)** `radial_segments_min` | `4` | `3 … 64` | Lados em volta dos caules mais finos. |
| **Lados (grosso)** `radial_segments_max` | `12` | `3 … 64` | Lados em volta do tronco. |
| **Queda dos lados** `radial_falloff` | `0.5` | `0.1 … 3` | Com que rapidez caules mais finos perdem lados: 0.5 = devagar; 1 = junto com o raio. |
| **Anéis por metro** `length_resolution` | `3` | `0.2 … 50` | Anéis ao longo de cada caule por metro (os pontos originais sempre ficam). |
| **Ladrilhos em volta** `uv_tiles_around` | `0` | `0 … 32` | Ladrilhos da textura em volta de cada caule; 0 = automático pelo raio e pelo ladrilho do material. |
| **Variação de UV** `uv_offset_jitter` | `1` | `0 … 1` | Deslocamento aleatório de UV por caule para esconder repetições. |
| **Fechar pontas** `caps` | `true` | — | Fecha a ponta de cada tubo. |
| **Níveis** `levels` | `""` | — | Níveis do esqueleto para gerar malha, separados por vírgula (0,1,2); vazio = todos. |
| **Nós de origem** `source_nodes` | `""` | — | Só gera malha dos caules criados por estes nós, separados por vírgula; vazio = todos. |

## Forma {#shape}

| Ajuste | Padrão | Faixa | O que faz |
| --- | --- | --- | --- |
| **Relevo do tronco** `trunk_relief` | `0` | `0 … 3` | Saliências no tronco, como parte do raio; uma curva define onde ao longo do tronco. Aceita ± variação ou uma curva. |
| **Saliências em volta** `trunk_relief_lumps` | `3` | `1 … 16` | Quantas saliências dão a volta no tronco. |
| **Alargamento da raiz** `root_flare` | `0` | `0 … 12` | Quanto o tronco alarga no chão, como parte do raio. |
| **Altura do alargamento** `root_flare_height` | `0.25` | `0 … 1` | Parte do tronco em que o alargamento some. |
| **Aperto do alargamento** `root_flare_pinch` | `0.5` | `0 … 1` | 0 = largo em toda a volta; 1 = só cristas estreitas aparecem. |
| **Cristas do alargamento** `root_flare_ridges` | `3` | `1 … 16` | Quantas cristas dão a volta no pé do tronco. |
| **Emenda dos galhos** `weld` | `0` | `0 … 2` | Abre o pé de cada galho sobre a casca de onde ele sai, este tanto de raios do galho além dele; 0 = desligado. |
| **Emendar acima de** `weld_above` | `0.1` | `0 … 1` | Galhos mais finos que esta parte do tronco não são emendados. |

## LODs {#lod}

| Ajuste | Padrão | Faixa | O que faz |
| --- | --- | --- | --- |
| **Corte de caules no LOD** `lod_stem_power` | `1` | `0.2 … 4` | LODs menores mantêm detalhe^potência dos caules, os mais grossos primeiro. |

## Avançado {#advanced}

| Ajuste | Padrão | Faixa | O que faz |
| --- | --- | --- | --- |
| **Sortear de novo** `seed_offset` | `0` | `0 … 1000000` | Muda só o sorteio deste node; os outros nodes mantêm o resultado. |

## Relacionados

- [Materiais e texturas](../building/materials.md)
- [LODs e dados de vento](../building/lods-and-wind.md)
- [Regra do raio](./radius-rule.md)
- [Saída da árvore](./tree-output.md)
- [Todos os nodes](./index.md)
