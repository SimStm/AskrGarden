# PBR material

Textures and factors of one material (bark or leaves). Can be filled from a PBRGenerator manifest.

![PBR material: effect of its settings on the tree](/images/renders/textured.png)

## TL;DR

1. Drag **PBR material** from **Nodes** to the **Graph**.
2. Link its `material` output to **Bark mesher**.
3. In **Properties**, start with **Color map**, **Alpha** and **Tile size**.
4. Look at the result in the **Preview** and at the messages in **Problems**.

## How to use

In the `.askrgarden` file and in the MCP tools this node is `pbr_material`. A link only joins ports that carry the same type of value: see [How the graph works](../building/graph.md).

| Port | Direction | Carries | What it does |
| --- | --- | --- | --- |
| `material` | output | `material` | The material. |

## Main {#main}

| Setting | Default | Range | What it does |
| --- | --- | --- | --- |
| **Name** `name` | `""` | — | Material name in the exported files (empty = node id). |
| **PBRGenerator manifest** `pbrgen_manifest` | — | — | A &lt;prefix&gt;_manifest.json from PBRGenerator; fills every slot with its colour space and normal convention. |
| **Colour** `base_color_factor` | `[1.0, 1.0, 1.0, 1.0]` | — | RGBA multiplier (linear); the colour when there is no texture. |
| **Roughness** `roughness_factor` | `1` | `0 … 1` | Roughness multiplier. |
| **Metallic** `metallic_factor` | `0` | `0 … 1` | Metallic multiplier. |
| **Normal strength** `normal_scale` | `1` | `0 … 4` | Strength of the normal map. |
| **Occlusion strength** `occlusion_strength` | `1` | `0 … 1` | How much the occlusion map darkens. |
| **Alpha** `alpha_mode` | `"opaque"` | `opaque`, `mask` | opaque for bark; mask cuts leaves out at the cutoff. |
| **Alpha cutoff** `alpha_cutoff` | `0.5` | `0 … 1` | Alpha below this is cut away. |
| **Two-sided** `double_sided` | `false` | — | Render both faces (leaves). |
| **Tile size** `tile_size_m` | `1` | `0.01 … 100` | World size of one texture tile in meters (bark: sets UV density). |
| **Tile size from manifest** `tile_size_from_manifest` | `true` | — | Use the manifest's physical tile size when it has one. |
| **Atlas regions** `atlas` | `[[0.0, 0.0, 1.0, 1.0]]` | — | Leaf regions [u0, v0, u1, v1] in the texture (v down, glTF); the leaf base is at v1. |
| **Leaf cutouts** `cutouts` | `[]` | — | The mesh of the card of each atlas region: an outline that hugs the leaf, so less empty space is drawn. Drawn in the Cutout and mesh panel of the materials workspace. Quad and cross cards use it. |
| **Translucency** `translucency_factor` | `0` | `0 … 1` | How much light passes through (leaves). |

## Textures {#textures}

| Setting | Default | Range | What it does |
| --- | --- | --- | --- |
| **Color map** `base_color` | — | — | Albedo (sRGB); its alpha cuts leaves out. |
| **Opacity map** `opacity` | — | — | Coverage when the alpha is not in the base colour (white = solid). |
| **Normal map** `normal` | — | — | Tangent-space normal map; set its convention (opengl or directx). |
| **Roughness map** `roughness` | — | — | Roughness, 1 = rough (a smoothness map with invert: true). |
| **Metallic map** `metallic` | — | — | Metallic, almost always empty for trees. |
| **Occlusion map** `occlusion` | — | — | Ambient occlusion, white = open. |
| **Height map** `height` | — | — | Height, white = high (16-bit kept). |
| **Translucency map** `translucency` | — | — | Light through the leaf (colour x amount). |
| **Tint mask** `tint_mask` | — | — | Where per-instance tint applies (white = full). |
| **Emission map** `emissive` | — | — | Emitted light (sRGB), rarely used. |

## Seasons {#season}

| Setting | Default | Range | What it does |
| --- | --- | --- | --- |
| **Leaves by season** `seasons` | `{}` | — | How these leaves look in each season: another colour or picture, and the part of the leaves left. The season being built is chosen in the 3D view or in the tree output. |

## Advanced {#advanced}

| Setting | Default | Range | What it does |
| --- | --- | --- | --- |
| **Re-roll** `seed_offset` | `0` | `0 … 1000000` | Changes this node's random stream only; every other node keeps its result. |

## Related

- [Materials and textures](../building/materials.md)
- [Texture packs and PBrokkR](../building/texture-packs.md)
- [Bark mesher](./bark-mesher.md)
- [All nodes](./index.md)
