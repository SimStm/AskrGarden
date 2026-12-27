# Radius rule

Rebuilds every radius from the tips down with the pipe model, so parents are as thick as their children need.

![Radius rule: effect of its settings on the tree](/images/renders/radius-exponent.png)

## TL;DR

1. Drag **Radius rule** from **Nodes** to the **Graph**.
2. Link the output of **Branches** to its `skeleton` input.
3. Link its `skeleton` output to **Leaves**.
4. In **Properties**, start with **Exponent**, **Min tip radius** and **Root flare**.
5. Look at the result in the **Preview** and at the messages in **Problems**.

## How to use

In the `.askrgarden` file and in the MCP tools this node is `radius_rule`. A link only joins ports that carry the same type of value: see [How the graph works](../building/graph.md).

| Port | Direction | Carries | What it does |
| --- | --- | --- | --- |
| `skeleton` | input | `skeleton` | Stems. |
| `skeleton` | output | `skeleton` | Stems with new radii. |

## Main {#main}

| Setting | Default | Range | What it does |
| --- | --- | --- | --- |
| **Method** `method` | `"pipe"` | `pipe`, `keep` | pipe = thickness from the children; keep = the thickness each generator gave. |
| **Exponent** `exponent` | `2.3` | `1.5 … 3.5` | 2 = da Vinci's rule; 2-3 in practice. Higher makes parents thinner. |
| **Min tip radius** `min_tip_radius` | `0.004` | `0.0005 … 0.2` | Smallest radius at any tip, meters. |
| **Taper** `taper` | `1` | `0.05 … 4` | Multiplier along each stem (use a curve over along_stem). Takes ± variance or a curve. |
| **Root flare** `flare` | `0` | `0 … 4` | Extra radius at the base of trunk stems. |
| **Flare height** `flare_height` | `0.6` | `0.01 … 10` | Height over which the flare fades, meters. |
| **Scale** `scale` | `1` | `0.05 … 10` | Multiplies every radius at the end. |

## Advanced {#advanced}

| Setting | Default | Range | What it does |
| --- | --- | --- | --- |
| **Re-roll** `seed_offset` | `0` | `0 … 1000000` | Changes this node's random stream only; every other node keeps its result. |

## Related

- [Modifiers](../building/modifiers.md)
- [Trunk and branches](../building/trunk-and-branches.md)
- [Branches](./branches.md)
- [Leaves](./leaves.md)
- [All nodes](./index.md)
