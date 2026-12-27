---
type: Change
title: Soft leaf edges with TAA and STP in Unity
description: The leaf and impostor shaders draw partly covered pixels in part of the frames when the camera blends frames, and every camera pass cuts the same pixels.
tags: [change, okf, unity, urp, hdrp, shader, anti-aliasing, taa]
---

# Soft leaf edges with TAA and STP in Unity

Soft leaf edges existed only with MSAA. Now they also exist where the camera blends frames (TAA, STP): a pixel that a leaf covers by
a third is drawn in a third of the frames. FXAA and SMAA see only the finished picture, so they get nothing.

- `AskrTemporal` runs by itself and tells the shaders, per camera, whether frames are really blended. URP drops TAA without a
  word with MSAA in the asset, without post-processing, with dynamic resolution, with stacked cameras or with a renderer that has no post-processing data; there the edges stay hard.
- The depth, normals, motion and lit passes cut the same pixels, so depth priming leaves no holes.
- LOD Groups made by the importer carry a fade width, for projects that use the **GPU Resident Drawer**.

Rules: [`unity-shaders.md`](../../../product/unity-shaders.md#soft-edges-of-leaves).

## Checked

Unity 6000.6, URP 17.6, Direct3D 12: every pass compiles. `AskrCheck.Priming`: no pixel changes with depth priming, with hard and with
soft edges, in every level; over 63 frames a fully covered pixel is always drawn (the first version left out one in a thousand, and the
sky showed through a dark wood as white dots), in the shader and in the graph.

Not checked: LOD Groups with the GPU Resident Drawer on (the width follows from reading URP's source); STP. A build: `../unity-versions/README.md`.

Affected repository: AskrGarden.
