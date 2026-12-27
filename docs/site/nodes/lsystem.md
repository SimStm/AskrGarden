# L-system

Grows a branching plant from a Lindenmayer system (L-system) turtle: ferns, bushes and branching trees. Symbols: F/G draw a step, f moves without drawing, + - turn, & ^ pitch, / \ roll, | turns around, [ ] start and end a branch; other letters are ignored. Based on Prusinkiewicz & Lindenmayer, The Algorithmic Beauty of Plants (1990).

## TL;DR

1. Drag **L-system** from **Nodes** to the **Graph**.
2. Link its `skeleton` output to **Bark mesher**.
3. In **Properties**, start with **Grammar**, **Iterations** and **Angle**.
4. Look at the result in the **Preview** and at the messages in **Problems**.

## How to use

In the `.askrgarden` file and in the MCP tools this node is `lsystem`. A link only joins ports that carry the same type of value: see [How the graph works](../building/graph.md).

| Port | Direction | Carries | What it does |
| --- | --- | --- | --- |
| `skeleton` | output | `skeleton` | The stems drawn by the turtle. |

## Main {#main}

| Setting | Default | Range | What it does |
| --- | --- | --- | --- |
| **Grammar** `grammar` | `"binary_tree"` | `binary_tree`, `fern`, `bush`, `custom` | Built-in grammar (binary_tree, fern, bush) or custom (uses axiom and rules). |
| **Axiom** `axiom` | `"F"` | — | Starting string, used when grammar is custom. |
| **Rules** `rules` | `"F=FF+[+F-F-F]-[-F+F+F]"` | — | Used when grammar is custom: SYMBOL=REPLACEMENT rules separated by newlines or semicolons; a later rule for the same symbol wins. |
| **Iterations** `iterations` | `3` | `1 … 7` | Rewriting steps (applies to built-in and custom grammars). |
| **Angle** `angle` | `25` | `5 … 90` | Turn angle in degrees for + - & ^ / \(applies to built-in and custom grammars). |
| **Step length** `length` | `0.5` | `0.01 … 5` | Length of one F step at depth 0, meters. |
| **Length decay** `length_decay` | `0.85` | `0.3 … 1` | Step length multiplier per bracket depth: length * length_decay^depth. |
| **Base radius** `base_radius` | `0.03` | `0.001 … 1` | Base radius of level-0 stems, meters. |
| **Radius scale** `radius_scale` | `0.65` | `0.2 … 1` | Base radius of a stem at level L is base_radius * radius_scale^L (fraction of the previous level's base radius). |
| **Tip radius** `tip_radius_ratio` | `0.15` | `0 … 1` | Radius at the tip as a fraction of the stem's base. |
| **Angle jitter** `angle_jitter` | `0` | `0 … 45` | Random extra turn degrees per + -, seeded; 0 = pure L-system. |
| **Bend up** `up_bend` | `0` | `-60 … 60` | Total bend toward the sky along each stem, degrees; 0 = raw turtle. |
| **Wobble** `wobble` | `0` | `0 … 1` | How much the stems wander sideways. |
| **Wobble frequency** `wobble_frequency` | `0.8` | `0 … 10` | Wobble waves per meter. |

## Advanced {#advanced}

| Setting | Default | Range | What it does |
| --- | --- | --- | --- |
| **Hand edits** `edits` | `[]` | — | Branches moved, hidden or drawn by hand in the 3D view, one row each; the rules still make the rest. |
| **Re-roll** `seed_offset` | `0` | `0 … 1000000` | Changes this node's random stream only; every other node keeps its result. |

## Related

- [How the graph works](../building/graph.md)
- [Trunk and branches](../building/trunk-and-branches.md)
- [Bark mesher](./bark-mesher.md)
- [All nodes](./index.md)
