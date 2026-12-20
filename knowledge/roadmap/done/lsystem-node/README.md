---
type: Reference
title: lsystem-node
description: L-system generator node.
tags: [roadmap, done, generators]
---

# lsystem-node

**Status:** done · **Priority:** - · **Created:** 2026-12-03 · **Updated:** 2026-12-16 · **Depends on:** skeleton-generators · **Origin:** Owner's future list / research, 2026-12-03

## Goal

L-system generator node.

## What was built (2026-12-16)

- `lsystem` generator node in `treegen/nodes/generators.py`: 3D turtle L-system with built-in grammars
  (`binary_tree`, `fern`, `bush`) and custom `axiom`/`rules`; `iterations`, `angle`, `angle_jitter`, `length`,
  `length_decay`, `base_radius`, `radius_scale`, `tip_radius_ratio`, `up_bend`, `wobble`; deterministic from the node
  seed; emits the shared `Skeleton` type (parents before children, children attached on their parent).
- `fern` preset (`treegen/presets.py`) and `samples/fern.treegen.json`.
- Tests in `tests/test_speedtree_nodes.py`; node catalog, README and OKF bundle
  `knowledge/changes/2026-12-16/speedtree-analysis-and-import/`.
- Citation: Lindenmayer, "Mathematical models for cellular interactions in development" (1968); Prusinkiewicz &
  Lindenmayer, "The Algorithmic Beauty of Plants" (1990).

## Open questions

- Stochastic L-systems (rule weights seeded per branch) and context-sensitive rules are not built; the
  `angle_jitter` parameter adds seeded variation to turns only.
