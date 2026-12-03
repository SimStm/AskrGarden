---
type: Change
title: Octahedral impostor LOD (slice 8)
description: Headless numpy bake of hemi-octahedral impostor atlases, the strip card in GLB/glTF, export metadata, and the impostor preview in the editor.
tags: [change, impostors, lod, export, editor]
---

# Octahedral impostor LOD (slice 8)

- **Roadmap item:** `knowledge/roadmap/done/impostor-lod/` (priority 8). Leftover filed as
  `knowledge/roadmap/pending/impostor-other-formats/`; the Unity shader stays in `unity-wind-shader`.
- **Repositories:** tree-generator.
- **Product doc:** `knowledge/product/impostors.md`.

## What changed

- `treegen/impostor.py` (new): grid decode/encode (hemi and full octahedron), frame axes, a software rasteriser in
  numpy (2× supersampling, size-bucketed plane-equation rasterisation, z-test by one int64 sort key, alpha-tested
  leaf cards, normal maps through the tangent frame), jump-flooding fill of empty texels, strip bounds (8 rows,
  4-bit edges in 1/32 steps, two uint32 per frame), silhouette radius, the `Impostor` result (card mesh with
  1/2/4/8 strips, metadata, PNG files) and `bake_impostor`.
- `treegen/material.py`: `TextureRef.data` (in-memory PNG bytes), copied by `treegen/textures.py`, so the card's
  material can use the freshly baked atlas.
- `treegen/api.py`: `build(..., impostor=None)` bakes when `tree_output.impostor.enabled` (or when forced);
  validation of the impostor params (even grid 6/8/12, layout, `frame_px` multiple of 8, strips, normal scale);
  the last LOD's suggested screen size drops when an impostor follows; `build_impostor_preview` for the editor.
- `treegen/io/gltf.py`: the card `<name>_LOD<n>_Impostor` (alpha mask, double-sided) with the impostor metadata in
  `extras`; `treegen/export.py`: atlases written for every format, metadata in `<name>_export.json`.
- `treegen/server.py`: `POST /api/impostor`; preview results kept as typed blobs (`GET /api/blob/<id>`,
  `/api/glb/<id>` kept as an alias), the last 12.
- `web/src/impostor.ts` (new) and `Viewport.tsx` / `App.tsx`: "Impostor" in the LOD list; a camera-facing quad
  with hemi-octahedral encode, 3-frame blend, virtual projection, one depth parallax step, alpha test, lighting from
  the baked normals; toggles blend / parallax / show views / side by side.
- Tests: `tests/test_impostor.py` (20: grid round trip for 6/8/12 hemi and full, no straight-down frame, frame
  axes, strip pack/unpack and the empty-row marker, fill reach, atlas sizes and channels, card facing frame 0,
  fewer strips, determinism, odd grid refused, time budget for broadleaf and conifer, export contents);
  `tests/test_server.py` (impostor route); the Khronos validator now also checks a GLB with the impostor; the UI
  smoke test bakes and checks the preview in a headless browser.

## Measurements (development machine, 8 × 8 grid, 256 px frames)

| Preset | Bake | Atlases | Card |
| --- | --- | --- | --- |
| broadleaf textured (about 8k triangles) | 10.5 s | 2048² colour, 1024² normal+depth | 16 triangles |
| conifer (about 46k triangles) | 22 s | same | 16 triangles |

First version: 23 s and 52 s. The gains came from limiting the fill to a 32-texel jump start, float32 maths,
bucketing triangles by size, and resolving depth with one sort instead of per-pixel loops.

## Checked in the browser

The editor's preview was compared side by side with the mesh from the side and from above: same silhouette and
crown shape; the "show views" tint shows which frame wins per pixel. Lighting is a simple sun + sky term, so the
impostor reads slightly different from the PBR mesh (no shadows).

## Not done here

- Impostor card in FBX / OBJ / USDA: `impostor-other-formats`.
- Unity reference shader (frame blend, per-view strip cut): `unity-wind-shader`.
- Per-texel AO in the optional mask (written neutral).
