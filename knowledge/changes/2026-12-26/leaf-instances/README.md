---
type: Change
title: Leaves as instances in GLB, glTF and USD
description: An export option that writes each leaf shape once with the list of its places, instead of every leaf as triangles.
tags: [change, okf, export, gltf, usd, instancing, leaves]
---

# Leaves as instances in GLB, glTF and USD

Engines that draw instances do not need the thousands of copies of one leaf that a tree file holds. With **Leaves as instances**
in the Tree output node (off by default), GLB and glTF use `EXT_mesh_gpu_instancing` and USD a `PointInstancer`. The broadleaf
sample goes from 1.37 MB to 0.83 MB with leaves of two triangles; leaves with more triangles save more.

Each copy carries its own wind data. FBX and OBJ have no such thing and say so; a tree with bones keeps its leaves in the mesh.

The format and what counts as the same shape: [`knowledge/product/leaf-instances.md`](../../../product/leaf-instances.md).
The new parameter added one line to each sample and library file.

## Checked

`tests/test_leaf_instances.py`: the copies rebuild every vertex of the mesh; three.js reads the same bounds and vertex count from
both files; AskrGarden imports the file again.

Not checked: an engine that draws these files, and the USD file with OpenUSD's own tools.

Affected repository: AskrGarden.
