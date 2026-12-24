---
type: Fix
title: Forest drawing compiles for Direct3D 12 again
description: AskrGpuForest drew nothing in Unity 6000.6 with Direct3D 12, because its shader wrote a matrix that is a constant there.
tags: [unity, urp, shader, forest, instancing, dx12]
---

# Forest drawing compiles for Direct3D 12 again

- Task: owner's goal (2026-12-23).
- Repository: TreeGenerator (this one).

## What changed

- **Cause:** `AskrForest.hlsl` wrote `unity_ObjectToWorld` and `unity_WorldToObject`. They are constants, and the newer compiler used
  for Direct3D 12 refuses that.
- **Fix:** in the forest variants the file declares Unity's matrices first, then sends their names to two variables of its own, before
  URP's functions read them. It now includes `Core.hlsl` itself and comes first in a pass.
- The compile check now covers the forest variant, and `AskrCheck.Forest` draws a small stand to compare.

## Checks

Unity 6000.6.10f1, URP 17.6, Direct3D 12: every pass compiles without messages. Nine trees with their own place, turn and size
cover the same pixels as GameObjects: mean difference 1.13 of 255 as meshes (no light probes in the forest) and 0.02 as
impostors.
