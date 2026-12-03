---
type: Plan
title: Stem fork — a trunk that divides into several limbs
description: A way to split a stem into two or more co-dominant limbs at a height, for decurrent trees such as figs, oaks, acacias and mango trees.
tags: [roadmap, generators, skeleton]
---

# Stem fork: a trunk that divides into several limbs

**Status:** pending · **Priority:** — · **Created:** 2026-12-03 · **Updated:** 2026-12-03 · **Depends on:** — · **Origin:** photo-to-tree discussion (2026-12-03) and the sample library: many broadleaf trees have no single trunk above the first fork

## Goal

Model trees whose trunk ends in a fork: the trunk stops at a height and two to six limbs of similar thickness
continue from that point, each of which may fork again.

## Today

- `treegen/nodes/generators.py`: `trunk` always runs to the top; `branches` adds children that are thinner than the
  parent (`radius_ratio`) and leaves the parent's tip in place; `split_tip` on `branches` splits only branch tips.
- The sample library imitates forks with a short trunk and many thick branches in a narrow range near its top
  (`treegen/presets.py`), which leaves a stub and a visible step in thickness.

## Proposal

- A `fork` node (skeleton in, skeleton out): for the selected stems, cut the stem at `at` (0–1), then start
  `count` limbs there with `angle`, `length` (of the removed rest), `twist` and a shared radius from the pipe model
  (child radius = parent radius × count^(−1/exponent)), so thickness is continuous. `repeat` forks the new limbs
  again with decaying length.
- Bark mesher: blend the ring at the fork so there is no step (a shared first ring per limb, offset by the limb
  directions).
- Presets that gain from it: fig, oak, mango, acacia, olive, jacaranda.

## Open questions

- A separate node, or a `fork` group of params on `trunk` and `branches`? The node is simpler to explain and
  composes with every generator.
- Does the join need real geometry (a welded Y), or is overlapping tubes enough at game distances?

## Draft acceptance

- A fig-like sample: 2 m trunk, 4 limbs, each forking once; no stub above the fork; thickness continuous across it.
- Deterministic; unit tests for radii and for stem parent/child links; node catalog and README updated.
