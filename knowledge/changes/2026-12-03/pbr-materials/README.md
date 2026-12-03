---
type: Change
title: PBR materials (slice 4)
description: pbr_material node, PBRGenerator manifest import, texture preparation per export target, own PNG codec, textured sample tree with a PBRGenerator bark set and a leaf atlas.
tags: [change, materials, textures, pbrgen]
---

# PBR materials (slice 4)

- **Roadmap item:** `knowledge/roadmap/done/pbr-materials/` (priority 4).
- **Repositories:** tree-generator. PBRGenerator (`pbr-generator`) was only used as a tool to make the sample bark
  set; nothing changed there.

## What changed

- `treegen/nodes/materials.py`: `pbr_material` with the slots of `knowledge/product/textures-and-materials.md`;
  explicit slots win over the manifest; missing files and DirectX-looking names give warnings.
- `treegen/material.py`: `read_manifest` for PBRGenerator `<prefix>_manifest.json` (loose and packed rows,
  `smoothness` / `1-roughness` as inverted roughness, `physical_scale.tile_size_m`); known maps with no tree slot
  (curvature, cavity) are skipped quietly.
- `treegen/textures.py`: `TextureExporter` builds files in memory: copy, channel pick and invert, DirectX → OpenGL
  normal flip, opacity into base colour alpha, glTF metallicRoughness packing (G rough, B metal).
- `treegen/imageio.py`: own PNG reader/writer (8/16 bit, palette, all filters; RGB kept under zero alpha; NaN-safe).
- Samples: `samples/textures/bark/` (PBRGenerator `proc_ropes`, 512 px, standalone profile) plus a bark albedo and
  a 2 × 2 leaf atlas drawn by `scripts/make_sample_textures.py`; `scripts/make_samples.py` writes
  `samples/{broadleaf,conifer,colonized,broadleaf_textured}.treegen.json`.

## Decisions

- No `KHR_materials_diffuse_transmission` (the roadmap draft listed it, but the research addenda found that
  glTFast and three.js do not read it): translucency stays in `extras.treegen`.
- No `KHR_texture_transform`: bark tiling is baked into UVs from `tile_size_m`.
- The sample bark set was made from a procedural height without albedo, so the textured sample sets the albedo
  explicitly on the node: this also exercises "explicit slot wins over the manifest".

## Verification

- `tests/test_materials.py` (11 tests): PNG round trip 8/16 bit for 1–4 channels, RGB under zero alpha, NaN-safe
  deterministic encoder, sample manifest slots, engine-profile packed MaskMap with DirectX normal and tile size,
  material node with the textured sample, missing manifest as a warning, DirectX flip, smoothness → glTF
  roughness packing, opacity into alpha, textured GLB embeds images with repeat (bark) / clamp (leaves) samplers.
- Khronos glTF-Validator: textured GLB and glTF, 0 errors, 0 warnings.
- Not done: glTFast in Unity. The three.js look is checked in the editor (slice 5).
