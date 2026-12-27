# Knots

Adds burls and knot bumps to the selected stems.

## TL;DR

1. Drag **Knots** from **Nodes** to the **Graph**.
2. Link the output of **Trunk** to its `skeleton` input.
3. Link its `mesh` output to **Tree output**.
4. In **Properties**, start with **Stems**, **Count** and **Size**.
5. Look at the result in the **Preview** and at the messages in **Problems**.

## How to use

In the `.askrgarden` file and in the MCP tools this node is `knots`. A link only joins ports that carry the same type of value: see [How the graph works](../building/graph.md).

| Port | Direction | Carries | What it does |
| --- | --- | --- | --- |
| `skeleton` | input | `skeleton` | Stems that carry the knots. |
| `material` | input (optional) | `material` | Bark material. |
| `mesh` | output | `mesh` | Knots mesh. |

## Main {#main}

| Setting | Default | Range | What it does |
| --- | --- | --- | --- |
| **Stems** `select` | `"level_0"` | `newest_level`, `all`, `not_trunk`, `level_0`, `level_1`, `level_2`, `level_3`, `level_4` | Which stems carry knots. |
| **Count** `count` | `4` | `0 … 64` | Knot bumps per selected stem. |
| **Start** `range_start` | `0.15` | `0 … 1` | Where the knots start on the stem (0 base, 1 tip). |
| **End** `range_end` | `0.85` | `0 … 1` | Where the knots end on the stem. |
| **Size** `size` | `1` | `0.1 … 3` | Bump radius as a multiplier of the local stem radius. |
| **Height** `height` | `0.7` | `0.1 … 3` | How far each bump protrudes, as a multiplier of its radius. |
| **Sides** `segments` | `8` | `3 … 24` | Sides around each bump. |
| **Source node** `source_node` | `""` | — | Only stems grown by this node id carry knots; empty = any. |

## Advanced {#advanced}

| Setting | Default | Range | What it does |
| --- | --- | --- | --- |
| **Saved positions** `saved` | `[]` | — | Places kept from an imported file: stem, then x, y, z in meters. They replace the count and the range. |
| **Re-roll** `seed_offset` | `0` | `0 … 1000000` | Changes this node's random stream only; every other node keeps its result. |

## Related

- [Materials and textures](../building/materials.md)
- [Trunk](./trunk.md)
- [Tree output](./tree-output.md)
- [All nodes](./index.md)
