# Decals

Places patch cards on the bark of the selected stems (moss, lichen, broken bark), tangent to the surface with their normal pointing outward.

## TL;DR

1. Drag **Decals** from **Nodes** to the **Graph**.
2. Link the output of **Trunk** to its `skeleton` input.
3. Link its `foliage` output to **Leaf mesher**.
4. In **Properties**, start with **Count**, **Size** and **Tilt**.
5. Look at the result in the **Preview** and at the messages in **Problems**.

## How to use

In the `.askrgarden` file and in the MCP tools this node is `decals`. A link only joins ports that carry the same type of value: see [How the graph works](../building/graph.md).

| Port | Direction | Carries | What it does |
| --- | --- | --- | --- |
| `skeleton` | input | `skeleton` | Stems that carry the decals. |
| `foliage` | input (optional) | `foliage` | Existing leaf placements to keep and combine. |
| `foliage` | output | `foliage` | Decal placements. |

## Main {#main}

| Setting | Default | Range | What it does |
| --- | --- | --- | --- |
| **Grow on** `select` | `"level_0"` | `newest_level`, `all`, `not_trunk`, `level_0`, `level_1`, `level_2`, `level_3`, `level_4` | Which stems carry decals. |
| **Count** `count` | `6` | `0 … 500` | Decal cards per selected stem. |
| **Start** `range_start` | `0.05` | `0 … 1` | Where the decals start on the stem (0 base, 1 tip). |
| **End** `range_end` | `0.95` | `0 … 1` | Where the decals end on the stem. |
| **Size** `size` | `0.3` | `0.005 … 10` | Card length in meters; a curve along the stem shapes it. Takes ± variance or a curve. |
| **Tilt** `tilt` | `0` | `-45 … 45` | Turns each decal card in the stem's tangent plane, degrees. |
| **Atlas variants** `atlas_variants` | `[1.0]` | — | Weight of each atlas region (one number per region of the leaf material). |

## Advanced {#advanced}

| Setting | Default | Range | What it does |
| --- | --- | --- | --- |
| **Re-roll** `seed_offset` | `0` | `0 … 1000000` | Changes this node's random stream only; every other node keeps its result. |

## Related

- [Leaves and leaf shape](../building/leaves.md)
- [Trunk](./trunk.md)
- [Leaf mesher](./leaf-mesher.md)
- [All nodes](./index.md)
