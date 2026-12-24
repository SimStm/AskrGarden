---
type: Concept
title: Leaf cutouts
description: The mesh a leaf card is made of, drawn over the leaf picture; format, tracing, LODs and the editor panel.
tags: [product, leaves, cards, material, overdraw]
---

# Leaf cutouts

A rectangle around a leaf is mostly empty, and the graphics card pays for every empty pixel. A cutout is an outline that
hugs the picture. It belongs to the material, one per atlas region, in `cutouts`:

```json
{"outline": [[0.22, 0.25], …], "inner": [[0.5, 0.5]], "base": [0.5, 0], "tip": [0.5, 1]}
```

`x` goes across the region and `y` up from its bottom edge, both 0–1. `inner` points are where a leaf can fold. `base` →
`tip` is the direction the leaf grows in: a picture drawn at an angle is turned to follow it. At most 128 points. A row
that is empty or crosses itself is ignored (with a warning) and the leaf stays a rectangle. Code: `treegen/cutout.py`.

## Where it applies

- `leaf_cards` meshes with a `quad` or `cross` card: the outline takes the place of the rectangle, with the same size and
  place. The `custom` card mesh has its own shape.
- LODs below half the detail use the outline without the inner points. Below a quarter, an outline of more than four corners
  goes back to the rectangle: far away the triangles cost more than the empty pixels. So do merged leaves (clusters).
- It is geometry, so every export format carries it.

## Tracing

`trace(mask, vertices, margin)` finds the outline with at most that many corners (4–32) that holds the whole picture and
the least empty space: the convex hull, then fewer corners with the least area added, then corners moved inwards.
`midrib(count, …)` spreads points on the base–tip line. The picture is looked at 160 pixels large. Deterministic, numpy
only. It runs on the server (`POST /api/cutout`): the editor never finds outlines or triangles itself.

## Editor

**Materials** workspace, tab **Cutout and mesh**: the leaf picture with its mesh; find the outline, more or fewer corners,
points on the midrib, drag or add or delete a point, move base and tip, whole card again. It shows how much of the mesh
the picture fills.

## Cost

Fewer empty pixels for more triangles: on the library oak, 8 corners and one inner point take LOD0 from 57,374 to
101,690 triangles, with 61 % of the mesh covered by leaf. The next LODs drop the inner points.

## Samples and library

The 23 leaf pictures that ship with the app have a cutout, in `treegen/leaf_outlines.py`, written by
`scripts/make_leaf_cutouts.py`: four corners when they leave 55 % of the card or less, else six. Leaves whose cards bend
(rows or columns) keep the rectangle. Measured over the 41 projects, 2026-12-23: the area of leaf cards the graphics card
fills drops by 21 to 73 %, about 40 % in the middle; six corners double the triangles of the leaves in the first LODs.

## Limits

- The outline is one piece without holes.
- Two leaves in one region are one outline: give each its own atlas region.
