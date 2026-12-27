# Nodes

Every node of AskrGarden has its own page, with what it receives, what it gives and all of its settings. The names are the ones the editor shows.

## TL;DR

1. Find the node by its family in the tables below, or by its name in the search box.
2. Read **TL;DR** on its page for the usual links and the first settings to change.
3. In the editor, click the info button beside a field to read the same explanation.
4. In a terminal, run `askrgarden-cli nodes -v` for the same list.

## Growth {#generators}

| Node | What it does |
| --- | --- |
| [Trunk](./trunk.md) | Grows the stems that come out of the ground (one trunk or several). |
| [Branches](./branches.md) | Grows child stems on the selected stems: placement, angle, length and radius may vary along the parent. |
| [Space colonization](./space-colonization.md) | Grows branches toward points scattered in a volume, competing for space (Runions et al. 2007). |
| [L-system](./lsystem.md) | Grows a branching plant from a Lindenmayer system (L-system) turtle: ferns, bushes and branching trees. Symbols: F/G draw a step, f moves without drawing, + - turn, & ^ pitch, / \ roll, \| turns around, [ ] start and end a branch; other letters are ignored. Based on Prusinkiewicz & Lindenmayer, The Algorithmic Beauty of Plants (1990). |
| [Volume](./volume-shape.md) | A closed shape used by space colonization (where branches may grow) and by prune. |

## Forces and shape {#modifiers}

| Node | What it does |
| --- | --- |
| [Bend](./bend.md) | Bends the selected stems toward a direction, more toward their tips. |
| [Prune](./prune.md) | Removes stems (and everything growing on them) by level, thinness, chance or a volume. |
| [Radius rule](./radius-rule.md) | Rebuilds every radius from the tips down with the pipe model, so parents are as thick as their children need. |
| [Wobble](./wobble.md) | Adds smooth random waves along the selected stems. |
| [Stem fork](./stem-fork.md) | Cuts the selected stems and splits each into several co-dominant limbs that start with continuous thickness (oaks, figs, acacias, mango). |
| [Age](./age.md) | The same tree when it was younger: shorter and thinner, without the branches that were not born yet. Put it after the last branches and before the leaves. |
| [Force](./force.md) | Something outside the tree that pulls on the selected stems as they grow, step by step. Chain several for a more complex shape. |

## Foliage {#foliage}

| Node | What it does |
| --- | --- |
| [Leaves](./leaves.md) | Places leaf cards on the selected stems. |
| [Fronds](./fronds.md) | Places paired leaflet cards along the selected stems (pairs) or one whole card per stem stretched and bent along it (spine), like a palm, fern or grass leaf. |
| [Fins](./fins.md) | Places flat fin cards along the selected stems, hugging and sticking out around them (palm trunks, frills). |
| [Decals](./decals.md) | Places patch cards on the bark of the selected stems (moss, lichen, broken bark), tangent to the surface with their normal pointing outward. |

## Mesh and detail {#meshers}

| Node | What it does |
| --- | --- |
| [Bark mesher](./bark-mesher.md) | Turns stems into bark tubes with tiling UVs (whole tiles around, true length along). |
| [Leaf mesher](./leaf-mesher.md) | Turns leaf placements into cards (quads, crossed quads or your own card mesh). |
| [Mesh input](./mesh-input.md) | Reads a GLB, glTF, OBJ or FBX mesh: a custom leaf card, a fruit, or a reference. |
| [Cap](./cap.md) | Closes and flares the tips of the selected stems with a small dome (optional collar below the rim). |
| [Knots](./knots.md) | Adds burls and knot bumps to the selected stems. |

## Materials {#materials}

| Node | What it does |
| --- | --- |
| [PBR material](./pbr-material.md) | Textures and factors of one material (bark or leaves). Can be filled from a PBRGenerator manifest. |

## Output {#output}

| Node | What it does |
| --- | --- |
| [Tree output](./tree-output.md) | What gets built and exported: the meshes, the LOD chain, wind data and the impostor. |

## Related

- [How the graph works](../building/graph.md)
- [Project file format](../reference/file-format.md)
- [Command line](../reference/cli.md)
