---
type: Reference
title: mesh-and-glb
description: Turn the skeleton into meshes and write GLB/glTF.
tags: [roadmap, done]
---

# mesh-and-glb

**Status:** done · **Priority:** 3 · **Created:** 2026-12-03 · **Updated:** 2026-12-03 · **Depends on:** skeleton-generators · **Origin:** TreeGenerator plan, 2026-12-03

## Goal

Turn the skeleton into meshes and write GLB/glTF.

## What exists today

Done 2026-12-03 (`knowledge/changes/2026-12-03/mesh-and-glb/`): `treegen/mesh/` (tube.py, cards.py), `treegen/nodes/meshers.py`, `treegen/nodes/output.py`, `treegen/io/gltf.py` (GLB/glTF writer and reader), `treegen/export.py`; Khronos glTF-Validator run by `tests/test_node_tools.py` (0 errors, 0 warnings); tests `tests/test_mesh_glb.py`.

## Proposal

- `treegen/mesh/tube.py`: parallel-transport frames, adaptive rings by radius, caps, bark UVs (integer tiles around, length-based v, per-stem offset), junction blend alpha, tangents.
- `treegen/mesh/cards.py`: quad and cross cards, atlas rectangles, pivots, double-sided flag.
- `bark_mesher`, `leaf_mesher`, `tree_output` nodes.
- `treegen/io/glb.py`: GLB and glTF (+ .bin) writer and reader; `treegen export file -f glb`.

## Acceptance (draft)

pytest: watertight-enough rings (no NaN, no zero-area triangles), UV ranges, GLB parses back with the same counts; gltf-validator passes when Node is present. **First milestone: the CLI makes a tree and exports GLB.**
