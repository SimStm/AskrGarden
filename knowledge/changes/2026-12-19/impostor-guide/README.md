---
type: change
title: Step-by-step impostor and forest guide for Unity, rotation and LODs in the GPU forest, softer impostor crowns
description: New documentation page in English and Portuguese, Unity package 1.3.0 with turns, details and soft crown shading, and the mis-encoded IMPOSTORS.md and README.md restored.
tags: [docs, unity, impostor, gpu-forest, encoding]
---

# Impostor guide

- **Date:** 2026-12-19
- **Task:** owner request: a detailed step-by-step guide to set up and bake impostors with the mipmap fixes.
- **Docs:** `docs/site/engines/unity-impostors.md` and its `pt-BR/` twin, linked from the impostor pages.
- **Fix:** 1.2.0 and 1.3.0 went out with UTF-8 text saved as Windows-1252 in `engine/unity/IMPOSTORS.md`,
  `engine/unity/README.md` and six old `CHANGELOG.md` lines. The cause was text piped through a PowerShell console.
  Write files as UTF-8 from the program itself, and look for `Ã` and `â€` in the diff before committing.
- **Package:** `com.askrgarden.unity` 1.3.0.

## Rough look of the trees

The owner saw jagged trees in the MangroveMarina test. Compared frame by frame with the scene's own instancer:

- Temporal dithering of the alpha edge: tried and dropped. With TAA on, error, flicker and detail against a 4K reference
  did not improve.
- The GPU forest ignored each tree's rotation and had a single near mesh. Added `turns` and `details`.
- Thin crowns at middle distance came from the test setup: the old instancer dissolves into the impostor over the last
  20% of each distance, the GPU forest kept the coarse LOD2 up to the end. At 90% of the distances the crowns match.
- Far speckles come from leaf normals smaller than a pixel, and existed before. `_CrownShading` blends the normal with a
  round crown: 0.3 cleans them, 0.6 makes trunks too bright.
- Projects with a copy of the impostor wrapper (MangroveMarina) must add the `_CrownShading` property to it.

## MangroveMarina cost check

- Turns, Soft Crown Shading at 0.3 and 90% distances against package 1.2.0, 8 runs each. 1080p median: 89.3 against
  87.2 FPS, GPU 9.7 against 9.9 ms, same CPU time. 4K median: GPU 16.6 against 18.1 ms. No loss found.
- 4K runs of this scene settle at about 16.6, 18.2 or 24.3 ms of GPU from start to end, with any settings. The slow state
  never showed with the water off (8 of 8 runs); its cause inside the water is not known. Compare distributions.
- With **Details** (LOD0 and LOD1) the slow state came in 18 of 34 runs, without them in 2 of 27. Details are optional
  and empty by default.
- Sorting the lists from near to far by render queue changed nothing and was dropped.

Isolated IL2CPP build, 47,157 trees, RTX 3060 Ti, 1080p and 4K internal, 3 repeats per case. Streaming changed the
process memory by 3 to 4 MiB only. The numbers live in the hub (`driver2driving`, memory `tree-generator`).
