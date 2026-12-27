# Cap

Closes and flares the tips of the selected stems with a small dome (optional collar below the rim).

## TL;DR

1. Drag **Cap** from **Nodes** to the **Graph**.
2. Link the output of **Trunk** to its `skeleton` input.
3. Link its `mesh` output to **Tree output**.
4. In **Properties**, start with **Stems**, **Size** and **Height**.
5. Look at the result in the **Preview** and at the messages in **Problems**.

## How to use

In the `.askrgarden` file and in the MCP tools this node is `cap`. A link only joins ports that carry the same type of value: see [How the graph works](../building/graph.md).

| Port | Direction | Carries | What it does |
| --- | --- | --- | --- |
| `skeleton` | input | `skeleton` | Stems whose tips get a cap. |
| `material` | input (optional) | `material` | Bark material. |
| `mesh` | output | `mesh` | Cap mesh. |

## Main {#main}

| Setting | Default | Range | What it does |
| --- | --- | --- | --- |
| **Stems** `select` | `"level_0"` | `newest_level`, `all`, `not_trunk`, `level_0`, `level_1`, `level_2`, `level_3`, `level_4` | Which stems get a cap. |
| **Size** `size` | `1` | `0.05 … 5` | Cap radius as a multiplier of the stem tip radius (base radius if the tip is a point). |
| **Height** `height` | `0.8` | `0 … 4` | Dome height as a multiplier of the cap radius. |
| **Lip height** `lip_height` | `0` | `0 … 2` | Collar height below the rim, as a multiplier of the cap radius (0 = none). |
| **Lip thickness** `lip_thickness` | `0` | `0 … 2` | Collar widening as a fraction of the cap radius. |
| **Slope** `slope` | `0` | `0 … 1` | Flattens the dome: 0 = hemisphere-like, 1 = flatter cone-like. |
| **Sides** `segments` | `8` | `3 … 24` | Sides around each cap. |
| **Rings** `rings` | `4` | `1 … 8` | Bands from the rim to the top; 1 = a plain cone. |
| **Closed bottom** `bottom` | `true` | — | Closes the underside. Turn it off on stem ends, where nobody sees it. |
| **Source node** `source_node` | `""` | — | Only cap stems grown by this node id; empty = any. |

## Advanced {#advanced}

| Setting | Default | Range | What it does |
| --- | --- | --- | --- |
| **Only these stems** `saved` | `[]` | — | Which of the chosen stems get a cap, counted from 0; empty = all of them. |
| **Re-roll** `seed_offset` | `0` | `0 … 1000000` | Changes this node's random stream only; every other node keeps its result. |

## Related

- [Materials and textures](../building/materials.md)
- [Trunk](./trunk.md)
- [Tree output](./tree-output.md)
- [All nodes](./index.md)
