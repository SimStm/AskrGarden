# O manifesto de exportação

Toda exportação grava `<name>_export.json` ao lado do modelo: uma descrição do que foi gravado e do que cada número significa. Um script de importação da engine o lê para ligar o que um formato não carrega sozinho (translucência, altura, o impostor, o significado dos canais de vento).

## TL;DR

1. Deixe o `<name>_export.json` ao lado do modelo: os pacotes das engines leem esse arquivo.
2. Leia `lods` para o tamanho na tela de cada nível e os nomes das malhas.
3. Leia `materials` e `textures` para ligar os mapas, com os espaços de cor e os canais.
4. Leia `impostor` para os valores de que o shader precisa.
5. Não edite os números à mão: exporte de novo.

## Chaves de nível superior {#keys}

| Chave | Conteúdo |
| --- | --- |
| `format`, `generator` | `"treegen-export"` e a versão do treegen |
| `name`, `species` | o nome da árvore e a etiqueta de espécie |
| `units`, `up_axis` | `"meters"`, `"+Y"` |
| `height_m`, `crown_radius_m`, `trunk_base_radius_m`, `bounds` | dados de posicionamento para ferramentas de espalhamento |
| `lods` | por LOD: índice, detalhe, tamanho de tela sugerido, triângulos, vértices, nomes das malhas |
| `wind` | o nome do layout e o significado de cada canal |
| `collision_capsules` | cápsulas ao longo do tronco e dos galhos principais: dois pontos e um raio |
| `wind_fade_distance_hint` | um lembrete para reduzir o vento a zero antes da última troca de LOD |
| `impostor` | grade, tamanho do quadro, esfera, pivô, arquivos e canais dos atlas, limites das faixas, nomes dos cartões por formato… (quando exportado) |
| `files` | todos os arquivos gravados |
| `materials` | os slots de cada material, com os arquivos de origem, espaços de cor e canais |
| `textures` | cada textura gravada: arquivo, material, slot, espaço de cor, canais empacotados, formato |
| `formats` | os formatos desta exportação |
| `variant` | classe, semente, idade e pesos desta árvore (com `--variants`; veja [Várias árvores](./variants)) |
| `leaf_instances` | por LOD: cada forma de folha, suas cópias e triângulos (com **Folhas como instâncias**) |
| `atlas` | regiões, tamanho, wrap e regra de UV (com `--atlas`) |
| `cards` | planos, tamanho do quadro, quadros de UV, azimutes, arquivos, material e notas de vento (com `--cards`) |

## Um trecho {#excerpt}

De uma exportação de `samples/broadleaf_textured.askrgarden` (abreviado):

```json
{
  "format": "treegen-export",
  "generator": "treegen 1.0.0",
  "name": "broadleaf_textured",
  "units": "meters",
  "up_axis": "+Y",
  "lods": [
    { "index": 0, "detail": 1.0, "screen_size": 0.5, "triangles": 11865, "vertices": 10803,
      "meshes": ["broadleaf_textured_LOD0_bark", "broadleaf_textured_LOD0_leaves"] },
    { "index": 1, "detail": 0.5, "screen_size": 0.225, "triangles": 3147, "vertices": 3818, "meshes": ["…"] },
    { "index": 2, "detail": 0.2, "screen_size": 0.02, "triangles": 800, "vertices": 1230, "meshes": ["…"] }
  ],
  "wind": {
    "layout": "treegen_wind_v1",
    "COLOR_0.r": "detail flutter weight, 0 near the stem, 1 at leaf edges",
    "COLOR_0.g": "phase, random per stem (per leaf on cards), 0-1",
    "COLOR_0.b": "branch bend weight, 0 at the stem base, grows to the tip",
    "COLOR_0.a": "crown ambient occlusion, darker inside",
    "TEXCOORD_1.xy": "pivot of the stem this vertex bends around: x, y (object space, meters)",
    "TEXCOORD_2.x": "pivot z",
    "TEXCOORD_2.y": "hierarchy level, normalized: 0 trunk, 1 deepest"
  },
  "textures": [
    { "file": "broadleaf_textured_bark_metallic_roughness.png", "material": "bark", "slot": "metallic_roughness",
      "color_space": "linear", "channels": { "G": "roughness", "B": "metallic" }, "format": "glb" }
  ]
}
```

Os arquivos glTF e GLB também carregam os dados da árvore em `extras.treegen` (LODs, vento, impostor), então um GLB sozinho basta para um leitor que lê extras.

## Solução de problemas

| O que você vê | Por quê | Solução |
| --- | --- | --- |
| O pacote não monta a árvore | O json não foi copiado com o modelo | Copie a pasta inteira da exportação |
| Não há a chave `impostor` | O impostor não foi exportado | Exporte com **Incluir impostor** |
| `textures` está vazia | A exportação está sem texturas | Tire o `--no-textures` |
| Você só tem o GLB | O `extras.treegen` dele leva os LODs, o vento e o impostor | Leia os extras no seu carregador |

## Relacionados

- [A janela de exportação](dialog.md)
- [Várias árvores e folhas como instâncias](variants.md)
- [Shaders de engine](../engines/shaders.md)
- [Impostores](../building/impostors.md)
