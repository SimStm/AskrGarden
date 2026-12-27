# Leaf mesher

Turns leaf placements into cards (quads, crossed quads or your own card mesh).

![Leaf mesher: effect of its settings on the tree](/images/renders/leaf-shape.png)

## TL;DR

1. Drag **Leaf mesher** from **Nodes** to the **Graph**.
2. Link the output of **Leaves** to its `foliage` input.
3. Link its `mesh` output to **Tree output**.
4. In **Properties**, start with **Card**, **Fold** and **Normals**.
5. Look at the result in the **Preview** and at the messages in **Problems**.

## How to use

In the `.askrgarden` file and in the MCP tools this node is `leaf_mesher`. A link only joins ports that carry the same type of value: see [How the graph works](../building/graph.md).

| Port | Direction | Carries | What it does |
| --- | --- | --- | --- |
| `foliage` | input | `foliage` | Leaf placements. |
| `material` | input (optional) | `material` | Leaf material. |
| `custom_card` | input (optional) | `mesh` | Optional card mesh: x across, y up from the base, z normal; height 1. |
| `mesh` | output | `mesh` | Leaf mesh. |

## Main {#main}

| Setting | Default | Range | What it does |
| --- | --- | --- | --- |
| **Mesh name** `mesh_name` | `"leaves"` | — | Name of the mesh in exported files. |
| **Card** `card` | `"quad"` | `quad`, `cross`, `custom` | quad = one plane; cross = two crossed planes; custom = the connected mesh. |
| **Pivot** `pivot` | `"base"` | `base`, `center` | Where the card attaches: its base or its centre. |
| **Normals** `normals` | `"crown"` | `flat`, `crown` | flat = card normal; crown = blended toward the crown's outside for soft shading. |
| **Crown blend** `crown_amount` | `0.6` | `0 … 1` | How much crown normals replace card normals. |
| **Columns** `subdiv_x` | `1` | `1 … 8` | Quads across each card (quad and cross cards; custom meshes are left as they are). Raised to 2 when fold is set and to 4 when cup is set. |
| **Rows** `subdiv_y` | `1` | `1 … 8` | Quads along each card's length. Raised to at least 3 when curl, twist or shape variation is set. |
| **Fold** `fold` | `0` | `-1 … 1` | V-fold along the midrib: the sides lift toward the card normal (about 60 degrees per side at 1; negative folds the other way). Needs 2 columns; a single column is raised to 2. |
| **Curl** `curl` | `0` | `-1 … 1` | Bends the card along its length as an arc, tip toward the normal (up to 90 degrees at 1). Rows are raised to at least 3. |
| **Cup** `cup` | `0` | `-1 … 1` | Bends the card across its width as a smooth arc (a rounder fold, up to 120 degrees in total). Columns are raised to at least 4. |
| **Twist** `twist` | `0` | `-1 … 1` | Twists the card around its midrib from base to tip (up to 90 degrees at the tip). Rows are raised to at least 3. |
| **Shape variation** `shape_jitter` | `0` | `0 … 1` | Random per-leaf variation of fold, curl, cup and twist (seeded, so builds are repeatable). Lower LODs use fewer subdivisions and clusters stay flat. |
| **Bend along stem** `bend_along_stem` | `false` | — | Bend custom cards along the stem each grows on, from base to tip (like a palm frond). |

## LODs {#lod}

| Setting | Default | Range | What it does |
| --- | --- | --- | --- |
| **Clusters below** `cluster_below` | `0.15` | `0 … 1` | LODs with detail below this merge leaves into few large cards. |

## Advanced {#advanced}

| Setting | Default | Range | What it does |
| --- | --- | --- | --- |
| **Re-roll** `seed_offset` | `0` | `0 … 1000000` | Changes this node's random stream only; every other node keeps its result. |

## Related

- [Leaves and leaf shape](../building/leaves.md)
- [LODs and wind data](../building/lods-and-wind.md)
- [Leaves](./leaves.md)
- [Tree output](./tree-output.md)
- [All nodes](./index.md)
