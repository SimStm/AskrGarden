---
type: Change
title: Askr Forest, tens of thousands of trees in Unity
description: A component that draws the trees of Terrains and parent objects in bulk, with levels that dissolve by distance, on the graphics card or with plain instancing, plus grass that dissolves at its draw distance.
tags: [change, okf, unity, forest, lod, instancing, terrain, grass]
---

# Askr Forest, tens of thousands of trees in Unity

A Terrain makes one call per tree, and its levels pop. The renderer that solved this in a real scene with 47 000 trees is now
part of the package, without the ties to that scene, and with a second way to draw where the graphics card picks the levels.

- **`AskrForest`** (`GameObject > AskrGarden > Askr Forest`): Terrains and parent objects as sources, levels by distance, shadows from
  lighter meshes, picking in the Scene view, automatic rebuild, debug colours, gizmos, counts and a map.
- **Dissolve by distance** (`AskrFade.hlsl`) in the package's shaders and graphs. No shader copies and no extra variants.
- **`AskrGpuForest`** gets `crossFadeBand`, turns of trees that lean and shadows from a mesh.
- **Grass and small plants**: `_FadeOut` in the vegetation material.

How it works and when to use it: [`knowledge/product/unity-shaders.md`](../../../product/unity-shaders.md#forests).

![The levels in the debug view](../../../../docs/site/public/images/unity/forest-levels.png)

## Checked

`AskrCheck.Bulk` and `AskrCheck.Forest`, Unity 6000.6, URP 17.6, Direct3D 12, in the editor:

| | Graphics card | Plain instancing |
| --- | --- | --- |
| script per frame, 40 000 trees painted on a Terrain | 0.22 ms | 0.92 ms |
| blocks of the picture that jump while the levels move, hard switch | 381 | 383 |
| the same with the dissolve | 1 | 1 |

- Both ways cover the same pixels (0.13 of 255 apart without shadows) and match trees drawn by their own LOD Groups. The closest
  trees cast the shadow of the mesh that is seen; beyond them shadows come from a lighter mesh.
- The Terrain stops drawing its own trees while the component is on. Reading 40 000 trees takes 0.05 s.
- Grass dissolves before its distance as a mesh and as a Terrain detail.

HDRP 17.6 (`AskrCheck.MatchHdrp`): `AskrForest` uses plain instancing with the graphs, matches the LOD Groups (0.03 of 255) and
dissolves between levels.

A build, on Vulkan: `../unity-versions/README.md`. Not checked: picking, automatic rebuild and the gizmos by hand.

Affected repository: AskrGarden.
