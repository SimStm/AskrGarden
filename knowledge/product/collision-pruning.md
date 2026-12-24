---
type: Concept
title: Collision pruning
description: Leaving out leaves and branches that grew into each other - the three params, how the ones that stay are chosen, and what it costs.
tags: [product, leaves, branches, pruning, performance]
---

# Collision pruning

Leaves and branches are placed one by one without looking at the others, so some land inside each other or inside the
trunk. Three params leave those out. All are off by default. Code: `treegen/spacing.py`.

| Param | Leaves out |
| --- | --- |
| `leaves.spacing` | leaves whose middles are closer than this times their mean size |
| `leaves.clear_of_bark` | leaves inside a stem other than their own (twigs far thinner than a leaf do not count) |
| `branches.clearance` | branches closer to another than this many meters plus both radii |

## Who stays

- Of a pair that is too close, one stays, by a fixed priority: a random one for leaves; for branches the older node wins,
  then the thicker. The result does not depend on the order of the work, and the same file gives the same tree.
- The first 20 % of a branch may touch what it grows next to. A branch never counts against the one it grows from.
- A pruned branch is **hidden, not removed**: it keeps its number, so the others do not re-roll. What would grow on it is
  gone too.
- A hand edit wins: `"hide": false` brings a pruned branch back (`hand-editing.md`).

## Numbers

English oak of the library: `spacing` 0.5 keeps 2,979 of 7,386 leaves; `clearance` 0.1 m keeps 407 of 506 branches. The
search uses a grid, one per size, so its cost grows with the number of things, not with its square.

## Limits

- Leaves are compared by their middle and size, not by their exact outline.
- Branches do not grow around each other, they are left out.
