---
type: Change
title: Several trees in one export
description: One project exports many trees with their own seeds, in size classes (sapling, young, mature, dead), and a file that says how much of each to scatter.
tags: [change, okf, export, variants, cli, mcp, editor]
---

# Several trees in one export

A forest made of one exported tree looks like a row of clones, and making each tree by hand meant a project per seed. Now one
export writes 1 to 32 trees of the same project, in four size classes, and `<name>_variants.json` with the share of each one
inside the forest and at its edge.

- Editor: **Export > Several trees**. Command line: `--variants sapling:1,young:2,mature:3,dead:1`. Server and MCP: `variants`.
- The first mature tree is the tree in the editor; the project is never changed.
- The trees share the texture files, except with an atlas.

Rules, files and limits: [`knowledge/product/variants.md`](../../../product/variants.md).

![The size classes of one oak](../../../../docs/site/public/images/renders/variants.png)

## Checked

`tests/test_variants.py` (classes, seeds, weights, shared textures, same bytes twice), the server and the MCP tool, and pictures of
oak, spruce, palm and birch in every class.

Not checked: a scatter tool that reads the weights; none is part of AskrGarden yet.

Affected repository: AskrGarden.
