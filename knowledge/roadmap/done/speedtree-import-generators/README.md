---
type: Reference
title: speedtree-import-generators
description: Map SpeedTree decoration and special generators (Cap, Knot, Fin, Decal, Mesh detail, Zone, Vine, Stitch) on import.
tags: [roadmap, done, speedtree, spm]
---

# speedtree-import-generators

**Status:** done · **Priority:** - · **Created:** 2026-12-16 · **Updated:** 2026-12-17 · **Depends on:** spm-import · **Origin:** SpeedTree analysis (2026-12-16)

## Goal

Cover the SpeedTree generators that the `.spm` import currently skips, so imported trees keep more of their look.

## What was built (2026-12-17)

- `Cap` → `cap` mesher (dome/collar on the parent stem tips; size, height, slope, lip height/thickness, segments);
  new node type `cap` in `treegen/nodes/meshers.py`.
- `Knot` → `knots` mesher (burls along parent stems; count from cached instances, range, size, height, segments);
  new node type `knots`.
- `Fin` → `fins` foliage layer + its own `leaf_mesher` and material; new node type `fins` in
  `treegen/nodes/foliage.py` (flat fin/frill cards along a stem tangent).
- `Decal` → `decals` foliage layer + its own `leaf_mesher` and material (embedded mesh as custom card); new node
  type `decals` (cards tangent to the bark, normal outward).
- `Mesh detail` → `leaves` with the embedded mesh as custom card (`mesh_input` → `leaf_mesher.custom_card`);
  external-only files are skipped and reported.
- Every leaf layer (`Leaf Mesh`, `BatchedLeaf`, `Frond`, `Fin`, `Decal`, `Mesh detail`) gets its own
  `pbr_material` and `leaf_mesher`; materials, referenced textures and embedded card meshes are copied beside the
  converted project (`<name>_textures/`, `<name>_meshes/`).
- `Zone` is a placement helper (its children attach to the zone's parent); `Base`, `BaseRef`, `Stitch`, `Target`,
  `BranchMesh`, `Conversion-Tools`, `Spine` and `Vine` are still reported in `skipped` with their reason (no visual
  geometry or external mesh not converted).

## Open questions (left)

- `Vine` has no dedicated node yet: not in the installed corpus and still reported skipped.
- `Zone` placement regions are not turned into a volume parent; children attach to the zone's parent.

## Acceptance (met)

- Importing templates/samples with Cap/Knot/Fin/Decal/Mesh detail maps them to nodes or reports them with a reason,
  never crashes; covered by synthetic fixtures and guarded real-install smoke tests in `tests/test_spm.py`.
- New nodes have registry entries with bilingual help, tests in `tests/test_speedtree_nodes.py`, node catalog and
  docs site pages.
