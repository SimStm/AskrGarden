# Leaves

Places leaf cards on the selected stems.

![Leaves: effect of its settings on the tree](/images/renders/leaves-count.png)

## TL;DR

1. Drag **Leaves** from **Nodes** to the **Graph**.
2. Link the output of **Branches** to its `skeleton` input.
3. Link its `foliage` output to **Leaf mesher**.
4. In **Properties**, start with **Count**, **Size** and **Start**.
5. Look at the result in the **Preview** and at the messages in **Problems**.

## How to use

In the `.askrgarden` file and in the MCP tools this node is `leaves`. A link only joins ports that carry the same type of value: see [How the graph works](../building/graph.md).

| Port | Direction | Carries | What it does |
| --- | --- | --- | --- |
| `skeleton` | input | `skeleton` | Stems that carry leaves. |
| `parents` | input (optional) | `foliage` | Leaves that carry these leaves, when placement is on_leaves. |
| `foliage` | output | `foliage` | Leaf placements. |

## Main {#main}

| Setting | Default | Range | What it does |
| --- | --- | --- | --- |
| **Grow on** `select` | `"newest_level"` | `newest_level`, `all`, `not_trunk`, `level_0`, `level_1`, `level_2`, `level_3`, `level_4` | Which stems carry leaves. |
| **Source node** `source_node` | `""` | — | Only use stems grown by this node id; empty = any. |
| **Placement** `placement` | `"random"` | `spiral`, `alternate`, `opposite`, `whorled`, `random`, `saved`, `on_leaves` | How leaves are spread along a stem; random uses a low-discrepancy sequence; saved = as imported; on_leaves = on the anchors of other leaves. |
| **Count** `count` | `10` | `0 … 500` | Leaves per stem (used when density is 0). Takes ± variance or a curve. |
| **Density** `density` | `0` | `0 … 500` | Leaves per meter of stem; overrides count when above 0. |
| **Start** `range_start` | `0.2` | `0 … 1` | Where leaves start on the stem. |
| **End** `range_end` | `1` | `0 … 1` | Where leaves end on the stem. |
| **Size** `size` | `{"value": 0.35, "variance": 0.08}` | `0.005 … 10` | Card height, meters. Takes ± variance or a curve. |
| **Angle** `angle` | `55` | `0 … 180` | Angle between leaf and stem, degrees. Takes ± variance or a curve. |
| **Facing** `orientation` | `"face_up"` | `follow_stem`, `face_up`, `face_out`, `posed` | follow_stem keeps the stem in the card plane; face_up turns cards to the sky; face_out away from the stem; posed starts square to the stem and applies the Pose values. |
| **Tilt jitter** `tilt` | `25` | `0 … 90` | Random turn of each card around its own axis, degrees. |
| **Atlas variants** `atlas_variants` | `[1.0]` | — | Weight of each atlas region (one number per region of the leaf material). |
| **Tip cluster** `tip_cluster` | `2` | `0 … 30` | Extra leaves at the tip of each stem. |
| **Room between leaves** `spacing` | `0` | `0 … 2` | Above 0, leaves closer to each other than this part of their size are thinned out: fewer cards inside each other, same crown. 0 keeps them all. |
| **Keep out of the bark** `clear_of_bark` | `false` | — | Leaves whose middle is inside another branch or the trunk are left out. |

## Shape {#shape}

| Setting | Default | Range | What it does |
| --- | --- | --- | --- |
| **Fold** `fold` | `0` | `-3 … 3` | Bends the card across its width as an arc; 1 is a full circle per card height. Takes ± variance or a curve. |
| **Curl** `curl` | `0` | `-3 … 3` | Bends the card along its length as an arc; 1 is a full circle. Takes ± variance or a curve. |
| **Twist** `twist` | `0` | `-8 … 8` | Twists the card from base to tip, in quarter turns. Takes ± variance or a curve. |
| **Card width** `card_width` | `1` | `0.01 … 10` | Factor on the card's width. Takes ± variance or a curve. |
| **Card length** `card_length` | `1` | `0.01 … 10` | Factor on the card's length. Takes ± variance or a curve. |

## Leaf pose {#pose}

| Setting | Default | Range | What it does |
| --- | --- | --- | --- |
| **Turn to the sky** `to_sky` | `0` | `-2 … 2` | How far the card face turns to the sky before the other turns: 0 = not at all, 1 = fully. Used when facing is posed. Takes ± variance or a curve. |
| **Fold to the sky** `sky_fold` | `0` | `-2 … 2` | Lifts each side of the stem toward the sky, like a twig folded in V. Used when facing is posed. Takes ± variance or a curve. |
| **Face the tip** `face` | `0` | `-720 … 720` | Turns the card around its own length, mirrored on the two sides of the stem, degrees. Used when facing is posed. Takes ± variance or a curve. |
| **Turn to the stem** `to_stem` | `0` | `-2 … 2` | How far the card face turns to where the stem points. Used when facing is posed. Takes ± variance or a curve. |
| **Level** `level` | `0` | `-2 … 2` | Rolls the card around its own length until it lies flat to the sky: 1 = fully. Used when facing is posed. Takes ± variance or a curve. |
| **Pitch** `pitch` | `0` | `-720 … 720` | Lifts the tip of the card, degrees. Used when facing is posed. Takes ± variance or a curve. |
| **Yaw** `yaw` | `0` | `-720 … 720` | Turns the card in its own plane, away from the stem tip, degrees. Used when facing is posed. Takes ± variance or a curve. |
| **Spin** `spin` | `0` | `-720 … 720` | Turns the card around its own length at the end, mirrored on the two sides, degrees. Used when facing is posed. Takes ± variance or a curve. |
| **Sink** `sink` | `0` | `-10 … 10` | Moves the card into the stem, meters; negative moves it out. Used when facing is posed. Takes ± variance or a curve. |

## Advanced {#advanced}

| Setting | Default | Range | What it does |
| --- | --- | --- | --- |
| **Anchors** `anchors` | `[]` | — | Places on the parent leaf where these leaves grow (placement on_leaves): x, y on the card and the direction x, y. The card is 1 high and starts at y = 0. |
| **Saved positions** `saved` | `[]` | — | Attachment points kept from an imported file, used when placement is saved: parent, then x, y, z in meters. |
| **Saved draws** `saved_draws` | `[]` | — | Numbers drawn by the program the file came from, used when placement is saved: the name of a param, then one number in 0-1 per saved row, in place of this node's own draws. |
| **Re-roll** `seed_offset` | `0` | `0 … 1000000` | Changes this node's random stream only; every other node keeps its result. |

## Related

- [Leaves and leaf shape](../building/leaves.md)
- [Seasons](../building/seasons.md)
- [Branches](./branches.md)
- [Leaf mesher](./leaf-mesher.md)
- [All nodes](./index.md)
