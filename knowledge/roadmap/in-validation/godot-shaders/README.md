---
type: Plan
title: Godot shaders for wind, leaves and impostors
description: Reference Godot 4 shaders (gdshader) and an import guide for treegen trees — wind vertex data, leaf cards and the octahedral impostor.
tags: [roadmap, godot, shader, wind, impostors]
---

# Godot shaders for wind, leaves and impostors

**Status:** in-validation · **Priority:** — · **Created:** 2026-12-03 · **Updated:** 2026-12-04 · **Depends on:** vegetation-shader-research, unity-wind-shader and unity-impostor-shader (shares the maths) · **Origin:** owner request (2026-12-03): shaders for Unity, Unreal and Godot

## Implemented

Delivered 2026-12-04 under `engine/godot/` (written from the Godot 4 docs, **never run**: Godot is not installed):
`addons/askrgarden/` with the vegetation shaders (`askr_vegetation`, `_a2c`, `askr_bark` over a shared body and
`askr_wind.gdshaderinc`), `askr_impostor.gdshader`, the `AskrWind` node, a plugin that creates the Shader Globals, and
an `EditorScenePostImport` helper. Product doc: `knowledge/product/godot-shaders.md`. Still to check in a real Godot 4
editor (list in `engine/godot/README.md`, section "Not validated"): shader compilation (body in an include), vertex data
arrival (`CUSTOM0`, `UV2`, `COLOR`), wind look, the import helper on `ImporterMeshInstance3D`, the impostor against the
editor viewport. Moves to done when the owner has run it. The name changed from the proposal below: `engine/godot/`,
`askr_*` files instead of `engines/godot/treegen_*`.

## Goal

A GLB exported from treegen and dropped into a Godot 4 project sways with its wind data, shows masked two-sided
leaves with translucency and uses the impostor as the last LOD.

## Today

- The GLB is the reference output (`treegen/io/gltf.py`): all LODs, PBR textures, wind data in `COLOR_0`, `TEXCOORD_1`
  and `TEXCOORD_2`, impostor card with its metadata in `extras`.
- Godot's importer multiplies albedo by vertex colour by default, which is wrong for our wind data; nothing
  Godot-specific ships.

## Proposal

- `engines/godot/`: text-only assets, so they diff and need no binary import:
  - `treegen_bark.gdshader`, `treegen_leaves.gdshader` (alpha scissor, back-face normal flip, transmission) with a
    shared `treegen_wind.gdshaderinc`;
  - `treegen_impostor.gdshader`, ported from `web/src/impostor.ts`;
  - an import script (`EditorScenePostImport`) that assigns the shaders by material name, builds
    `visibility_range` LOD switches from the `_LOD<n>` names and reads the impostor `extras`.
- Global shader parameters for wind direction, speed and gust.
- Check with a Godot 4 editor (portable zip, under 150 MB; still needs the owner's yes).

## Open questions

- Use Godot's automatic mesh LOD instead of our LOD chain? Ours keeps leaf density under control; keep ours.
- Is one `.gdshaderinc` enough to share the wind maths with the Unity port (same variable names, same order)?

## Draft acceptance

- Dropping `broadleaf.glb` and the `engines/godot/` folder into a new Godot 4 project gives a swaying tree with
  three LODs and the impostor, no manual material work.
- Guide in `knowledge/product/engine-data.md` and the README's engine section.
