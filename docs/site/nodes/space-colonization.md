# Space colonization

Grows branches toward points scattered in a volume, competing for space (Runions et al. 2007).

![Space colonization: effect of its settings on the tree](/images/renders/colonization-attractors.png)

## TL;DR

1. Drag **Space colonization** from **Nodes** to the **Graph**.
2. Link the output of **Trunk** to its `skeleton` input.
3. Link its `skeleton` output to **Radius rule**.
4. In **Properties**, start with **Attractors**, **Step** and **Kill radius**.
5. Look at the result in the **Preview** and at the messages in **Problems**.

## How to use

In the `.askrgarden` file and in the MCP tools this node is `space_colonization`. A link only joins ports that carry the same type of value: see [How the graph works](../building/graph.md).

| Port | Direction | Carries | What it does |
| --- | --- | --- | --- |
| `skeleton` | input | `skeleton` | Stems to start from. |
| `volume` | input | `volume` | Where the crown may grow. |
| `skeleton` | output | `skeleton` | Input plus the grown branches. |

## Main {#main}

| Setting | Default | Range | What it does |
| --- | --- | --- | --- |
| **Attractors** `attractors` | `800` | `10 … 20000` | Points scattered in the volume; more gives denser crowns. |
| **Step** `step` | `0.3` | `0.02 … 5` | Length of each new segment (D), meters. |
| **Influence radius** `influence_radius` | `6` | `1 … 50` | How far an attractor pulls, in multiples of the step. |
| **Kill radius** `kill_radius` | `1.5` | `0.5 … 20` | An attractor this close to a branch is used up, in multiples of the step. |
| **Bias direction** `bias` | `[0.0, 1.0, 0.0]` | — | Direction added to every growth step. |
| **Bias strength** `bias_strength` | `0.2` | `0 … 5` | Weight of the bias direction. |
| **Max iterations** `max_iterations` | `200` | `1 … 5000` | Upper limit of growth steps. |
| **Start from** `start_from` | `"newest_level"` | `newest_level`, `all`, `not_trunk`, `level_0`, `level_1`, `level_2`, `level_3`, `level_4` | Stems whose points may sprout branches. |
| **Start at** `start_at` | `0.5` | `0 … 1` | Only points above this fraction of each start stem may sprout. |
| **Pipe exponent** `grow_radius_by` | `2.3` | `1.5 … 3.5` | Pipe model exponent: parent radius^e = sum of child radius^e (2 to 3). |
| **Tip radius** `tip_radius` | `0.008` | `0.0005 … 0.2` | Radius of the finest twigs, meters. |

## Advanced {#advanced}

| Setting | Default | Range | What it does |
| --- | --- | --- | --- |
| **Hand edits** `edits` | `[]` | — | Branches moved, hidden or drawn by hand in the 3D view, one row each; the rules still make the rest. |
| **Re-roll** `seed_offset` | `0` | `0 … 1000000` | Changes this node's random stream only; every other node keeps its result. |

## Related

- [Crowns that fill a shape](../building/crown-shapes.md)
- [Trunk](./trunk.md)
- [Radius rule](./radius-rule.md)
- [All nodes](./index.md)
