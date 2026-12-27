# Fronds

Places paired leaflet cards along the selected stems (pairs) or one whole card per stem stretched and bent along it (spine), like a palm, fern or grass leaf.

## TL;DR

1. Drag **Fronds** from **Nodes** to the **Graph**.
2. Link the output of **Branches** to its `skeleton` input.
3. Link its `foliage` output to **Leaf mesher**.
4. In **Properties**, start with **Style**, **Pairs** and **Size**.
5. Look at the result in the **Preview** and at the messages in **Problems**.

## How to use

In the `.askrgarden` file and in the MCP tools this node is `fronds`. A link only joins ports that carry the same type of value: see [How the graph works](../building/graph.md).

| Port | Direction | Carries | What it does |
| --- | --- | --- | --- |
| `skeleton` | input | `skeleton` | Stems that carry the fronds. |
| `foliage` | input (optional) | `foliage` | Existing leaf placements to keep and combine. |
| `foliage` | output | `foliage` | Leaflet placements. |

## Main {#main}

| Setting | Default | Range | What it does |
| --- | --- | --- | --- |
| **Grow on** `select` | `"newest_level"` | `newest_level`, `all`, `not_trunk`, `level_0`, `level_1`, `level_2`, `level_3`, `level_4` | Which stems carry fronds. |
| **Style** `style` | `"pairs"` | `pairs`, `spine` | pairs = paired leaflet cards; spine = one whole card per selected stem, stretched along it and bent with it (a palm or fern frond). |
| **Source node** `source_node` | `""` | — | Only use stems grown by this node id; empty = any. |
| **Pairs** `pairs` | `12` | `0 … 200` | Leaflet pairs per selected stem (0 = no leaflets); pairs style only. Takes ± variance or a curve. |
| **Start** `range_start` | `0.08` | `0 … 0.99` | Where the leaflets start on the stem (0 base, 1 tip). |
| **End** `range_end` | `1` | `0.01 … 1` | Where the leaflets end on the stem (pairs style; spine always covers the whole stem). |
| **Size** `size` | `{"value": 0.5, "variance": 0.08}` | `0.005 … 10` | Pairs style: leaflet length (card height) in meters; spine style: multiplier of the stem length (1 = the card spans the whole stem). A curve along the stem shapes the frond. Takes ± variance or a curve. |
| **Angle** `angle` | `60` | `0 … 120` | Degrees between each leaflet and the stem direction. Takes ± variance or a curve. |
| **Angle jitter** `angle_jitter` | `8` | `0 … 45` | Random extra degrees per leaflet. |
| **Droop** `droop` | `0.25` | `0 … 1` | Bends each leaflet toward the ground. |
| **Tip leaflet** `tip_leaf` | `false` | — | Adds one leaflet card at the stem tip continuing forward. |
| **Atlas variants** `atlas_variants` | `[1.0]` | — | Weight of each atlas region (one number per region of the leaf material). |

## Shape {#shape}

| Setting | Default | Range | What it does |
| --- | --- | --- | --- |
| **Fold** `fold` | `0` | `-2 … 2` | Lifts both halves of the frond about its stem, like a V: 1 closes them. A curve runs from base to tip. Spine style only. Takes ± variance or a curve. |
| **Roll** `roll` | `0` | `-8 … 8` | Turns the frond around its stem, in half turns. A curve from 0 to a value twists it from base to tip. Spine style only. Takes ± variance or a curve. |
| **Turn** `turn` | `0` | `-720 … 720` | Turns the whole frond around its stem, degrees. Spine style only. Takes ± variance or a curve. |
| **Width** `width` | `1` | `0.01 … 10` | Factor on the frond's width. A curve runs from base to tip. Spine style only. Takes ± variance or a curve. |
| **Curl** `curl` | `0` | `-8 … 8` | Rolls both halves up toward the top face, in turns. A curve runs from the middle to the edge. Spine style only. Takes ± variance or a curve. |
| **Hang** `hang` | `0` | `-40 … 40` | Pulls both halves to the ground as they leave the stem; negative lifts them. A curve runs from the middle to the edge. Spine style only. Takes ± variance or a curve. |
| **Covers from** `cover_start` | `0` | `-1 … 1` | Where the frond starts on its stem; below 0, behind it. Spine style only. |
| **Covers to** `cover_end` | `1` | `0 … 1` | Where the frond ends on its stem. Spine style only. |
| **Mirrored** `mirror` | `0` | `0 … 1` | Share of the fronds drawn mirrored, for variety. Spine style only. |

## Advanced {#advanced}

| Setting | Default | Range | What it does |
| --- | --- | --- | --- |
| **Steps** `steps` | `19` | `1 … 60` | Straight pieces from the middle of the frond to its edge that curl and hang turn. Spine style only. |
| **Reach** `reach` | `0` | `0 … 10` | Distance from the middle over which curl and hang grow, in frond lengths; 0 = half the card's width. Spine style only. |
| **Only these stems** `saved` | `[]` | — | Which of the chosen stems carry a frond, counted from 0; empty = all of them. Spine style only. |
| **Saved draws** `saved_draws` | `[]` | — | Numbers drawn by the program the file came from, used when placement is saved: the name of a param, then one number in 0-1 per saved row, in place of this node's own draws. |
| **Re-roll** `seed_offset` | `0` | `0 … 1000000` | Changes this node's random stream only; every other node keeps its result. |

## Related

- [Leaves and leaf shape](../building/leaves.md)
- [Branches](./branches.md)
- [Leaf mesher](./leaf-mesher.md)
- [All nodes](./index.md)
