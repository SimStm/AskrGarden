# Fins

Places flat fin cards along the selected stems, hugging and sticking out around them (palm trunks, frills).

## TL;DR

1. Drag **Fins** from **Nodes** to the **Graph**.
2. Link the output of **Trunk** to its `skeleton` input.
3. Link its `foliage` output to **Leaf mesher**.
4. In **Properties**, start with **Count**, **Size** and **Stick out angle**.
5. Look at the result in the **Preview** and at the messages in **Problems**.

## How to use

In the `.askrgarden` file and in the MCP tools this node is `fins`. A link only joins ports that carry the same type of value: see [How the graph works](../building/graph.md).

| Port | Direction | Carries | What it does |
| --- | --- | --- | --- |
| `skeleton` | input | `skeleton` | Stems that carry the fins. |
| `foliage` | input (optional) | `foliage` | Existing leaf placements to keep and combine. |
| `foliage` | output | `foliage` | Fin placements. |

## Main {#main}

| Setting | Default | Range | What it does |
| --- | --- | --- | --- |
| **Grow on** `select` | `"level_0"` | `newest_level`, `all`, `not_trunk`, `level_0`, `level_1`, `level_2`, `level_3`, `level_4` | Which stems carry fins. |
| **Count** `count` | `12` | `1 … 500` | Fin cards per selected stem. |
| **Start** `range_start` | `0.05` | `0 … 1` | Where the fins start on the stem (0 base, 1 tip). |
| **End** `range_end` | `0.95` | `0 … 1` | Where the fins end on the stem. |
| **Size** `size` | `0.25` | `0.005 … 10` | Card length (along the stem) in meters; a curve along the stem shapes it. Takes ± variance or a curve. |
| **Stick out angle** `angle` | `45` | `0 … 180` | Tilt of each fin out from the stem surface, degrees (0 = flat against the stem, 90 = sticking straight out). |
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
