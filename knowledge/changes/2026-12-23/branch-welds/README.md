---
type: Change
title: Branch welds
description: Branches open onto the bark they leave from; fronds of imported files are turned to meet their leaves.
tags: [mesh, bark, import]
---

# Branch welds, and fronds turned to their leaves

**Why:** a branch was only pushed through the bark of its parent. Now its foot opens onto that bark, as it does on a real tree.

- `bark_mesher` has `weld` (how far the seam reaches past the branch, in radii of the branch; 0 = off, the default) and
  `weld_above` (branches thinner than this share of the trunk are left alone). The rings hidden inside the parent go away; the
  first ring is laid on the parent's bark, with the bark's normals, so the light runs on from one to the other. Off below half detail.
- The `.spm` import fills both from `Skin:Welding`. One spread for all branches, weighted by thickness: a file's spread per
  generator and its blended texture are not kept.
- `treegen/spm_fit.py` tries 24 turns and both mirrors for every frond with leaves, instead of only a rigid turn.
