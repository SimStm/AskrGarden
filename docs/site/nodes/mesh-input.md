# Mesh input

Reads a GLB, glTF, OBJ or FBX mesh: a custom leaf card, a fruit, or a reference.

## TL;DR

1. Drag **Mesh input** from **Nodes** to the **Graph**.
2. Link its `mesh` output to **Leaf mesher**.
3. In **Properties**, start with **File** and **Scale**.
4. Look at the result in the **Preview** and at the messages in **Problems**.

## How to use

In the `.askrgarden` file and in the MCP tools this node is `mesh_input`. A link only joins ports that carry the same type of value: see [How the graph works](../building/graph.md).

| Port | Direction | Carries | What it does |
| --- | --- | --- | --- |
| `material` | input (optional) | `material` | Material to use. |
| `mesh` | output | `mesh` | The mesh (all parts joined). |

## Main {#main}

| Setting | Default | Range | What it does |
| --- | --- | --- | --- |
| **File** `path` | — | — | Mesh file relative to the project. |
| **Scale** `scale` | `1` | `0.0001 … 1000` | Multiplies positions. |
| **Mesh name** `mesh_name` | `""` | — | Name in exported files (empty = file name). |

## Advanced {#advanced}

| Setting | Default | Range | What it does |
| --- | --- | --- | --- |
| **Re-roll** `seed_offset` | `0` | `0 … 1000000` | Changes this node's random stream only; every other node keeps its result. |

## Related

- [Leaves and leaf shape](../building/leaves.md)
- [Leaf mesher](./leaf-mesher.md)
- [All nodes](./index.md)
