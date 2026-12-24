---
type: Concept
title: Unreal Engine 5 materials built by script
description: What ships in engine/unreal (Custom-node HLSL, a Python editor script that builds the materials and instances, a wind controller), how to install it, its parameters and limits. Written from the docs, not yet run in Unreal.
tags: [product, unreal, shader, wind, impostors, engine]
---

# Unreal Engine 5 materials built by script

Source: `engine/unreal/` (user guide: `engine/unreal/README.md`). Maths: formula set B4 and the impostor brief B5 of
`knowledge/research/vegetation-shaders.md`, vertex data of `engine-data.md`, impostor data of `impostors.md`.
**Status: in validation.** Written from the Unreal 5 Python and editor docs; never run (roadmap `unreal-materials`).
Calls taken from documentation are marked `DOC` in the script, and the README lists what to check first.

## What ships

| File | Role |
| --- | --- |
| `AskrVegetation.ush` | `AskrWindOffset` (World Position Offset: flutter, branch bend, main sway, fade), `AskrPivotLocal`, albedo / AO / subsurface helpers |
| `AskrImpostor.ush` | grid maths, `AskrImpostorCardOffset` (vertex: billboard + per-view strips), `AskrImpostorShade` (pixel: 3 frames, parallax, blend, world normal) |
| `askr_build_materials.py` | builds `MPC_AskrWind`, `M_AskrBark`, `M_AskrLeaves` (Two Sided Foliage, masked), `M_AskrImpostor`; per tree: imports textures, makes `MI_<name>_*`, sets slots and LOD screen sizes |
| `askr_wind_controller.py` | sets the MPC values from Python (editor); Blueprint recipe for runtime in the README |

Materials are not shipped as `.uasset` (binary, engine-version bound): the script is the source.

## Install

Enable the Python Editor Script plugin, run `py ".../askr_build_materials.py"` (it copies the `.ush` files to
`<Project>/Shaders/`; restart once so `/Project/` is mapped), import the FBX with LODs and full-precision UVs, run the
script again with `--sidecar <name>_export.json --source fbx`.

## Contract

- **Wind globals** in `MPC_AskrWind` (metres): `WindDir` (vector, ground plane xy), `WindStrength`, `GustScale`,
  `GustSpeed`, `GustAmount`, `FadeStart`, `FadeEnd`: the same set as the Unity and Godot globals. Per-material layer
  parameters and defaults are B4's (`SwayAmp` 3, `SwayFreq` 0.25, `BranchAmp` 12, `BranchFreq` 0.6, `FlutterAmp` 0.03,
  `FlutterFreq` 2.5, `BranchIndependence` 0.35, `LeafTwist` 0, `TreeHeight`); the script reads the export's `wind.profile`.
- **Vertex data**: `COLOR_0` as vertex colour (r flutter, g phase, b bend, a AO), `TexCoord[1]` = pivot x, y,
  `TexCoord[2]` = pivot z and level. UV channels are not converted by the importer, so the materials carry `AxisX/Y/Z`
  (Unreal local direction of the tree's axes) and `UnitScale` (100 after a cm import). The defaults are guesses.
- **Units and axes**: tree Y up, metres, right-handed; Unreal Z up, cm, left-handed. The HLSL works in Unreal world
  space (Up = Z) and converts the tree-space impostor data with `TreeX/Y/Z` and `UnitScale`.
- **Impostor material parameters**: atlas, normal/depth and strips textures; `Grid`, `HemiFlag`, `FramePx`, `Centre`,
  `Radius`, `CardStrips`, `Strips`, `Quality`, `CardMargin`.

## Limits

WPO only (no normal rotation, no wind velocity); uniform object scale; single-precision positions (jitter far from the
origin); Nanite off (voxels overwrite vertex alpha); no Pivot Painter data; the glTF route and the pivot axis mapping are
unverified; the impostor has no translucency; LOD screen sizes are only a starting point (Unity's `screen_size`
semantics differ from Unreal's bounds-relative list). Everything is unrun.
