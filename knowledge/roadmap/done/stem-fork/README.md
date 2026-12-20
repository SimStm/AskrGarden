---
type: Plan
title: Stem fork - a trunk that divides into several limbs
description: A way to split a stem into two or more co-dominant limbs at a height, for decurrent trees such as figs, oaks, acacias and mango trees.
tags: [roadmap, generators, skeleton]
---

# Stem fork: a trunk that divides into several limbs

**Status:** done · **Priority:** - · **Created:** 2026-12-03 · **Updated:** 2026-12-16 · **Depends on:** - · **Origin:** photo-to-tree discussion (2026-12-03) and the sample library: many broadleaf trees have no single trunk above the first fork

## Goal

Model trees whose trunk ends in a fork: the trunk stops at a height and two to six limbs of similar thickness
continue from that point, each of which may fork again.

## What was built (2026-12-16)

- `stem_fork` modifier node in `treegen/nodes/modifiers.py`: cuts the selected stems at `at`, starts `count`
  co-dominant limbs with `angle`, `length_ratio`, `decay`, `twist`, `up_bend`, `gravity` and `repeat`; limb base
  radius is the cut stem's radius times `count^(-1/radius_exponent)` so the pipe-model thickness is continuous; the
  cut stem keeps no stub above `at` and existing children are reattached.
- `forked_oak` preset (`treegen/presets.py`) and `samples/forked_oak.treegen.json`.
- Tests in `tests/test_speedtree_nodes.py` (truncation, limb start on parent, thickness continuity, repeats,
  determinism, build); node catalog, README and OKF bundle
  `knowledge/changes/2026-12-16/speedtree-analysis-and-import/`.

## Open questions

- A welded Y junction mesh (instead of overlapping tubes) is still open: at game distances the overlapping tubes
  read cleanly; a bark-ring blend at the fork would be a later polish.
- Importing SpeedTree `.spm` branch hierarchies that fork maps to our branch levels; a direct mapping to `stem_fork`
  is not done.
