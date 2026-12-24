---
type: Change
title: Leaf cutouts
description: Leaf cards can use a mesh that hugs the picture, found automatically or drawn by hand, per atlas region.
tags: [leaves, cards, material, performance]
---

# Leaf cutouts

- Task: owner's request (2026-12-22): mesh editing for leaves.

## What changed

- `pbr_material.cutouts` and `treegen/cutout.py`: format, tracing and triangles in numpy: [`leaf-cutouts.md`](../../../product/leaf-cutouts.md).
- **Cutout and mesh** panel in the Materials workspace; `/api/cutout`.

## Checks

- `tests/test_cutout.py`, `web/tests/cutout.test.ts`; UI smoke with a drawn leaf.

## Not done

- The samples still use whole cards.
- The gain in frame time was not measured.
