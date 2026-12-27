# Age

The same tree when it was younger: shorter and thinner, without the branches that were not born yet. Put it after the last branches and before the leaves.

![Age: effect of its settings on the tree](/images/renders/age.png)

## TL;DR

1. Drag **Age** from **Nodes** to the **Graph**.
2. Link the output of **Branches** to its `skeleton` input.
3. Link its `skeleton` output to **Leaves**.
4. In **Properties**, start with **Age**, **Thickness** and **Crown rises**.
5. Look at the result in the **Preview** and at the messages in **Problems**.

## How to use

In the `.askrgarden` file and in the MCP tools this node is `age`. A link only joins ports that carry the same type of value: see [How the graph works](../building/graph.md).

| Port | Direction | Carries | What it does |
| --- | --- | --- | --- |
| `skeleton` | input | `skeleton` | The grown tree. |
| `skeleton` | output | `skeleton` | The tree at that age. |

## Main {#main}

| Setting | Default | Range | What it does |
| --- | --- | --- | --- |
| **Age** `age` | `0.5` | `0.02 … 1` | 0 = just sprouted, 1 = as the other nodes made it. |
| **Height first** `height_first` | `0.6` | `0.1 … 1` | Part of its life a stem takes to get its full length; after it, only the thickness grows. |
| **Thickness** `thickness` | `1` | `0.2 … 3` | How late stems thicken: above 1 a young tree is more slender. |
| **Crown rises** `crown_rises` | `0.8` | `0 … 1` | 0 = branches appear where they will stay, 1 = they are there from the start and climb with the trunk. |

## Advanced {#advanced}

| Setting | Default | Range | What it does |
| --- | --- | --- | --- |
| **Re-roll** `seed_offset` | `0` | `0 … 1000000` | Changes this node's random stream only; every other node keeps its result. |

## Related

- [Growth stages: from sapling to tree](../tutorials/4-growth-stages.md)
- [Modifiers](../building/modifiers.md)
- [Branches](./branches.md)
- [Leaves](./leaves.md)
- [All nodes](./index.md)
