---
type: Change
title: Presets, user guide and final validation (slice 9)
description: Five tuned presets with a two-row graph layout, a faster leaf placement, the README user guide and screenshots, and the end-to-end validation of the first version.
tags: [change, presets, docs, validation, performance]
---

# Presets, user guide and final validation (slice 9)

- **Roadmap item:** `knowledge/roadmap/done/presets-and-docs/` (priority 9, the last slice of the first version).
- **Repositories:** tree-generator.

## What changed

- `treegen/presets.py`: presets `broadleaf` (fuller crown), `conifer` (lighter: 45,850 → 17,550 LOD0 triangles
  with the same silhouette, fewer and larger needle cards), new `birch` (slender, pale bark, hanging twigs) and new
  `bush` (six stems from the ground). Graph layout in two rows (skeleton chain on top; materials, meshers and output
  below) so a preset fits the editor's graph pane. `samples/*.treegen.json` regenerated (`scripts/make_samples.py`).
- Speed, to keep the "typical tree under 300 ms" budget (`architecture.md`) with the fuller broadleaf:
  - `treegen/nodes/foliage.py`: leaf placement vectorised per stem. The random draws still come from one stream per
    leaf in the same order, so leaves land where they did; only the vector maths runs on whole arrays.
  - `treegen/skeleton.py`: `Stem.sample(t, ts)` takes the precomputed point parameters; `transport_frames` caches
    by the exact point bytes (the branch generator, the leaves and the bark mesher frame the same stems).
  - Broadleaf skeleton + meshes: 457 ms → about 255 ms on a cold frame cache (the test clears it).
- `README.md`: presets table, "Build a tree, step by step", textures and PBRGenerator, Unity, command line reference,
  known limitations (mirrors `knowledge/roadmap/pending/`), impostor screenshot.
- `scripts/ui_smoke.mjs --screenshot` also writes `docs/images/impostor.png`; `docs/images/editor.png` refreshed.
- `tests/test_engine_data.py` covers all five presets.

## Final validation (2026-12-03)

| Check | Result |
| --- | --- |
| `pytest -q tests` | 102 passed (includes the UI smoke test) |
| `npm test` (web) | 6 pass |
| UI smoke test (headless Edge) | 13 checks pass: build, edit, save/reopen, editor export = CLI bytes, language, impostor preview |
| Browser pane by hand | impostor view, side by side, view tint, top and side angles |
| Every README command as written | all exit 0 (`new`, `validate`, `build`, `export`, `export --impostor`, `nodes`, `import`, `pack`, `unpack`, quick start) |
| Khronos glTF validator | 0 errors, 0 warnings (plain, textured, with impostor) |
| three.js loaders | GLB, glTF, FBX, OBJ, USDA load with the same triangle totals |
| Unity 6000.6 FBX import (`scripts/unity_fbx_check.py`, textured broadleaf) | file scale 1, LOD Group with 3 levels, 2 submeshes per LOD, uv0–uv2 and colours on every vertex, Standard materials with base colour and normal maps; throwaway project deleted |

## Preset measurements (LOD0 / LOD1 / LOD2 triangles, height)

| Preset | Triangles | Height |
| --- | --- | --- |
| broadleaf | 11,865 / 3,147 / 800 | 9.0 m |
| conifer | 17,550 / 5,369 / 2,005 | 13.3 m |
| birch | 12,582 / 2,995 / 854 | 10.7 m |
| bush | 4,709 / 1,592 / 481 | 2.0 m |
| colonized | 17,776 / 6,997 / 2,261 | 9.2 m |
