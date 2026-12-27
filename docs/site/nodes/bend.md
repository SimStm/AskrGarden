# Bend

Bends the selected stems toward a direction, more toward their tips.

## TL;DR

1. Drag **Bend** from **Nodes** to the **Graph**.
2. Link the output of **Branches** to its `skeleton` input.
3. Link its `skeleton` output to **Radius rule**.
4. In **Properties**, start with **Toward**, **Strength** and **Stems**.
5. Look at the result in the **Preview** and at the messages in **Problems**.

## How to use

In the `.askrgarden` file and in the MCP tools this node is `bend`. A link only joins ports that carry the same type of value: see [How the graph works](../building/graph.md).

| Port | Direction | Carries | What it does |
| --- | --- | --- | --- |
| `skeleton` | input | `skeleton` | Stems to bend. |
| `skeleton` | output | `skeleton` | Bent stems. |

## Main {#main}

| Setting | Default | Range | What it does |
| --- | --- | --- | --- |
| **Toward** `direction` | `"gravity"` | `gravity`, `up`, `sun`, `custom` | gravity (down), up, sun (up and slightly sideways) or a custom vector. |
| **Custom direction** `custom_direction` | `[1.0, 0.0, 0.0]` | — | Used when Toward is custom. |
| **Strength** `strength` | `20` | `-180 … 180` | Bend angle at the tip, degrees; a curve along the stem shapes it. Takes ± variance or a curve. |
| **Stems** `select` | `"newest_level"` | `newest_level`, `all`, `not_trunk`, `level_0`, `level_1`, `level_2`, `level_3`, `level_4` | Which stems bend. |

## Advanced {#advanced}

| Setting | Default | Range | What it does |
| --- | --- | --- | --- |
| **Re-roll** `seed_offset` | `0` | `0 … 1000000` | Changes this node's random stream only; every other node keeps its result. |

## Related

- [Modifiers](../building/modifiers.md)
- [Branches](./branches.md)
- [Radius rule](./radius-rule.md)
- [All nodes](./index.md)
