---
type: Plan
title: Stem hand edit — reshape branches by dragging in the 3D preview
description: A modifier node that stores per-stem hand edits (move, bend, rotate, scale, delete) made by dragging in the preview, applied on top of the procedural result.
tags: [roadmap, modifiers, skeleton, editor, viewport]
---

# Stem hand edit: reshape branches by dragging in the 3D preview

**Status:** pending · **Priority:** — · **Created:** 2026-12-03 · **Updated:** 2026-12-03 · **Depends on:** — · **Origin:** owner's request of 2026-12-03 (item 10 of the second improvement list): edit the shape of a branch after generation by dragging it in the 3D editor

## Goal

After the graph has generated a tree, let the user pick one branch in the 3D preview and drag it: bend it, turn it
around its base, lengthen or shorten it, or remove it; everything that grows on it follows. The edit is part of the
document, survives a reload and is deterministic.

## Today

- Every generator emits a `Skeleton` of `Stem`s (`treegen/skeleton.py`) with `node`, `seed`, `level`, `parent` and
  `parent_t`; modifiers (`bend`, `prune`, `wobble` in `treegen/nodes/modifiers.py`) are skeleton in, skeleton out.
- The editor never builds geometry (`knowledge/rules/one-pipeline.md`): the preview shows a GLB and receives the
  stem polylines for the skeleton overlay (`web/src/components/Viewport.tsx`). There is no picking and no gizmo
  on stems.

## Assessment

Difficulty: **moderate**. The geometry is the easy part (rotate or offset a stem's points and carry its children).
The hard part is **identity**: a hand edit must find "the same branch" again after the user changes a parameter
upstream. Changing a count or a seed re-rolls the stems, and an index-based edit would then land on another branch.

## Proposal

- A `stem_edit` modifier node (skeleton in, skeleton out) holding a list of edits, each
  `{key, op, …}` with `op` one of `rotate` (axis-angle at the base), `bend` (curvature toward a direction, growing
  to the tip), `scale` (length), `offset_tip` (drag the tip; the points follow with a falloff) and `remove`.
- **Stable key**: generator `node` id + `seed` of the stem's stream + `level`; fallback parent key + `parent_t`
  rounded; when a key is missing, re-match by the nearest base point within a tolerance, and report edits that find
  no stem as warnings ("2 hand edits no longer match a branch") instead of applying them elsewhere.
- **Editor**: pick a stem by ray against the skeleton polylines, show a small handle at its tip and base, and on
  drag send the *intent* (node id, key, op, values) as a parameter edit; the server rebuilds as for any other
  edit. No geometry in JavaScript. While dragging, the overlay line of that stem may move for feedback, then the
  rebuilt mesh replaces it.
- Undo, copy and reset come from the normal parameter history; "clear hand edits" on the node.

## Open questions

- Is losing an edit when the generator's stem count changes acceptable, as long as it is reported? (The alternative,
  freezing the generated skeleton into the document, ends procedural editing above that node.)
- One `stem_edit` node per graph (inserted automatically on the first drag, before the meshers), or wherever the
  user puts it?
- Should leaves be draggable the same way, or only stems?

## Draft acceptance

- Drag a branch tip in the preview: the branch bends, its children and leaves follow, the document holds the edit.
- Change the seed of an unrelated node: the edit stays on the same branch. Change the branch count: orphaned edits
  are listed as warnings.
- Same document → same bytes; unit tests for each op and for key matching; node catalog, web-editor doc and README
  updated.
