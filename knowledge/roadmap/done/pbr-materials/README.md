---
type: Reference
title: pbr-materials
description: PBR material node, texture binding and the PBRGenerator hand-off.
tags: [roadmap, done]
---

# pbr-materials

**Status:** done · **Priority:** 4 · **Created:** 2026-12-03 · **Updated:** 2026-12-03 · **Depends on:** mesh-and-glb · **Origin:** TreeGenerator plan, 2026-12-03

## Goal

PBR material node, texture binding and the PBRGenerator hand-off.

## What exists today

`pbr_material` node with ten slots, factors, alpha mode, atlas and translucency (`treegen/nodes/materials.py`); PBRGenerator manifest import for standalone and engine profiles, packed channels included (`treegen/material.py`); texture preparation per target: copy, channel extraction and inversion, DirectX to OpenGL normal flip, opacity into base colour alpha, glTF metallicRoughness packing (`treegen/textures.py`); own PNG codec (`treegen/imageio.py`); GLB embeds images, glTF writes them beside the file; translucency in `extras.treegen` (no glTF extension, see the research addenda). Sample set: `samples/textures/bark/` (PBRGenerator `proc_ropes`, standalone) and a drawn leaf atlas (`scripts/make_sample_textures.py`); textured project `samples/broadleaf_textured.treegen.json`. Tests: `tests/test_materials.py`. glTFast check: not done (no Unity run in this slice); three.js check happens in the editor (slice 5).

## Proposal

- `pbr_material` node with the slots of `knowledge/product/textures-and-materials.md`, channel picks, colour spaces, normal convention.
- `treegen/material.py`: read `<prefix>_manifest.json` from PBRGenerator (standalone and engine profiles).
- glTF export: copy/embed textures, pack roughness+metallic, flip DirectX normals, `KHR_texture_transform`, `KHR_materials_diffuse_transmission`; `<name>_export.json`.
- A sample bark and leaf texture set made with PBRGenerator under `samples/`.

## Acceptance (draft)

pytest with a fixture manifest from PBRGenerator; exported GLB shows textures in the three.js viewer and in glTFast (manual check noted in the change bundle).
