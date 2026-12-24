---
type: Change
title: Single branches by hand
description: Bend, turn, lengthen, hide and draw single branches in the 3D view; the edits live in the node and survive changes elsewhere.
tags: [stems, editor, edits, viewport]
---

# Single branches by hand

- Task: owner's request (2026-12-22, and 2026-12-03 item 10): roadmap `stem-hand-edit`.

## What changed

- `edits` on `trunk`, `branches`, `space_colonization` and `lsystem` (`treegen/stem_edits.py`): [`hand-editing.md`](../../../product/hand-editing.md).
- Stems are named by path and draw their random numbers by their own number, so an edit does not re-roll the others.
- Tools **Rules**, **Branch**, **Draw** in the 3D view; a **Branch** tab in the properties; `/api/stems`.

## Checks

- `tests/test_stem_edits.py`, `web/tests/stemEdit.test.ts`; UI smoke (bend, hide, draw, undo).

## Not done

- The owner has not tried it with a real mouse yet.
- Edits whose branch is gone are kept but not listed.
