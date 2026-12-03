---
type: Change
title: Engine data and LODs (slice 7)
description: Audit and tests of the wind vertex data and the LOD chain, shadow proxies in FBX, Unity notes from a real import.
tags: [change, engine-data, lod, wind, unity]
---

# Engine data and LODs (slice 7)

- **Roadmap item:** `knowledge/roadmap/done/engine-data-and-lods/` (priority 7).
- **Repositories:** tree-generator.

## What changed

Most of the proposal already landed with the mesh slice (wind layout `treegen_wind_v1`, skeleton-driven LODs,
crown normals and AO, leaf card clusters, shadow proxies in glTF, collision capsules, placement metadata). This
slice checked it against the design and closed the gaps:

- `tests/test_engine_data.py` (10): channel ranges for every preset and LOD (colours 0–1, AO floor, wood AO
  ≥ 0.55, level 0–1, pivots inside the bounds); LOD triangles and screen sizes strictly falling, last LOD ≤ 40 % of
  LOD0; leaf area within 10 % across LODs; a stem's pivot, phase and level identical in every LOD; shadow proxies
  cheaper and without wind data in glTF and FBX; collision capsules on the trunk; the 65,535-vertex warning.
- `treegen/io/fbx.py`: shadow proxies written as `<name>_LOD<n>_Shadow` models (no wind data), as in glTF.
- `knowledge/product/engine-data.md`: what the wind data guarantees across LODs; Unity notes from a real import
  (normal maps picked up, leaves import Opaque, shadow proxies outside the LOD Group).

## Measurements (presets, LOD0 / LOD1 / LOD2 triangles)

| Preset | Triangles | Leaf area m² (LOD0 → LOD2) |
| --- | --- | --- |
| broadleaf | 7606 / 1878 / 468 | 62.0 → 61.6 |
| conifer | 45850 / 16227 / 5012 | 1221 → 1232 |
| colonized | 17776 / 6997 / 2261 | 190.7 → 192.4 |

The conifer is far above the ~10k LOD0 reference of `engine-data.md`: preset tuning belongs to slice 9
(`presets-and-docs`).

## Validation

- `python -m pytest -q tests`: all pass.
- Unity 6000.6.10f1 (`scripts/unity_fbx_check.py`): bark and leaf normal maps assigned, leaf material mode Opaque.
