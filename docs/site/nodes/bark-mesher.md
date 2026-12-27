# Bark mesher

Turns stems into bark tubes with tiling UVs (whole tiles around, true length along).

## TL;DR

1. Drag **Bark mesher** from **Nodes** to the **Graph**.
2. Link the output of **Radius rule** to its `skeleton` input.
3. Link its `mesh` output to **Tree output**.
4. In **Properties**, start with **Sides (thick)**, **Rings per meter** and **Tiles around**.
5. Look at the result in the **Preview** and at the messages in **Problems**.

## How to use

In the `.askrgarden` file and in the MCP tools this node is `bark_mesher`. A link only joins ports that carry the same type of value: see [How the graph works](../building/graph.md).

| Port | Direction | Carries | What it does |
| --- | --- | --- | --- |
| `skeleton` | input | `skeleton` | Stems to mesh. |
| `material` | input (optional) | `material` | Bark material. |
| `mesh` | output | `mesh` | Bark mesh. |

## Main {#main}

| Setting | Default | Range | What it does |
| --- | --- | --- | --- |
| **Mesh name** `mesh_name` | `"bark"` | — | Name of the mesh in exported files. |
| **Sides (thin)** `radial_segments_min` | `4` | `3 … 64` | Sides around the thinnest stems. |
| **Sides (thick)** `radial_segments_max` | `12` | `3 … 64` | Sides around the trunk. |
| **Sides falloff** `radial_falloff` | `0.5` | `0.1 … 3` | How fast thinner stems lose sides: 0.5 = slowly; 1 = in step with their radius. |
| **Rings per meter** `length_resolution` | `3` | `0.2 … 50` | Rings along each stem per meter (original points are always kept). |
| **Tiles around** `uv_tiles_around` | `0` | `0 … 32` | Texture tiles around each stem; 0 = automatic from the radius and the material tile size. |
| **UV jitter** `uv_offset_jitter` | `1` | `0 … 1` | Random UV offset per stem to hide repeats. |
| **Close tips** `caps` | `true` | — | Close the tip of each tube. |
| **Levels** `levels` | `""` | — | Skeleton levels to mesh, comma separated (0,1,2); empty = all. |
| **Source nodes** `source_nodes` | `""` | — | Only mesh stems made by these node ids, comma separated; empty = all. |

## Shape {#shape}

| Setting | Default | Range | What it does |
| --- | --- | --- | --- |
| **Trunk relief** `trunk_relief` | `0` | `0 … 3` | Lumps on the trunk, as a share of its radius; a curve sets where along the trunk. Takes ± variance or a curve. |
| **Relief lumps** `trunk_relief_lumps` | `3` | `1 … 16` | How many lumps go around the trunk. |
| **Root flare** `root_flare` | `0` | `0 … 12` | How much wider the trunk gets at the ground, as a share of its radius. |
| **Flare height** `root_flare_height` | `0.25` | `0 … 1` | Part of the trunk where the flare fades out. |
| **Flare pinch** `root_flare_pinch` | `0.5` | `0 … 1` | 0 = wide all around; 1 = only narrow ridges stand out. |
| **Flare ridges** `root_flare_ridges` | `3` | `1 … 16` | How many ridges go around the foot of the trunk. |
| **Branch weld** `weld` | `0` | `0 … 2` | Opens the foot of each branch onto the bark it leaves from, this many branch radii past it; 0 = off. |
| **Weld above** `weld_above` | `0.1` | `0 … 1` | Branches thinner than this share of the trunk are not welded. |

## LODs {#lod}

| Setting | Default | Range | What it does |
| --- | --- | --- | --- |
| **LOD stem drop** `lod_stem_power` | `1` | `0.2 … 4` | Lower LODs keep detail^power of the stems, thickest first. |

## Advanced {#advanced}

| Setting | Default | Range | What it does |
| --- | --- | --- | --- |
| **Re-roll** `seed_offset` | `0` | `0 … 1000000` | Changes this node's random stream only; every other node keeps its result. |

## Related

- [Materials and textures](../building/materials.md)
- [LODs and wind data](../building/lods-and-wind.md)
- [Radius rule](./radius-rule.md)
- [Tree output](./tree-output.md)
- [All nodes](./index.md)
