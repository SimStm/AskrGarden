# Prune

Removes stems (and everything growing on them) by level, thinness, chance or a volume.

## TL;DR

1. Drag **Prune** from **Nodes** to the **Graph**.
2. Link the output of **Branches** to its `skeleton` input.
3. Link its `skeleton` output to **Radius rule**.
4. In **Properties**, start with **Stems**, **Min radius** and **Knock out**.
5. Look at the result in the **Preview** and at the messages in **Problems**.

## How to use

In the `.askrgarden` file and in the MCP tools this node is `prune`. A link only joins ports that carry the same type of value: see [How the graph works](../building/graph.md).

| Port | Direction | Carries | What it does |
| --- | --- | --- | --- |
| `skeleton` | input | `skeleton` | Stems to prune. |
| `keep_inside` | input (optional) | `volume` | Optional: stems mostly outside it are removed. |
| `skeleton` | output | `skeleton` | What is left. |

## Main {#main}

| Setting | Default | Range | What it does |
| --- | --- | --- | --- |
| **Stems** `select` | `"all"` | `newest_level`, `all`, `not_trunk`, `level_0`, `level_1`, `level_2`, `level_3`, `level_4` | Which stems may be removed. |
| **Min radius** `min_radius` | `0` | `0 … 1` | Remove stems thinner than this at the base, meters. |
| **Max level** `max_level` | `10` | `0 … 10` | Remove stems deeper than this level (0 = trunk). |
| **Knock out** `knockout` | `0` | `0 … 1` | Fraction of stems removed at random. |
| **Inside fraction** `inside_fraction` | `0.5` | `0 … 1` | With a volume: keep a stem when at least this fraction of its points is inside. |

## Advanced {#advanced}

| Setting | Default | Range | What it does |
| --- | --- | --- | --- |
| **Re-roll** `seed_offset` | `0` | `0 … 1000000` | Changes this node's random stream only; every other node keeps its result. |

## Related

- [Modifiers](../building/modifiers.md)
- [Crowns that fill a shape](../building/crown-shapes.md)
- [Branches](./branches.md)
- [Radius rule](./radius-rule.md)
- [All nodes](./index.md)
