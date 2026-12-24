---
type: Change
title: Collision pruning
description: Leaves and branches that grew into each other can be left out, with a fixed rule for which one stays.
tags: [leaves, branches, pruning]
---

# Collision pruning

- Task: owner's request (2026-12-22): features on a par with dedicated tree tools.

## What changed

- `leaves.spacing`, `leaves.clear_of_bark`, `branches.clearance` (`treegen/spacing.py`), off by default:
  [`collision-pruning.md`](../../../product/collision-pruning.md).
- A pruned branch is hidden, not removed, and comes back with the **Branch** tool.

## Checks

- `tests/test_spacing.py`. English oak: `spacing` 0.5 keeps 2,979 of 7,386 leaves, `clearance` 0.1 keeps 407 of 506 branches.

## Not done

- No library species turns it on.
