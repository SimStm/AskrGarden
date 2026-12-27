# Material PBR

Texturas e fatores de um material (casca ou folhas). Pode ser preenchido por um manifesto do PBRGenerator.

![Material PBR: efeito dos ajustes na árvore](/images/renders/textured.png)

## TL;DR

1. Arraste **Material PBR** de **Nodes** para o **Grafo**.
2. Ligue a saída `material` a **Malha da casca**.
3. Em **Propriedades**, comece por **Mapa de cor**, **Alpha** e **Tamanho do ladrilho**.
4. Veja o resultado no **Preview** e as mensagens em **Problemas**.

## Como usar

No arquivo `.askrgarden` e nas ferramentas do MCP este node se chama `pbr_material`. Uma ligação só une portas que levam o mesmo tipo de valor: veja [Como o grafo funciona](../building/graph.md).

| Porta | Sentido | Leva | O que faz |
| --- | --- | --- | --- |
| `material` | saída | `material` | O material. |

## Principal {#main}

| Ajuste | Padrão | Faixa | O que faz |
| --- | --- | --- | --- |
| **Nome** `name` | `""` | — | Nome do material nos arquivos exportados (vazio = id do node). |
| **Manifesto do PBRGenerator** `pbrgen_manifest` | — | — | Um &lt;prefixo&gt;_manifest.json do PBRGenerator; preenche todos os slots com espaço de cor e convenção do normal. |
| **Cor** `base_color_factor` | `[1.0, 1.0, 1.0, 1.0]` | — | Multiplicador RGBA (linear); a cor quando não há textura. |
| **Rugosidade** `roughness_factor` | `1` | `0 … 1` | Multiplicador da rugosidade. |
| **Metálico** `metallic_factor` | `0` | `0 … 1` | Multiplicador do metálico. |
| **Força do normal** `normal_scale` | `1` | `0 … 4` | Força do mapa de normal. |
| **Força da oclusão** `occlusion_strength` | `1` | `0 … 1` | Quanto o mapa de oclusão escurece. |
| **Alpha** `alpha_mode` | `"opaque"` | `opaque`, `mask` | opaque para casca; mask recorta as folhas no limite. |
| **Limite do alpha** `alpha_cutoff` | `0.5` | `0 … 1` | Alpha abaixo disso é recortado. |
| **Dois lados** `double_sided` | `false` | — | Desenha as duas faces (folhas). |
| **Tamanho do ladrilho** `tile_size_m` | `1` | `0.01 … 100` | Tamanho real de um ladrilho da textura em metros (casca: define a densidade de UV). |
| **Ladrilho do manifesto** `tile_size_from_manifest` | `true` | — | Usa o tamanho físico do ladrilho do manifesto quando houver. |
| **Regiões do atlas** `atlas` | `[[0.0, 0.0, 1.0, 1.0]]` | — | Regiões de folha [u0, v0, u1, v1] na textura (v para baixo, glTF); a base da folha fica em v1. |
| **Recortes das folhas** `cutouts` | `[]` | — | A malha do cartão de cada região do atlas: um contorno justo na folha, para desenhar menos espaço vazio. Desenhado no painel Recorte e malha do espaço Materiais. Vale para cartões quad e cross. |
| **Translucência** `translucency_factor` | `0` | `0 … 1` | Quanta luz atravessa (folhas). |

## Texturas {#textures}

| Ajuste | Padrão | Faixa | O que faz |
| --- | --- | --- | --- |
| **Mapa de cor** `base_color` | — | — | Cor base (sRGB); o alpha recorta as folhas. |
| **Mapa de opacidade** `opacity` | — | — | Cobertura quando o alpha não está na cor base (branco = sólido). |
| **Mapa normal** `normal` | — | — | Mapa de normal em espaço tangente; informe a convenção (opengl ou directx). |
| **Mapa de rugosidade** `roughness` | — | — | Rugosidade, 1 = áspero (um mapa de smoothness com invert: true). |
| **Mapa metálico** `metallic` | — | — | Metálico, quase sempre vazio em árvores. |
| **Mapa de oclusão** `occlusion` | — | — | Oclusão de ambiente, branco = aberto. |
| **Mapa de altura** `height` | — | — | Altura, branco = alto (16 bits mantidos). |
| **Mapa de translucidez** `translucency` | — | — | Luz que atravessa a folha (cor x quantidade). |
| **Máscara de cor** `tint_mask` | — | — | Onde a variação de cor por instância age (branco = total). |
| **Mapa de emissão** `emissive` | — | — | Luz emitida (sRGB), raramente usada. |

## Estações {#season}

| Ajuste | Padrão | Faixa | O que faz |
| --- | --- | --- | --- |
| **Folhas por estação** `seasons` | `{}` | — | Como estas folhas ficam em cada estação: outra cor ou imagem, e quantas folhas sobram. A estação gerada é escolhida na vista 3D ou na saída da árvore. |

## Avançado {#advanced}

| Ajuste | Padrão | Faixa | O que faz |
| --- | --- | --- | --- |
| **Sortear de novo** `seed_offset` | `0` | `0 … 1000000` | Muda só o sorteio deste node; os outros nodes mantêm o resultado. |

## Relacionados

- [Materiais e texturas](../building/materials.md)
- [Pacotes de texturas e PBrokkR](../building/texture-packs.md)
- [Malha da casca](./bark-mesher.md)
- [Todos os nodes](./index.md)
