# Wobble

Adds smooth random waves along the selected stems.

## TL;DR

1. Drag **Wobble** from **Nodes** to the **Graph**.
2. Link the output of **Branches** to its `skeleton` input.
3. Link its `skeleton` output to **Radius rule**.
4. In **Properties**, start with **Amount**, **Frequency** and **Stems**.
5. Look at the result in the **Preview** and at the messages in **Problems**.

## How to use

In the `.askrgarden` file and in the MCP tools this node is `wobble`. A link only joins ports that carry the same type of value: see [How the graph works](../building/graph.md).

| Port | Direction | Carries | What it does |
| --- | --- | --- | --- |
| `skeleton` | input | `skeleton` | Stems. |
| `skeleton` | output | `skeleton` | Wobbled stems. |

## Main {#main}

| Setting | Default | Range | What it does |
| --- | --- | --- | --- |
| **Amount** `amount` | `0.03` | `0 … 0.5` | Sideways offset as a fraction of stem length. |
| **Frequency** `frequency` | `0.5` | `0 … 10` | Waves per meter. |
| **Stems** `select` | `"all"` | `newest_level`, `all`, `not_trunk`, `level_0`, `level_1`, `level_2`, `level_3`, `level_4` | Which stems wobble. |

## Advanced {#advanced}

| Setting | Default | Range | What it does |
| --- | --- | --- | --- |
| **Re-roll** `seed_offset` | `0` | `0 … 1000000` | Changes this node's random stream only; every other node keeps its result. |

## Related

- [Modifiers](../building/modifiers.md)
- [Branches](./branches.md)
- [Radius rule](./radius-rule.md)
- [All nodes](./index.md)
