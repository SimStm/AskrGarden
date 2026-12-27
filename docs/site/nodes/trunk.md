# Trunk

Grows the stems that come out of the ground (one trunk or several).

![Trunk: effect of its settings on the tree](/images/renders/trunk-lean.png)

## TL;DR

1. Drag **Trunk** from **Nodes** to the **Graph**.
2. Link its `skeleton` output to **Branches**.
3. In **Properties**, start with **Height**, **Base radius** and **Stems**.
4. Look at the result in the **Preview** and at the messages in **Problems**.

## How to use

In the `.askrgarden` file and in the MCP tools this node is `trunk`. A link only joins ports that carry the same type of value: see [How the graph works](../building/graph.md).

| Port | Direction | Carries | What it does |
| --- | --- | --- | --- |
| `skeleton` | output | `skeleton` | The trunk stems. |

## Main {#main}

| Setting | Default | Range | What it does |
| --- | --- | --- | --- |
| **Placement** `placement` | `"ring"` | `ring`, `saved` | ring = around the centre; saved = where an imported file had them. |
| **Stems** `count` | `1` | `1 … 12` | How many stems grow from the ground. |
| **Height** `length` | `8` | `0.1 … 80` | Length of each trunk stem in meters. Takes ± variance or a curve. |
| **Base radius** `base_radius` | `0.25` | `0.005 … 4` | Radius at the ground, in meters. Takes ± variance or a curve. |
| **Tip radius** `tip_radius_ratio` | `0.15` | `0 … 1` | Radius at the top as a fraction of the base radius. |
| **Radius profile** `radius_profile` | `[]` | — | [position 0-1, multiplier] points that shape the base radius along the stem; empty = straight taper to the tip radius. |
| **Segments** `segments` | `16` | `2 … 200` | Points along the stem; more follow curves better. |
| **Lean** `lean_angle` | `0` | `0 … 80` | Lean from vertical, in degrees. Takes ± variance or a curve. |
| **Lean direction** `lean_direction` | `0` | `-360 … 360` | Compass direction of the lean, in degrees. |
| **Wobble** `wobble` | `0.08` | `0 … 1` | How much the stem wanders sideways. |
| **Wobble frequency** `wobble_frequency` | `0.25` | `0 … 5` | Wobble waves per meter. |
| **Root flare** `flare` | `0.6` | `0 … 4` | Extra radius at the very base (0.6 = 60% wider). |
| **Flare height** `flare_height` | `0.6` | `0.01 … 10` | Height in meters over which the flare fades out. |

## Several stems {#multi-stem}

| Setting | Default | Range | What it does |
| --- | --- | --- | --- |
| **Spread** `spread` | `0.3` | `0 … 10` | With several stems: distance of each base from the centre, meters. |
| **Spread angle** `spread_angle` | `12` | `0 … 80` | With several stems: extra outward lean, degrees. |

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
- [Branches](./branches.md)
- [All nodes](./index.md)
