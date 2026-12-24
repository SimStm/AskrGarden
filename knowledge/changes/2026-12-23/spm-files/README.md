---
type: Change
title: Imported .spm trees keep their shape, colours and seasons
description: The import places every branch, leaf and frond where the file has it, with its colours, light, seasons, wind, LODs and capsules; new .spm files open with bark and leaves.
tags: [import, export, spm, materials, seasons, wind]
---

# Imported `.spm` trees keep their shape, colours and seasons

- Repository: TreeGenerator (this one).

## What changed

- **Places:** `trunk`, `branches`, `leaves` and `fronds` have `placement = saved`; caps and knots can name single stems.
- **Growth:** the `force` node, children that end on a ball, trunk relief and root flare, leaves turned and bent one by one, and
  curves that read further up the tree. All of them work on any tree, imported or not.
- **Chance:** the numbers of each part are kept (`saved_draws`), and parts changed by hand keep their change.
- **Colour:** sliders of each map, colours read as sRGB, light through the leaves, the sun and sky of the file in the preview.
- **Also read:** seasons, wind, LODs and collision capsules.
- **Written:** a new `.spm` has its window, root node, material lists and a card for the leaves, so it opens dressed.

Details and limits: [`spm-import.md`](../../../product/spm-import.md) and [`spm-export.md`](../../../product/spm-export.md).
