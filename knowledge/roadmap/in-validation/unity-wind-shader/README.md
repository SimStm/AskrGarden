---
type: Reference
title: unity-wind-shader
description: Unity URP vegetation shader (HLSL and Shader Graph) for trees, bushes and grass - wind, leaves, fine tuning.
tags: [roadmap, in-validation, shaders, unity, wind]
---

# unity-wind-shader

**Status:** in-validation · **Priority:** — · **Created:** 2026-12-03 · **Updated:** 2026-12-04 · **Depends on:** engine-data-and-lods, vegetation-shader-research · **Origin:** Owner's future list / research, 2026-12-03; scope widened by the owner on 2026-12-03 (trees, bushes and grass; HLSL and Shader Graph; engine or artificial wind)

## Implemented

Delivered 2026-12-04 in `engine/unity/` (package `com.askrgarden.unity`; `knowledge/product/unity-shaders.md`):

- `Shaders/AskrVegetation.shader` "AskrGarden/Vegetation" (URP, hand-written: ForwardLit, ShadowCaster, DepthOnly,
  DepthNormals, MotionVectors) and `Shaders/Graph/Vegetation.shadergraph` (Shader Graph, URP Lit + HDRP Lit
  targets), both on `Shaders/AskrWind.hlsl`: main sway, branch bend about the exported pivot, leaf flutter,
  travelling gusts, distance fade; alpha clip or alpha to coverage, normal and packed ORM maps, crown occlusion
  from vertex alpha, translucency, per-tree colour variation.
- `Runtime/AskrWind.cs`: scene wind, artificial or copied from a Wind Zone, published as shader globals.
- `Editor/AskrTreeSetup.cs`: materials, texture import settings, ORM packing, LOD Group, prefab.

Checked with `scripts/unity_shader_check.py` on Unity 6000.6.10f1 / URP 17.6: every pass compiles with no message
(also with Forward+ and DOTS instancing keywords); an FBX export imports, is set up and renders with shadows.

**Not in this version** (still wanted, from the proposal below): the grass and ground-plant mode for vegetation
cards, `tint_mask` colour variation, debug views, hashed alpha and a depth-prepass variant, a season hook.

**Still to validate (why this is not done):** the wind motion and motion vectors by eye in a scene; Forward+ and
the GPU Resident Drawer at run time; vertex colour colour space per importer; the GLB route; HDRP at run time.

## Goal

The vegetation ("nature") shader for Unity URP: one shader family for the trees, bushes and grass AskrGarden
exports, that moves them with wind and gives the fine controls that make them look good in a scene. It is separate
from the impostor shader (`unity-impostor-shader`). The folder keeps its first name; the scope is now the whole
vegetation shader, not only wind.

## What exists today

- The data the shader reads, already exported (`knowledge/product/engine-data.md`):
  - `COLOR_0`: r detail flutter weight, g phase, b branch bend weight, a crown ambient occlusion;
  - `TEXCOORD_1.xy` + `TEXCOORD_2.x`: pivot of the stem a vertex bends around; `TEXCOORD_2.y`: hierarchy level;
  - crown normals on leaves; LODs named `_LOD<n>`.
- Material inputs (`knowledge/product/textures-and-materials.md`): base colour, normal (convention recorded),
  roughness, AO, height, opacity, translucency, `tint_mask`, tile size in metres.
- Vegetation cards for grass and ground plants (`knowledge/product/export-options.md`), with their own atlas and
  no pivots.
- The editor preview shows the wind channels as colours (`web/src/components/ViewportPanel.tsx`) but never
  animates them.

Nothing exists under `engine/unity/` yet.

## Proposal

The final feature list comes from `vegetation-shader-research`. The starting list, from the earlier talks study
(`knowledge/research/industry-talks-*.md`):

- **Wind**, in layers that can each be turned off: whole-plant sway, branch bending around the exported pivot
  (scaled by hierarchy level), leaf flutter with the per-leaf phase, gusts that travel across the scene.
  - **Source by choice:** the scene's Unity wind (a small component copies a `WindZone` into global shader values;
    to confirm in the research) or an **artificial** wind set on the material or globally (direction, strength,
    gust size and speed), which needs no scene object.
  - Normals rotate with the bent vertices; wind fades to zero before the switch to the impostor.
- **Leaves:** two-sided, using the authored crown normals with the view-space Z flipped to face the camera; cheap
  translucency as back-light × view-light angle × albedo × thickness × AO, with a light-wrap fallback.
- **Fine tuning:** colour variation `tex * (2 * tint * mask + 1 - mask)` from `tint_mask` and a per-instance tint;
  AO strength from vertex alpha; roughness and specular trims; normal strength; season tint hook (`seasons`).
- **Alpha:** coverage-preserving mips, optional alpha-to-coverage or hashed alpha; optional depth-prepass variant
  (validate in URP).
- **Grass and ground plants:** a mode of the same family for the vegetation cards: wind from height on the card
  (no pivots), normals blended towards up, ground colour blend at the base, optional push-away from a global
  interaction texture.
- **Debug views** for pivots, levels and wind weights.

Delivered in two forms that share one HLSL include (`AskrVegetation.hlsl`), like the impostor shader:

1. a **hand-written URP shader** (`AskrGarden/Vegetation`): forward lit, shadow caster, depth, depth-normals and
   motion-vector passes; SRP Batcher and GPU instancing friendly; LOD cross-fade;
2. a **Shader Graph version** built from Custom Function nodes on the same include, for users who want to change
   it visually.

An import helper (shared with `unity-impostor-shader`) assigns the materials and builds the `LODGroup` from
`<name>_export.json`.

## Open questions

- One shader with modes (tree, bush, grass) or two (woody plants, grass)? Grass in large numbers has different
  cost limits.
- Unity version and pipelines: Unity 6 URP first; built-in and HDRP later or never?
- Mobile and WebGL: needed in the first version? It caps texture samples and rules out some alpha options.
- Should askrgarden-cli export more data for the shader (leaf thickness, a per-plant random value, bounds for gust
  phase), or is the current vertex layout enough? Any change is a format and engine-data change.
- Interaction (player pushing grass): first version or later?

## Draft acceptance

- The broadleaf, conifer and bush samples and a grass card set move with wind in a Unity 6 URP scene, with one
  material each made by the import helper.
- Switching between the scene's `WindZone` and the artificial wind changes the motion without touching the asset.
- Each wind layer and each fine-tuning control has a visible, isolated effect (checked with the debug views).
- The Shader Graph version renders the same picture as the hand-written one for the features it supports.
- No visible jump when the tree cross-fades between LODs and into the impostor.
- Validated in Driver2Driving by the validation queue there.
