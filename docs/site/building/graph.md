# How the graph works

A tree in AskrGarden is a **graph**: boxes (nodes) joined by links. Each node does one job. Links carry what one node made to the next one. The **Tree output** node at the end is what gets built and exported.

## TL;DR

1. Read the graph from left to right: each node receives the stems made so far and adds or changes some.
2. Link ports of the same colour. Every chain must reach the **Tree output**.
3. Use the mode switch of a field for a fixed number, a random range or a curve.
4. Change the project **Seed** for a sibling tree, or **Re-roll** one node.
5. Fix the red borders first: a yellow dashed one only says the node is not in use.

## Nodes and families {#families}

| Family | Nodes | Job |
| --- | --- | --- |
| Generators | [Trunk](../nodes/trunk.md), [Branches](../nodes/branches.md), [Space colonization](../nodes/space-colonization.md), [Volume](../nodes/volume-shape.md) | make stems |
| Modifiers | [Bend](../nodes/bend.md), [Prune](../nodes/prune.md), [Radius rule](../nodes/radius-rule.md), [Wobble](../nodes/wobble.md), [Age](../nodes/age.md) | change stems that exist |
| Foliage | [Leaves](../nodes/leaves.md) | place leaf cards on stems |
| Meshers | [Bark mesher](../nodes/bark-mesher.md), [Leaf mesher](../nodes/leaf-mesher.md), [Mesh input](../nodes/mesh-input.md) | turn stems and leaves into triangles, or bring a mesh file in |
| Materials | [PBR material](../nodes/pbr-material.md) | textures and colours |
| Output | [Tree output](../nodes/tree-output.md) | LODs, wind data, impostor, export settings; one per graph |

## What travels on a link {#value-types}

A link carries one **type** of value, and ports are coloured by type. You cannot link a skeleton output to a material input: the editor refuses it while you drag.

| Type | What it is |
| --- | --- |
| `skeleton` | every stem so far: a line with a radius at each point, its parent stem, its level and where it starts on the parent |
| `foliage` | leaf placements: position, orientation, size, atlas variant |
| `volume` | a closed shape: ellipsoid, cone, cylinder, box or a profile |
| `mesh` | triangles with normals, UVs, wind data and one material |
| `material` | a PBR material |

A port drawn as a **square** takes many links (the meshes of Tree output). A round input keeps only its newest link.

## The skeleton grows from left to right {#skeleton}

The skeleton is **cumulative**. Each generator receives the stems made so far and returns them with its own new stems added. A chain reads like the tree:

```text
Trunk ──► Branches "boughs" ──► Branches "twigs" ──► Radius rule ──► (meshers)
level 0      level 1               level 2
```

By default each generator grows on the **newest level** (the twigs grow on the boughs, not on the trunk). Change **Grow on** (`select`) to grow on all stems, on every stem but the trunk, or on one level.

Because every generator makes the same kind of stems, the rest of the pipeline never needs to know which node made a stem. A crown grown by space colonization gets the same bark, LODs and wind data as hand-placed branches.

## Numbers that vary {#varying}

Many numeric fields are marked in the reference as *takes ± variance or a curve*. In the Properties panel they have a mode switch with three forms:

| Mode | In the file | Meaning |
| --- | --- | --- |
| **Constant** | `0.5` | the same value everywhere |
| **± variance** | `{"value": 0.5, "variance": 0.1}` | a random value between 0.4 and 0.6, drawn per stem from the node's own random stream |
| **Curve** | `{"curve": [[0, 1.0], [0.6, 0.7], [1, 0.2]], "domain": "along_parent"}` | the value follows a curve; can also have a variance |

The **domain** of a curve (**Along** in the editor) says what the 0 to 1 axis means:

| Domain | Editor word | 0 → 1 means |
| --- | --- | --- |
| `along_parent` | parent | where the child starts on its parent, base to tip |
| `along_stem` | stem | the position along the stem itself |
| `level` | level | the hierarchy level |

In the curve widget, drag points, double-click to add one, right-click to remove one.

This one mechanism covers many classic needs. "Branches are longer at the base and shorter at the top" is a `length_of_parent` curve along the parent; "branches start steep and level out" is an `angle` curve.

![Bough length along the trunk: a falling curve (cone), a constant, a rising curve](/images/renders/branch-length-curve.png)

## Seeds and re-rolls {#seeds}

The project has one **seed** (**Properties → Tree**). Each node draws its random numbers from its own stream, made from the seed and the node's id. Two consequences:

- Changing the project seed gives a sibling tree: same character, different details.
- Changing one node re-rolls only that node and what is downstream of it. **Re-roll** on a node changes that node's stream only (`seed_offset`), leaving the rest of the tree as it was.

## When the tree is rebuilt {#rebuild}

Every edit sends the document to the core, after a short wait (Preferences → *Wait before rebuilding*). The core keeps a cache per node, so only the changed node and what depends on it are computed again. While a build runs, the progress bar moves, the links that reach the output are animated and each preview shows a spinner.

## Detached nodes do not break the tree {#detached}

A node that is not connected to the Tree output, directly or through other nodes, gets a **yellow dashed border**. Its problems are **warnings** ("not connected to the output"), not errors, so you can build a new part of the graph next to a working tree and connect it when it is ready. Blocking errors on connected nodes get a **red border**, are listed in **Problems**, and stop a save until they are fixed.

## Troubleshooting

| What you see | Why | Fix |
| --- | --- | --- |
| A link is refused | The two ports carry different types | Link ports of the same colour |
| An old link disappeared | A round input keeps only its newest link | Use the square port of **Tree output** for several meshes |
| The twigs grow on the trunk | **Grow on** selects the wrong stems | Set it to the newest level |
| Saving is blocked | A connected node has an error | Fix what **Problems** lists |

## Related

- [Nodes](../nodes/index.md)
- [Trunk and branches](trunk-and-branches.md)
- [Modifiers](modifiers.md)
- [Project file format](../reference/file-format.md)
