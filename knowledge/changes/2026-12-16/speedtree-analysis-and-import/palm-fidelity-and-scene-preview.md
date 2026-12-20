---
type: Change
title: SpeedTree palm import fidelity and SpeedTree-style preview rendering
description: Fixes the Palm_Desktop.spm conversion to match SpeedTree's shape and triangle budget (frond-on-spine cards, leaf size units, branch angle, spine-only branches, lean bark), and adds a SpeedTree-style preview scene with ground, sun, shadows, live wind, draggable light/wind gizmos, height figure and ruler.
tags: [speedtree, spm, import, frond, palm, preview, wind, editor, gizmos]
---

# Palm import fidelity and SpeedTree-style preview

- **Date:** 2026-12-17
- **Request:** owner compared AskrGarden with SpeedTree side by side using `Palm_Desktop.spm` (crown and counts far
  from the original) and asked for a SpeedTree-like rendering: ground surface, lighting, shadows, wind, draggable
  light and wind direction gizmos, a human figure and a height ruler.
- **Affected repositories:** TreeGenerator (AskrGarden) only.

## Import fidelity (treegen/spm.py, nodes, meshes)

Evidence: SpeedTree Statistics for `Palm_Desktop.spm` (8,498 triangles, bounds Z 40.01 ft ≈ 12.2 m), its generator
properties and official Modeler 10 docs (`knowledge/research/speedtree-modeler-10.md` §8).

| Cause found | Fix |
| --- | --- |
| `Spine:Orientation:Start angle` is an elevation above horizontal (palm shoots 27°), not an angle from the parent tangent; crowns came out narrow | map `angle = clamp(90 - degrees(start angle), 5, 120)`; write-back inverse `ang90` (`rad = π/2 - deg`) |
| `limit_to_parent_rest` clamped frond shoots near the trunk tip to 0.75–1.7 m instead of 4.0 m | imported branch nodes set `limit_to_parent_rest = false` (length + full-parent fraction were already right) |
| `Leaves:Size` is in scene units (feet), was treated as inches above 2 | `_leaf_size` converts feet → metres (clamp 0.02–3.0 m); write-back inverse updated |
| SpeedTree `Frond` is one mesh along its parent spine; importer made paired leaflets (2 cards/stem) and both frond layers selected every level-1 stem | `fronds` node gains `style` (`pairs` / `spine`) and `source_node`; leaf_mesher gains `bend_along_stem` (custom cards bent along their stem); importer maps `Frond` to `style=spine`, `source_node=<parent branch node>`, `size=1.0` multiplier, `bend_along_stem=true` |
| Imported leaves added 2 tip-cluster cards per stem | imported leaf layers use `tip_cluster = 0`, `source_node` set |
| Branch `Skin:Type = 3` is spine-only (no tube); palm Frond Shoots are spine-only, so SpeedTree's 312 branch tris are the trunk alone | spine-only branch levels are left out of the bark meshers (mixed levels meshed with an approximation note) |
| Default bark mesher tessellated far above SpeedTree's game mesh | imported bark meshers use radial sides 3–6, 0.5 rings/m, caps off; imported trunk `segments = 10`, branch `segments = 4` |

Result for `Palm_Desktop.spm`: 8,463 triangles / 6,082 vertices (was 30,348 / 18,952), 11.85 m tall, 7.3 m crown
width; per mesh trunk 120, green fronds 3,475 (25 cards), dead fronds 2,086 (14 cards), palmetto cards 2,758 (197),
cap 24 — matching SpeedTree's 8,498 tris and ~12.2 m × 7.5 m proportions. Test: guarded regression in
`tests/test_spm.py`.

## SpeedTree-style preview (web/src)

- New `scene` background (now default, with a one-time `sceneV2` preference migration): sky/horizon gradient, matte
  beige ground, 1 m grid (major every 5 m), fog, warm sun, hemisphere ambient and soft shadows sized to the tree
  bounds (`viewportDressing.ts`, `viewportFrame.ts`).
- Live wind animation in the vertex shader from the exported wind data (`viewportWind.ts`, simplified `AskrWind.hlsl`:
  flutter, branch bend about the per-vertex pivot, whole-tree sway); driven by `windDir` and `windStrength`.
- Light and wind rotation gizmos (`viewportGizmos.ts`, `data-vp="gizmo-sun"` / `gizmo-wind`): draggable sun handle
  with ground ring (azimuth horizontal, elevation vertical) and wind arrow with ring; `ScenePanel.tsx`
  (`data-scene-panel`) has sliders and the wind checkbox.
- 1.8 m neutral human silhouette and vertical height ruler in metres/feet beside the tree (`data-vp="scale"`), with
  framing that fits the aspect ratio and leaves room for the ruler (`Viewport.tsx`).
- Bilingual pt-BR/en labels; existing data attributes and `window.__treegenView(s)` handles kept.

## Verified

- Python: `pytest -q tests -k "not smoke"` → 516 passed, 1 skipped, 2 deselected; samples and library regenerated
  (`scripts/make_samples.py`, `scripts/make_library.py`); docs node reference regenerated (`scripts/docs_nodes.py`).
- Web: `npm run build` and `npm test` (18 passed); `scripts/ui_smoke.mjs` all checks passed; headless render of the
  converted palm in the editor checked visually (scene, ruler, figure, sun/wind gizmos, wind time advancing, no
  console errors).

## Limits

- Frond shooting angles/gravity are still approximated; dead fronds hang a little more horizontally than SpeedTree's.
- Wind does not displace the shadow map in the preview (shadows use the rest pose); engine shaders do.
- Reopening a patched `.spm` in a licensed SpeedTree Modeler remains unverified (see `roundtrip.md`).
