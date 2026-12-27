# Force

Something outside the tree that pulls on the selected stems as they grow, step by step. Chain several for a more complex shape.

## TL;DR

1. Drag **Force** from **Nodes** to the **Graph**.
2. Link the output of **Branches** to its `skeleton` input.
3. Link its `skeleton` output to **Radius rule**.
4. In **Properties**, start with **Kind**, **Strength** and **Stems**.
5. Look at the result in the **Preview** and at the messages in **Problems**.

## How to use

In the `.askrgarden` file and in the MCP tools this node is `force`. A link only joins ports that carry the same type of value: see [How the graph works](../building/graph.md).

| Port | Direction | Carries | What it does |
| --- | --- | --- | --- |
| `skeleton` | input | `skeleton` | Stems to pull on. |
| `skeleton` | output | `skeleton` | The stems after the pull. |

## Main {#main}

| Setting | Default | Range | What it does |
| --- | --- | --- | --- |
| **Kind** `kind` | `"direction"` | `direction`, `magnet`, `planar`, `gnarl`, `curl` | direction = along the arrow; magnet = to a point; planar = flat, square to the arrow; gnarl = round the arrow; curl = rolls each stem over its own top face. |
| **Strength** `strength` | `1` | `-20 … 20` | Pull over the whole stem; 1 is a clear bend, negative pushes away. A curve along the stem or the parent shapes it. Takes ± variance or a curve. |
| **Direction** `direction` | `[0.0, 1.0, 0.0]` | — | The arrow used by direction, planar and gnarl. |
| **Position** `position` | `[0.0, 5.0, 0.0]` | — | The point used by magnet, meters. |
| **Stems** `select` | `"newest_level"` | `newest_level`, `all`, `not_trunk`, `level_0`, `level_1`, `level_2`, `level_3`, `level_4` | Which stems are pulled; what grows on them moves along. |
| **Source node** `source_node` | `""` | — | Only stems made by this node id; empty = any. |

## Advanced {#advanced}

| Setting | Default | Range | What it does |
| --- | --- | --- | --- |
| **Re-roll** `seed_offset` | `0` | `0 … 1000000` | Changes this node's random stream only; every other node keeps its result. |

## Related

- [Modifiers](../building/modifiers.md)
- [Branches](./branches.md)
- [Radius rule](./radius-rule.md)
- [All nodes](./index.md)
