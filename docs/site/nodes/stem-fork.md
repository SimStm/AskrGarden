# Stem fork

Cuts the selected stems and splits each into several co-dominant limbs that start with continuous thickness (oaks, figs, acacias, mango).

## TL;DR

1. Drag **Stem fork** from **Nodes** to the **Graph**.
2. Link the output of **Trunk** to its `skeleton` input.
3. Link its `skeleton` output to **Branches**.
4. In **Properties**, start with **Fork height**, **Limbs** and **Spread angle**.
5. Look at the result in the **Preview** and at the messages in **Problems**.

## How to use

In the `.askrgarden` file and in the MCP tools this node is `stem_fork`. A link only joins ports that carry the same type of value: see [How the graph works](../building/graph.md).

| Port | Direction | Carries | What it does |
| --- | --- | --- | --- |
| `skeleton` | input | `skeleton` | Stems to fork. |
| `skeleton` | output | `skeleton` | Truncated stems plus the new limbs. |

## Main {#main}

| Setting | Default | Range | What it does |
| --- | --- | --- | --- |
| **Fork** `select` | `"newest_level"` | `newest_level`, `all`, `not_trunk`, `level_0`, `level_1`, `level_2`, `level_3`, `level_4` | Which stems are cut and split. |
| **Fork height** `at` | `0.65` | `0.05 … 0.99` | Where along each selected stem it forks (0 base, 1 tip). |
| **Limbs** `count` | `3` | `2 … 8` | Co-dominant limbs per fork. |
| **Spread angle** `angle` | `32` | `0 … 85` | Degrees each limb spreads from the parent direction. |
| **Length ratio** `length_ratio` | `0.9` | `0.1 … 1.5` | Limb length as a fraction of the removed upper part. |
| **Repeat decay** `decay` | `0.75` | `0.2 … 1` | Length multiplier for each repeated fork level. |
| **Repeat forks** `repeat` | `0` | `0 … 3` | Extra fork levels on the new limbs. |
| **Pipe exponent** `radius_exponent` | `2.3` | `1.5 … 3.5` | Pipe-model exponent: each limb starts with radius = parent radius at the cut times count^(-1/exponent), so parent^e = sum of limb^e. |
| **Tip radius** `tip_radius_ratio` | `0.15` | `0 … 1` | Limb tip radius as a fraction of its base radius. |
| **Bend up** `up_bend` | `12` | `-90 … 90` | Total bend toward the sky along each limb, degrees. |
| **Gravity** `gravity` | `8` | `0 … 180` | Total bend toward the ground along each limb, degrees. |
| **Twist** `twist` | `30` | `0 … 360` | Degrees the ring of limbs is rotated at each repeated fork. |
| **Wobble** `wobble` | `0.08` | `0 … 1` | How much the limbs wander sideways. |
| **Wobble frequency** `wobble_frequency` | `0.8` | `0 … 10` | Wobble waves per meter. |
| **Segments** `segments` | `6` | `1 … 60` | Points along each limb. |

## Advanced {#advanced}

| Setting | Default | Range | What it does |
| --- | --- | --- | --- |
| **Re-roll** `seed_offset` | `0` | `0 … 1000000` | Changes this node's random stream only; every other node keeps its result. |

## Related

- [Modifiers](../building/modifiers.md)
- [Trunk](./trunk.md)
- [Branches](./branches.md)
- [All nodes](./index.md)
