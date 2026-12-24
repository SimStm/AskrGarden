---
type: Concept
title: Hand editing
description: Change, hide and draw single branches in the 3D view while the tree stays procedural; how the edits are stored and named.
tags: [product, stems, editor, edits, viewport]
---

# Hand editing

Rules grow the tree; hand edits change single stems on top of them. They live in the `edits` param of the generator that
grew the stem (`trunk`, `branches`, `space_colonization`, `lsystem`), so they travel with the project, undo like any other edit and work without the
editor (CLI, MCP). Code: `treegen/stem_edits.py`; editor: `viewportStems.ts` (pointer and lines), `stemEdit.ts` (what an
edit means for the document), `StemPanel.tsx` (numbers).

## Rows

| Row | Does |
| --- | --- |
| `{"stem": path, "hide": true}` | takes the stem out, with everything on it |
| `{"stem": path, "hide": false}` | brings back a stem a rule took out (`collision-pruning.md`) |
| `at` (0–1), `turn`, `tilt` (degrees) | place on the parent, turn around it, lean away from it |
| `length`, `radius` | factors of what the rules gave |
| `bend`: `[[t, dx, dy, dz], …]` | how far the stem is moved (m) at each place along it; smooth between, zero at the base |
| `{"draw": n, "on": path, "at": t, "points": […], "radius": m}` | a new stem; points count from where it starts. With `on` empty it stands at `from` |

## Names

A stem is named by its path: `trunk:0/boughs:3` is child 3 that the node `boughs` grew on stem 0 of `trunk`. Drawn stems
number from 1,000,000. The path does not depend on how many stems came before, so changing another branch or a node
elsewhere keeps the edits in place. When a rule no longer grows the named stem, the row waits: nothing breaks, and it
applies again if the stem returns.

A node applies its edits right after it grows its stems, before the next node runs. What grows later (twigs, leaves)
follows. The random numbers of a stem come from its own number (`Skeleton.numbers`), not from its order in the list, so
hiding or drawing a branch does not re-roll the others.

## Editor

The 3D view has three tools: **Rules** (orbit only), **Branch** (click a stem, drag its handles, `Delete` hides it) and
**Draw** (press on the bark and drag). The **Branch** tab of the properties shows the numbers of the chosen stem and how
many edits the tree holds, and clears them. The stems on screen come from `POST /api/stems`, asked only while a tool is on.

## Limits

- `hide: false` only matters for `branches`, the one node that prunes.
- Single leaves are not edited by hand; the leaf cutout is (`leaf-cutouts.md`).
