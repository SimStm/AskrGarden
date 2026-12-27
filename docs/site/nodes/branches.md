# Branches

Grows child stems on the selected stems: placement, angle, length and radius may vary along the parent.

![Branches: effect of its settings on the tree](/images/renders/branch-angle.png)

## TL;DR

1. Drag **Branches** from **Nodes** to the **Graph**.
2. Link the output of **Trunk** to its `parent` input.
3. Link its `skeleton` output to **Radius rule**.
4. In **Properties**, start with **Count**, **Angle** and **Length of parent**.
5. Look at the result in the **Preview** and at the messages in **Problems**.

## How to use

In the `.askrgarden` file and in the MCP tools this node is `branches`. A link only joins ports that carry the same type of value: see [How the graph works](../building/graph.md).

| Port | Direction | Carries | What it does |
| --- | --- | --- | --- |
| `parent` | input | `skeleton` | Stems to grow on. |
| `skeleton` | output | `skeleton` | Input plus the new stems. |

## Main {#main}

| Setting | Default | Range | What it does |
| --- | --- | --- | --- |
| **Grow on** `select` | `"newest_level"` | `newest_level`, `all`, `not_trunk`, `level_0`, `level_1`, `level_2`, `level_3`, `level_4` | Which stems receive children (default: the newest level). |
| **Source node** `source_node` | `""` | — | Only grow on stems made by this node id; empty = any. |
| **Placement** `placement` | `"spiral"` | `spiral`, `alternate`, `opposite`, `whorled`, `random`, `saved` | spiral = golden angle; alternate; opposite pairs; whorled rings; random; saved = as imported. |
| **Count** `count` | `12` | `0 … 500` | Children per parent stem (used when density is 0). Takes ± variance or a curve. |
| **Density** `density` | `0` | `0 … 200` | Children per meter of parent; overrides count when above 0. |
| **Per whorl** `per_whorl` | `3` | `2 … 12` | Children per ring when placement is whorled. |
| **Start** `range_start` | `0.3` | `0 … 1` | Where children start on the parent (0 base, 1 tip). |
| **End** `range_end` | `0.95` | `0 … 1` | Where children end on the parent. |
| **Position jitter** `position_jitter` | `0.3` | `0 … 1` | Random shift of each child along the parent. |
| **Angle** `angle` | `50` | `0 … 180` | Angle between child and parent, degrees. Takes ± variance or a curve. |
| **Roll jitter** `roll_jitter` | `15` | `0 … 180` | Random turn around the parent, degrees. |
| **Length** `length` | `0` | `0 … 60` | Absolute part of the child length, meters. Takes ± variance or a curve. |
| **Length of parent** `length_of_parent` | `0.4` | `0 … 3` | Part of the child length as a fraction of the parent length. Takes ± variance or a curve. |
| **Shorter near tip** `limit_to_parent_rest` | `true` | — | Limit children near the parent tip to the parent length left above them. |
| **Radius ratio** `radius_ratio` | `0.55` | `0 … 2` | Child base radius as a fraction of the parent radius where it starts. Takes ± variance or a curve. |
| **Radius** `radius` | `0` | `0 … 4` | Fixed part of the child base radius, meters, added to the ratio. Takes ± variance or a curve. |
| **Tip radius** `tip_radius_ratio` | `0.15` | `0 … 1` | Child tip radius as a fraction of its base radius. |
| **Radius profile** `radius_profile` | `[]` | — | [position 0-1, multiplier] points that shape the base radius along the stem; empty = straight taper to the tip radius. |
| **Bend up** `up_bend` | `15` | `-180 … 180` | Total bend toward the sky along the child, degrees. Takes ± variance or a curve. |
| **Gravity** `gravity` | `10` | `0 … 180` | Total bend toward the ground along the child, degrees. Takes ± variance or a curve. |
| **Wobble** `wobble` | `0.12` | `0 … 1` | How much children wander sideways. |
| **Wobble frequency** `wobble_frequency` | `0.8` | `0 … 10` | Wobble waves per meter. |
| **Segments** `segments` | `8` | `1 … 100` | Points along each child. |
| **Min radius** `min_radius` | `0` | `0 … 1` | Children thinner than this at their base are not grown. |
| **Room around** `clearance` | `0` | `0 … 2` | Above 0, a branch that comes closer than this to another one is left out: the older stays, then the thicker. 0 lets branches cross. |
| **Fork tips** `split_tip` | `0` | `0 … 1` | Chance that a child forks into two short stems at its tip. |

## Shape {#shape}

| Setting | Default | Range | What it does |
| --- | --- | --- | --- |
| **Ball radius** `ball_radius` | `0` | `0 … 3` | Above 0, children stop on a ball around their parent instead of having a length of their own; a fraction of the parent length. |
| **Ball position** `ball_position` | `0.75` | `0 … 1` | Where the middle of the ball is on the parent (0 base, 1 tip). |
| **Ball fill** `ball_fill` | `1` | `0.05 … 1.5` | Part of the way to the ball that children fill; leave room for what grows on them. |

## Advanced {#advanced}

| Setting | Default | Range | What it does |
| --- | --- | --- | --- |
| **Stubby stems stay thick** `stubby` | `0` | `0 … 10` | Above 0, stems that are short for their radius lose less of it toward the tip; 1 = the full effect. Needs a radius profile. |
| **Saved positions** `saved` | `[]` | — | Attachment points kept from an imported file, used when placement is saved: parent, then x, y, z in meters. |
| **Saved draws** `saved_draws` | `[]` | — | Numbers drawn by the program the file came from, used when placement is saved: the name of a param, then one number in 0-1 per saved row, in place of this node's own draws. |
| **Hand edits** `edits` | `[]` | — | Branches moved, hidden or drawn by hand in the 3D view, one row each; the rules still make the rest. |
| **Re-roll** `seed_offset` | `0` | `0 … 1000000` | Changes this node's random stream only; every other node keeps its result. |

## Related

- [Trunk and branches](../building/trunk-and-branches.md)
- [Edit single branches](../building/hand-editing.md)
- [Trunk](./trunk.md)
- [Radius rule](./radius-rule.md)
- [All nodes](./index.md)
