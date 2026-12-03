---
type: Reference
title: skeleton-generators
description: Skeleton data type and the first generators and modifiers.
tags: [roadmap, done]
---

# skeleton-generators

**Status:** done · **Priority:** 2 · **Created:** 2026-12-03 · **Updated:** 2026-12-03 · **Depends on:** core-graph-and-format · **Origin:** TreeGenerator plan, 2026-12-03

## Goal

Skeleton data type and the first generators and modifiers.

## What exists today

Done 2026-12-03 (`knowledge/changes/2026-12-03/skeleton-generators/`): `treegen/skeleton.py`, `treegen/nodes/generators.py` (trunk, branches, volume_shape, space_colonization), `treegen/nodes/modifiers.py` (bend, prune, radius_rule, wobble), `treegen/nodes/foliage.py` (leaves), presets in `treegen/presets.py`; tests `tests/test_generators.py`.

## Proposal

- `treegen/skeleton.py`: stems (points, radii, parent, level, start offset, seed).
- Nodes: `trunk`, `branches` (spiral/alternate/opposite/whorled/random placement), `leaves` (foliage), `volume_shape`,
  `space_colonization` (Runions 2007), `bend`, `prune`, `radius_rule` (pipe model), `wobble`.
- CLI `treegen build file --stats` prints stems, levels, leaves.

## Acceptance (draft)

pytest per node (counts, ranges, determinism, children start on parents, pipe rule holds within tolerance); a sample document builds under 300 ms.
