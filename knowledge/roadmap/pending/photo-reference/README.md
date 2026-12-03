---
type: Plan
title: Photo reference — a starting graph from tree photos and traced branches
description: Import one or more photos of a tree, mark the tree and trace its main branches in the editor, and get a starting node graph (crown volume, trunk, first branch level, colours). numpy only.
tags: [roadmap, editor, photo, inverse-modelling, generators]
---

# Photo reference: a starting graph from photos and traced branches

**Status:** pending · **Priority:** — · **Created:** 2026-12-03 · **Updated:** 2026-12-03 · **Depends on:** — · **Origin:** owner request (2026-12-03): import a photo of a tree and get a first version of its node graph; the owner wants to paint or trace the branches to help the deduction

## Goal

The user imports one or more photos of a tree (or of a kind of tree), marks the tree, traces its trunk and main
branches over the photo, and gets a **starting node graph** that looks like it: crown shape, trunk height and lean,
the first branch level, bark and leaf colours. It is a first version to edit, not a reconstruction: the result stays
an ordinary graph of our nodes.

No AI model: numpy only (the 3D lift with a depth model is the separate item `photo-depth-lift`).

## Today

- `treegen/nodes/generators.py`: `volume_shape` already has a `profile` shape (radius by height), which a photo
  silhouette maps onto directly; `space_colonization` fills a volume with branches; `trunk` and `branches` take
  counts, angles and length curves.
- `treegen/presets.py`: how a full graph (skeleton row + meshing row) is built in code; a fitted graph can reuse
  `_node`, `_edges`, `_meshing_edges` and `_layout`.
- `treegen/server.py`: `/api/new` makes a document from a preset; `/api/import` reads files; preview blobs are kept
  by `State.keep`.
- `web/src/components/Viewport.tsx`: the three.js preview (no background image yet).
- Nothing reads images apart from texture loading in `treegen/material.py` (PNG via our own reader).

## Proposal

The work flows in five steps, from importing the photos to editing the result.

1. **Photo import (editor).** Drop one or more photos into a new "Photo reference" panel. For each photo, the user
   gives:
   - the view (front, side, other);
   - the scale, as a line drawn on the photo with its height in meters (or just the tree height).
   - Photos are copied beside the project (`<project>_ref/`) and listed in a new `references` block of the
     document. That is a schema bump with a migration and a fixture (`knowledge/rules/file-format.md`).
2. **Mark the tree.** A box around the tree, then a brush with two modes:
   - **tree**, which adds to the mask;
   - **not tree**, which removes from it. This is needed because background trees share the same greens (see the
     fig-tree example photo of 2026-12-03).
   - A colour-based first guess fills the mask automatically: HSV ranges for foliage green and bark brown. The brush
     only corrects it.
3. **Trace the branches.** A polyline tool draws the trunk and the main limbs. Each stroke carries:
   - a parent;
   - a width at both ends, dragged with handles.
   - An optional "auto-trace" proposes strokes from the bark mask: Zhang–Suen thinning in numpy, then a graph of the
     skeleton pixels, pruned of short spurs. The user accepts, moves or deletes them.
4. **Fit (core, `treegen/fit/photo.py`).** It turns the masks, strokes and scale into parameters:
   - **Crown:** the foliage silhouette, measured as width by height, becomes a `volume_shape` `profile`. With
     several views, the profile takes the narrower view at each height, a cheap visual hull.
   - **Trunk:**
     - length to the first fork;
     - base radius, from the stroke width and the scale;
     - lean angle and wobble, from how far the stroke bends away from its chord.
   - **First branch level:**
     - count;
     - insertion range along the trunk;
     - angle as a curve;
     - length relative to the parent, as a curve;
     - gravity / up bend, from the end direction of each stroke.
   - **Deeper levels:** default ratios per tree type, or `space_colonization` inside the crown volume when the
     traced limbs are few.
   - **Colours:** the median bark and leaf colours become the `base_color_factor` of the two materials.
   - Output: a full document built with the preset helpers, with every fitted value written as ordinary params.
     The same input always gives the same document (`knowledge/rules/determinism.md`).
5. **Compare and edit.** The photo is shown as a backdrop in the viewport, at the matching camera angle and scale.
   The user tweaks the graph by eye. A "Re-fit" button reruns step 4 and keeps the node ids.

Other surfaces:

- **API:** `api.fit_from_photos(refs, strokes, options) -> document`.
- **Server:** route `POST /api/fit`.
- **CLI:** `treegen fit photo.jpg --height 9 -o out\fig.treegen.json`, using the auto mask and auto-trace only.
- **Image reading:** PNG through our own reader; JPEG has no stdlib decoder. Options:
  - the editor converts the photo to PNG in the browser (canvas) before upload: no new dependency, and the
    preferred route;
  - or Pillow, which needs the owner's yes.

## Open questions

- **Trunk split:** many trees, like the fig in the example photo, split into several limbs at about the same height.
  There are two ways to cover it:
  - a dedicated "fork" option on `trunk` or `branches` (codominant stems);
  - many branches in a short range near the trunk top.
  - The first option is cleaner, and useful without photos too. Should it be its own item first?
- **Brush strokes:** store them as vector paths (small and editable) or as mask images?
- **Several photos of different trees of one kind:** should they average into one graph, or give a variant range
  (see `variants-batch`)?

## Draft acceptance

- **Fig-tree example:** the example photo, with a box, a few brush corrections and about ten traced limbs, gives a
  graph whose preview, seen from the same angle, matches:
  - crown width and height within 15 %;
  - trunk-to-first-fork height within 15 %;
  - limb count within ±2.
- **Without tracing:** a plain photo on an even background (sky) gives a usable graph with auto-mask and auto-trace
  only, from the CLI.
- **Tests:**
  - the fit is deterministic;
  - synthetic masks and strokes, rendered from a known preset, give back parameters close to the preset's;
  - schema migration fixture for `references`.
- **Editor:** the UI smoke test covers import → mask → trace → fit → preview.
- **Docs:**
  - help for the new params in both languages;
  - `knowledge/product/photo-reference.md`;
  - README section.

## Sources

- Stava et al., "Inverse Procedural Modeling of Trees", Computer Graphics Forum 2014: fit generator parameters to a
  reference instead of rebuilding its geometry.
- Tan et al., "Single Image Tree Modeling", ACM TOG (SIGGRAPH Asia) 2008: user strokes over a photo to guide branch
  recovery.
- Zhang and Suen, "A fast parallel algorithm for thinning digital patterns", CACM 1984: mask → one-pixel skeleton.
