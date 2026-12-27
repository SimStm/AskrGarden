---
type: Change
title: A dense wood draws faster in Unity
description: AskrGpuForest draws the closest level first, so hidden leaves are not lit.
tags: [change, okf, unity, urp, forest, performance]
---

# A dense wood draws faster in Unity

Inside a dense wood the time goes to near leaves drawn over each other. `AskrGpuForest` (and so `AskrForest` in URP) now draws the
closest level first. URP sorts calls by the centre of their bounds, so each level has a box whose centre lies where it begins.

| 40 000 trees, dense wood, 2560 × 1440, RTX 3060 Ti, time per frame | before | now |
| --- | --- | --- |
| MSAA 4x | 27.4 ms | 17.3 ms |
| no MSAA | 22.1 ms | 13.9 ms |

Without MSAA, *Depth Priming Mode* **Forced** in the Universal Renderer saves more; the guide says so.

## Checked

Unity 6000.6, URP 17.6, Direct3D 12, in the editor without a window (the table). `AskrCheck.Forest`: the same pixels as GameObjects.

In Play Mode in an open Editor window, the same machine and resolution, walking through the wood (impostors 16 × 256, time of the
graphics card per frame):

| | time |
| --- | --- |
| Terrain alone, a LOD Group per tree, MSAA 4x | 23.6 ms |
| Askr Forest, MSAA 4x | 15.9 ms |
| Askr Forest, no MSAA | 13.0 ms |
| Askr Forest, no MSAA, depth priming | 11.0 ms |
| the same with FXAA | 11.2 ms |
| the same with SMAA | 11.4 ms |
| the same with TAA and hard leaf edges | 11.8 ms |
| the same with TAA and soft leaf edges | 12.2 ms |

Tree shadows are about 4.5 ms of the 15.9. The quality of the impostor (8 × 128, 8 × 256, 16 × 256) does not change the time.

A build on another graphics card (Steam Deck, Vulkan): `../unity-versions/README.md`.

Affected repository: AskrGarden.
