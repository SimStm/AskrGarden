---
type: Reference
title: unity-impostor-shader
description: Unity URP shader (HLSL and Shader Graph) that displays the octahedral impostor, with an import helper.
tags: [roadmap, in-validation, shaders, unity, impostor]
---

# unity-impostor-shader

**Status:** in-validation · **Priority:** — · **Created:** 2026-12-03 · **Updated:** 2026-12-04 · **Depends on:** vegetation-shader-research · **Origin:** Owner request, 2026-12-03 (the exported impostor has no shader in Unity)

## Implemented

Delivered 2026-12-04 in `engine/unity/` (package `com.askrgarden.unity`; `knowledge/product/unity-shaders.md`):

- `Shaders/AskrImpostor.shader` "AskrGarden/Impostor" (URP, hand-written) and `Shaders/Graph/Impostor.shadergraph`
  (Shader Graph, URP Lit + HDRP Lit targets), both on `Shaders/AskrImpostor.hlsl`: 3-frame blend, virtual
  projection, one parallax step, per-view strip cut from `<name>_Impostor_Strips.png`, quality levels, strips
  slider (8, 4, 2, 1), shadows facing the light, LOD cross-fade.
- `Editor/AskrTreeSetup.cs`: reads `<name>_export.json`, builds the impostor material, the card mesh with safe
  bounds and the LOD Group with the impostor as the last level.
- New export data for it: `<name>_Impostor_Strips.png` and the nudged card UV0 (`knowledge/product/impostors.md`).

Checked with `scripts/unity_shader_check.py` on Unity 6000.6.10f1 / URP 17.6: every pass compiles with no message;
an FBX export imports and renders, mesh LOD0 against impostor from 6 views differs by 2.7 to 6.6 of 255 on average.

**Still to validate (why this is not done):** a person using it in a real scene; the GLB route (glTFast); HDRP at
run time (the HDRP target is only compiled); the lighter soft patch in the crown at close range; the translucency
term against the mesh shader's; cost on a mobile GPU.

## Goal

A tree exported with its impostor shows that impostor in Unity as the last LOD, with no hand setup: the card picks
and blends the nearest views, shifts them by depth, is lit by the scene and cross-fades from the mesh LOD.

Separate from the vegetation shader (`unity-wind-shader`): an impostor has no wind, no leaves and its own inputs.

## What exists today

- The bake and its data: `treegen/impostor.py`, spec in `knowledge/product/impostors.md`.
  - `<name>_Impostor_BaseColor.png` (albedo + coverage), `<name>_Impostor_NormalDepth.png` (object-space normal +
    depth), optional `<name>_Impostor_Mask.png`.
  - The card mesh `<name>_LOD<n>_Impostor` in GLB/glTF, FBX (named `<name>_LOD<n>`), OBJ and USDA (`impostor-other-formats`): 8, 4,
    2 or 1 horizontal strips; UV0 = atlas cell (0, 0), UV1 = card-local.
  - Metadata in `<name>_export.json` and `extras.treegen.impostor`: grid, layout, frame size, centre, radius,
    pivot, per-frame strip bounds (two uint32 per frame), silhouette radii, suggested switch size.
- A working reference of the display maths: the editor's shader in `web/src/impostor.ts` (GLSL): direction to
  grid, 3-frame blend, virtual projection, one parallax step, alpha test, lighting from the baked normals. It
  draws one plain quad and does not cut strips.
- The method study: `knowledge/research/impostors-kvyverse.md`.
- Export: the impostor is baked when `tree_output.impostor.enabled` is on, with **Include impostor** in the export
  dialog or with `--impostor`.

Nothing exists under `engine/unity/` yet.

## Proposal

Files under `engine/unity/` (layout to settle in the open questions), in three parts.

1. **Shared HLSL include** (`AskrImpostor.hlsl`): the functions both shader forms call, ported from
   `web/src/impostor.ts`: direction ↔ grid, the three frames and their weights, virtual projection, parallax
   step, strip edges for a row. One source for the maths; the two shaders below only wire it.
2. **Hand-written URP shader** (`AskrGarden/Impostor`): forward lit, shadow caster, depth-only and depth-normals
   passes; SRP Batcher compatible; alpha test, with LOD cross-fade (dither) so it can fade in from the last mesh
   LOD; a mobile variant by keyword (nearest frame only, parallax optional, no normal lighting).
3. **Shader Graph version** with the same look, built from Custom Function nodes that call the include. It is the
   one users open and change; the hand-written one is the fast, complete one. The research item says which
   features Shader Graph cannot express, and those stay HLSL-only.

Plus an **import helper** (an editor script): reads `<name>_export.json`, creates the impostor material with the
atlases and the numbers from the metadata, and adds the card as the last level of the tree's `LODGroup` at the
suggested screen size. Without it every tree needs about ten values typed by hand.

### Fewer triangles for far trees (owner's question)

The owner asked for a slider that lowers the card's triangle count for very distant trees. Findings so far, to be
confirmed in the research item:

- A material cannot remove triangles: the count belongs to the mesh. Two ways give the same result.
  - **Strip slider in the shader.** The vertex shader already places each strip edge from the per-view bounds. A
    material value `Strips` (8, 4, 2, 1) makes it treat neighbouring rows as one: the rows in between collapse to
    zero height and the GPU discards them. The mesh still has 16 triangles, but only the chosen number is drawn.
  - **A second, plain card.** Export a 2-triangle card beside the 16-triangle one and put both in the `LODGroup`
    (near impostor, far impostor). This truly lowers the triangle count.
- What the strips buy is fewer empty pixels shaded, not fewer vertices: 16 triangles against 2 is noise for the
  GPU. Far away the card covers few pixels, so either choice is cheap there.
- The larger saving for far trees is in the pixel work: one frame instead of three, no parallax, no normal
  lighting. So the proposal is one **distance quality** control that steps down both (strips and pixel work),
  with the strip count also available on its own as the owner asked.

## Open questions

- **Where do the strip bounds live for a shader?** They are 64 bits per frame (grid × grid frames). A Unity
  material does not save arrays, and Shader Graph has no array properties. Proposal: the exporter also writes them
  as a tiny texture (`<name>_Impostor_Strips.png`, one texel pair per frame), which every engine can read. This is
  a core change (new export file, product doc, test), small.
- Package form: a folder to copy into `Assets/`, or a UPM package (`package.json`, installable from a Git URL)?
- Unity version and pipelines for the first version: Unity 6 URP only? Built-in and HDRP later or never?
- Shadows: should the impostor cast a shadow (the card turned to face the light) or leave shadows to a mesh proxy
  (`rt-and-shadow-proxies`)?
- GLB in Unity needs an importer package (glTFast or UnityGLTF). Should the helper require one, or wait for
  `impostor-other-formats` so FBX carries the card?
- Translucency on the impostor (light through the crown) from the mask atlas: first version or later?

## Draft acceptance

- The broadleaf and conifer samples, exported with **Include impostor**, are imported into a Unity 6 URP project
  with the helper and show the impostor as the last LOD with no manual material setup.
- Orbiting the camera shows no popping with 3-frame blending on, and matches the editor's impostor preview side
  by side (same frames chosen for the same camera direction).
- The cross-fade from the last mesh LOD shows no visible jump in a recorded fly-by.
- The `Strips` control at 8, 4, 2 and 1 draws that many strips (checked in the frame debugger) and the far
  quality step is visible in the shader's cost, not in the picture at its intended distance.
- The Shader Graph version renders the same picture as the hand-written one for the features it supports.
- Validated in Driver2Driving by the validation queue there.
