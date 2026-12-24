---
type: Concept
title: Engine data (wind, LOD, Unity)
description: The per-vertex wind data layout, the LOD chain, and what a Unity project receives.
tags: [product, engine, wind, lod, unity]
---

# Engine data

Research: `knowledge/research/realtime-rendering.md`, `knowledge/research/research-implications.md`.

## Wind vertex data (layout `treegen_wind_v1`)

Written when `tree_output.wind_data` is on. Uses standard channels every importer keeps (glTF `COLOR_0`,
`TEXCOORD_1`, `TEXCOORD_2`; FBX vertex colour layer and UV sets 1–2; Unity `color`, `uv1`, `uv2`).

| Channel | Meaning | Range |
| --- | --- | --- |
| `COLOR_0.r` | detail flutter weight: 0 on wood near the stem, 1 at leaf edges | 0–1 |
| `COLOR_0.g` | phase: random per stem (per leaf on cards), so neighbours do not move together | 0–1 |
| `COLOR_0.b` | branch bend weight: 0 at the stem base, grows to the tip, scaled by thinness | 0–1 |
| `COLOR_0.a` | baked ambient occlusion of the crown (darker inside) | 0–1 |
| `TEXCOORD_1.xy` | pivot of the stem this vertex bends around: x, y (object space, meters) | — |
| `TEXCOORD_2.x` | pivot z | — |
| `TEXCOORD_2.y` | hierarchy level, normalized: 0 trunk, 1 deepest level | 0–1 |

Unreal note: Nanite foliage voxels overwrite vertex alpha, so a future Unreal profile moves the AO out of
`COLOR_0.a` (research addendum in `realtime-rendering.md`).

This is a proven minimum (main bending of the whole tree from its height + branch bending around a pivot + detail
flutter, as in published game vegetation shading), not a copy of any tool's layout. The meaning is also written into
`<name>_export.json` and `extras.treegen.wind`.

**Viewers:** glTF viewers (and three.js, Blender's default import) multiply the base colour by `COLOR_0`, so a tree
with wind data looks tinted there. For a plain viewer or a render export, turn `tree_output.wind_data` off; in an
engine the tree's shader reads the channels as data. The editor preview ignores vertex colours and has a debug view
of each channel (`web-editor.md`).

## Wind profile

The vertex data says **where** each vertex bends. The profile says **by how much and how fast**, at wind strength 1, and it
belongs to the tree: `tree_output` params of the group `wind`, written as `wind.profile` into `extras.treegen` and
`<name>_export.json`.

| Key | Param | Default |
| --- | --- | --- |
| `sway_deg`, `sway_hz` | `wind_sway`, `wind_sway_speed` | 3°, 0.25 Hz |
| `branch_deg`, `branch_hz` | `wind_branch`, `wind_branch_speed` | 12°, 0.6 Hz |
| `branch_independence` | `wind_independence` | 0.35: how far each branch leaves the wind direction |
| `flutter_m`, `flutter_hz` | `wind_flutter`, `wind_flutter_speed` | 0.03 m, 2.5 Hz |
| `twist_m` | `wind_twist` | 0 m: leaves swinging sideways in their own plane |

The Unity importer, the Godot helper and the Unreal script copy these into the materials; the editor preview uses the
same numbers. An export without a profile gets the defaults, which are the values the shaders always had. Changing the
profile does not change the mesh, the impostor or the pictures. The **scene** wind (direction, strength, gusts) is not part of
the tree: it is the engine's, and in the editor a setting of the preview.

## LOD chain

`tree_output.lods` is a list of detail fractions, for example `[1.0, 0.5, 0.2]`:

- LOD0: everything.
- Lower LODs come from the **skeleton**, not from decimating triangles: drop the thinnest stems (by radius rank),
  lower radial segments and length resolution, and merge leaves into fewer, larger cards while keeping the total
  leaf area (so the crown does not thin out).
- Each LOD is a separate mesh named `<name>_LOD<n>` (Unity's LOD Group naming), with a suggested screen size in
  `extras.treegen.lods`.
- Budget reference (a published open-world tree): about 10k, 2.6k, 1.2k and 200 triangles + one card, then a
  billboard only. Design the lean LOD first and add detail upward, so every LOD keeps the silhouette.
- Far LODs merge leaf cards into a few **card clusters** (larger cards covering many leaves), which also make a good
  shadow caster.
- Optional **shadow proxy** per LOD (`<name>_LOD<n>_Shadow`): cheaper, no wind data, cards as clusters. Several
  studios render shadows from separate meshes to save cost.
- Shaders should fade wind amplitude out before a LOD switch, so the change does not pop. Wind data is computed
  per stem with the same formula at every LOD and normalized by the full skeleton (deepest level, trunk radius),
  so a stem that survives into a lower LOD keeps exactly its LOD0 pivot, phase and level, and a merged leaf card
  takes the values of a leaf it replaces (tested in `tests/test_engine_data.py`). Lower LODs only lose the deepest,
  thinnest stems, so their highest level value can be below 1.
- Leaf area is kept within 10% across LODs (fewer, larger cards; grid clusters below `cluster_below`), so the
  crown does not thin out.
- Each mesh stays under 65,535 vertices per primitive (16-bit indices) and few materials (bark, leaves).
- The last LOD can be an **octahedral impostor**, baked in the same export (`impostors.md`); the FBX export names its card `<name>_LOD<N>` so Unity adds it to the LOD Group.

Research: `knowledge/research/industry-talks-sony-rockstar.md`, `industry-talks-ubisoft-and-others.md`.

## Placement metadata

`<name>_export.json` also carries what a scatter tool needs: `species` tag, `height_m`, crown radius, trunk base
radius, and **collision capsules** (trunk plus main boughs, or the list in `collision_saved` of the output node, as an imported file has it), so instances do not overlap and physics has a proxy.

## Bones

Optional, off by default, for physics and animation: `bones.md`.

## Unity

- **glTF route**: import the GLB with glTFast; LOD meshes come as children; materials map as in
  `textures-and-materials.md`. Wind data is in `color`, `uv1`, `uv2`.
- **FBX route**: Unity's FBX importer with default settings: file scale 1 (meters), an LOD Group built from the
  `_LOD<n>` names, two submeshes per LOD (bark, leaves), wind data in `colors`, `uv2` (pivot x, y) and `uv3`
  (pivot z, level) — Unity's names for UV channels 1 and 2 — and Standard materials with the base colour and
  normal maps found beside the FBX (checked with Unity 6000.6, `scripts/unity_fbx_check.py`). Roughness, AO and
  height maps are written but a Standard material does not pick them up from FBX: assign them, or the MaskMap
  from the engine profile, in the material. The leaf material imports as **Opaque**: switch it to Cutout (alpha
  cutoff = the leaf `alpha_cutoff`) or use a foliage shader. Shadow proxies (`<name>_LOD<n>_Shadow`) import as
  separate children outside the LOD Group: set their renderer to *Shadows Only* and the LOD meshes to cast none.
- The **AskrGarden Unity package** (`engine/unity`, `unity-shaders.md`) does all of the above by itself: its
  importer reads `<name>_export.json`, builds the materials (cutout leaves, packed ORM map, wind on), the impostor
  material and card, and the LOD Group with the exported screen sizes; its shaders read the wind layout. Without
  the package the data is still there for any custom shader.
- Leaf atlas import: enable **Mip Maps Preserve Coverage** with the leaf `alpha_cutoff` in the texture importer, so
  leaves do not thin out with distance (coverage-preserving mips are standard practice in published talks).
- The core never writes into a Unity project by itself. The package is copied into one only when the user asks
  (`askrgarden-cli engine-package unity <project>`, **File > Install engine support…**; `engine-packages.md`).
