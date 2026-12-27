# Tree output

What gets built and exported: the meshes, the LOD chain, wind data and the impostor. A graph has only one.

![Tree output: effect of its settings on the tree](/images/renders/lods.png)

## TL;DR

1. Drag **Tree output** from **Nodes** to the **Graph**.
2. Link the output of **Bark mesher** to its `meshes` input.
3. In **Properties**, start with **LODs**, **Wind data** and **Impostor**.
4. Look at the result in the **Preview** and at the messages in **Problems**.

## How to use

In the `.askrgarden` file and in the MCP tools this node is `tree_output`. A link only joins ports that carry the same type of value: see [How the graph works](../building/graph.md).

| Port | Direction | Carries | What it does |
| --- | --- | --- | --- |
| `meshes` | input (takes many links) | `mesh` | Meshes of the tree. |

## Main {#main}

| Setting | Default | Range | What it does |
| --- | --- | --- | --- |
| **Name** `name` | `"tree"` | — | Base name of exported files and meshes. |
| **Species tag** `species` | `""` | — | Free tag written into the export metadata (for scatter tools). |
| **Season** `season` | `"none"` | `none`, `spring`, `summer`, `autumn`, `winter` | Season the tree is built and exported in. Each leaf material says how it looks in it. |

## LODs {#lod}

| Setting | Default | Range | What it does |
| --- | --- | --- | --- |
| **LODs** `lods` | `[1.0, 0.5, 0.2]` | — | Detail fraction of each LOD, from 1.0 (everything) down. |
| **Switch sizes** `lod_screen_sizes` | `[]` | — | Screen height fraction where each LOD ends (empty = suggested). |

## Engine {#engine}

| Setting | Default | Range | What it does |
| --- | --- | --- | --- |
| **Wind data** `wind_data` | `true` | — | Write wind data in vertex colour and UV2/UV3 (layout treegen_wind_v1). |
| **Merge by material** `merge_by_material` | `true` | — | One mesh part per material in each LOD. |
| **Leaves as instances** `leaf_instances` | `false` | — | GLB, glTF and USD files keep each leaf shape once, with the list of places where it is drawn, instead of every leaf as triangles. For leaves with many triangles, in engines that draw instances. The program that opens the file must know the extension EXT_mesh_gpu_instancing (glTF) or PointInstancer (USD). |
| **Shadow proxies** `shadow_proxy` | `false` | — | Also write a cheaper shadow-casting mesh per LOD. |
| **Collision capsules** `collision` | `true` | — | Write trunk and bough capsules into the export metadata. |
| **Saved capsules** `collision_saved` | `[]` | — | Capsules written instead of the measured ones, one row each: x, y, z of both ends and the radius, in meters. An imported file fills it. Empty = measured from the trunk and boughs. |

## How the tree answers the wind {#wind}

| Setting | Default | Range | What it does |
| --- | --- | --- | --- |
| **Whole tree: distance** `wind_sway` | `3` | `0 … 30` | How far the top of the tree leans in a full wind, in degrees. |
| **Whole tree: frequency** `wind_sway_speed` | `0.25` | `0.02 … 3` | Swings of the whole tree per second. Tall trees swing slowly, small plants fast. |
| **Branches: distance** `wind_branch` | `12` | `0 … 60` | How far the tip of a branch bends about its base in a full wind, in degrees. |
| **Branches: frequency** `wind_branch_speed` | `0.6` | `0.02 … 5` | Swings of a branch per second; thinner levels go a little faster. |
| **Branches: independence** `wind_independence` | `0.35` | `0 … 1` | 0 = every branch bends straight along the wind; 1 = each one goes its own way. |
| **Leaves: tremble** `wind_flutter` | `0.03` | `0 … 0.3` | How far leaf edges move up and down in a full wind, in metres. |
| **Leaves: frequency** `wind_flutter_speed` | `2.5` | `0.1 … 12` | Leaf movements per second. |
| **Leaves: swing** `wind_twist` | `0` | `0 … 0.3` | How far leaf edges swing sideways, within the plane of the leaf, in metres. |

## Impostor {#impostor}

| Setting | Default | Range | What it does |
| --- | --- | --- | --- |
| **Impostor** `impostor` | — | — | Octahedral impostor: the tree photographed from many directions into one atlas, drawn far away as a single card that picks and blends the nearest views. It replaces thousands of triangles with a few. Each field below has its own explanation. |

Fields of **Impostor**:

| Setting | Default | Range | What it does |
| --- | --- | --- | --- |
| **Export the impostor** `enabled` | `false` | — | Adds the impostor as the last LOD of every export (atlases, and the card in GLB/glTF). The preview can bake and show it even with this off. |
| **Views per side** `grid` | `8` | `6`, `8`, `12`, `16` | The tree is photographed from grid x grid directions: 8 = 64 views. More views = smoother change as the camera moves and leaves that break less; the atlas grows with it. 16 at 256 px looks better than 8 at 512 px, in the same memory. 12 has no smaller copies for the distance (mip maps), so it can shimmer. |
| **Directions covered** `layout` | `"hemi"` | `hemi`, `full` | hemi: only from the horizon up, right for anything standing on the ground (all views are useful). full: the whole sphere, also from below, for objects seen from any side (half the views point up). |
| **Pixels per view** `frame_px` | `256` | `128`, `256`, `384`, `512`, `1024` | Side of each view in the atlas. The atlas is grid x this: 8 x 256 = 2048 px. 512 is much sharper up close but takes about four times longer to bake and four times the memory. |
| **Normal + depth size** `normal_scale` | `0.5` | `0.25`, `0.5`, `1` | Size of the normal and depth atlas relative to the colour atlas: 0.5 = half the side (a quarter of the memory). Lighting and parallax come from it; 1 is sharper. |
| **Card strips** `strips` | `8` | `1`, `2`, `4`, `8` | The card is cut into this many horizontal strips, each as wide as the tree at that height, so the engine draws fewer empty pixels. 8 strips = 16 triangles; 1 = a plain square of 2 triangles. |
| **LOD photographed** `source_lod` | `0` | `0 … 8` | Which LOD of the tree is rendered into the views. 0 = the most detailed. |
| **Mask atlas** `extra_maps` | `false` | — | Also writes a mask atlas (R ambient occlusion, G roughness, B translucency) for engine shaders that use it. |

## Bones {#bones}

| Setting | Default | Range | What it does |
| --- | --- | --- | --- |
| **Export bones** `bones` | `false` | — | Also export a skeleton and the weight of each vertex (GLB, glTF and FBX), for engines that move the tree with physics or animation. The wind shader does not need it. |
| **Down to level** `bone_levels` | `1` | `0 … 4` | Deepest level of branches with bones of their own: 0 = only the trunk. The rest follows the place it grows on. |
| **Bones per branch** `bones_per_stem` | `3` | `1 … 12` | Bones on the longest stem; shorter ones get fewer. |
| **At most** `bones_max` | `64` | `2 … 256` | Bones in the whole tree; the biggest branches get theirs first. |

## Advanced {#advanced}

| Setting | Default | Range | What it does |
| --- | --- | --- | --- |
| **Re-roll** `seed_offset` | `0` | `0 … 1000000` | Changes this node's random stream only; every other node keeps its result. |

## Related

- [LODs and wind data](../building/lods-and-wind.md)
- [Impostors](../building/impostors.md)
- [Formats compared](../export/index.md)
- [Bark mesher](./bark-mesher.md)
- [All nodes](./index.md)
