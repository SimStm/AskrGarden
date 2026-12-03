---
type: Change
title: Skeleton generators (slice 2)
description: Skeleton type, trunk / branches / volume / space colonization generators, bend / prune / radius rule / wobble modifiers, leaves, sample presets.
tags: [change, generators, skeleton]
---

# Skeleton generators (slice 2)

- **Roadmap item:** `knowledge/roadmap/done/skeleton-generators/` (priority 2).
- **Repositories:** tree-generator only.

## What changed

- `treegen/skeleton.py`: `Stem` (points, radii, parent, level, `parent_t`, seed, node), `Skeleton` (select rules
  `newest_level`, `all`, `not_trunk`, `level_n`; `reattach` keeps children on moved parents), parallel-transport
  frames, smooth noise, fast single-vector cross/normalize.
- `treegen/nodes/generators.py`: `trunk` (multi-stem, lean, wobble, root flare), `branches` (spiral / alternate /
  opposite / whorled / random low-discrepancy placement, varying angle and length along the parent, length of
  parent, up bend and gravity, min radius, forked tips), `volume_shape` (ellipsoid, cone, cylinder, box, height
  profile), `space_colonization` (Runions 2007 with incremental nearest-node search, pipe-model radii).
- `treegen/nodes/modifiers.py`: `bend`, `prune` (level, radius, knock-out, keep-inside volume; descendants follow),
  `radius_rule` (pipe model from the tips down, taper curve, flare), `wobble`.
- `treegen/nodes/foliage.py`: `leaves` with facing modes (`follow_stem`, `face_up`, `face_out`), tilt jitter,
  atlas variant weights, tip clusters.
- `treegen/presets.py`: `broadleaf`, `conifer`, `colonized` (our own parameter sets).

## Decisions

- `select` gained `not_trunk` (leaves on every branch but not on the trunk; needed by space colonization trees).
- A child starts on its parent's axis, so its tube grows out of the parent's bark.

## Verification

`tests/test_generators.py`: counts and ranges, children start on their parents (also after bend, prune and wobble),
levels, placements, determinism, pipe rule, space colonization inside its volume, sample builds under 300 ms.
