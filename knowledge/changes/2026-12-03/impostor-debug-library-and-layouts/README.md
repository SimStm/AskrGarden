---
type: change
title: Impostor debug and bake cache, library categories, saved layouts, texture packs
description: Second round of owner feedback on the editor - impostor debug that matches the reference, a bake cache, library folders by category, named layouts, dock resize and drop rules, tidy sample graphs, .pbrpack import, card back sides.
tags: [editor, impostor, library, layout, dock, texture-pack, vegetation-cards]
---

# Impostor debug and bake cache, library categories, saved layouts, texture packs

- **Date:** 2026-12-03
- **Task:** owner feedback, 13 items (hub thread `criar-o-treegenerator-gerador-de-arvores-por-nodes`; no issue id).
- **Repositories:** TreeGenerator (code, docs), PBRGenerator (roadmap item `texture-pack-export` only).

## What changed

| # | Request | Result |
| --- | --- | --- |
| 1, 2 | Impostor debug like the reference, live | Five panels redrawn on every camera move: 3D dome with the camera, active atlas cells, nearest frame with parallax arrows, per-ray overlap, card strips; the purple tint became a cyan wireframe of the card |
| 3 | Impostor looks odd next to the mesh | Measured in the browser: geometry was right (parallax raises silhouette overlap with the mesh from about 0.55 to 0.70); the lighting was wrong (far darker and more saturated). New light model fitted to the mesh: `shade = (0.7, 0.2, 0.06)`. Remaining blur is resolution (256 px per view by default) |
| 4 | Impostor settings are confusing | `Param.fields`: one labelled, explained control per key of the `impostor` object |
| 5 | Cache the bake, button to re-bake | `<library>/.cache/impostors/<key>/`, `stale` flag, **Bake impostor again** enabled only when stale |
| 6 | Library structure and categories | `trees|bushes|grass/<category>/`, `textures`, `exports`, `layouts`, `thumbnails`, `.cache`, `.trash`; save dialog with kind and category (free text, suggestions); `GET /api/library`, `POST /api/adopt` |
| 7 | Tidy graphs in every example | `scripts/layout_samples.mjs` runs the editor's ELK layout and writes `treegen/layouts.json`; generators apply it (`new_document(layout=)`) |
| 8 | Texture pack from PBRGenerator | `.pbrpack` format, `treegen/texpack.py`, CLI `import` / `pack-textures`, `POST /api/texpack`, **Import texture pack…**; roadmap item in PBRGenerator |
| 9, 10 | Saved layouts, new default | `<library>/layouts/<name>.json`, `/api/layouts*`, View → Layout; default Preview, Properties + Nodes, Graph + Problems; old default kept as Classic |
| 11 | Resize and docking | A border pushes the panels beside it (8 % minimum, cascade); edge bands and outer splits take whole screen areas |
| 12 | Node drop position | Tracks the real pointer and converts with `screenToFlowPosition` |
| 13 | Refinements | Preview bars and gizmo stack in one column; texture picker lists project, library and examples; cards can render their own back (`back: "render"`); README screenshots refreshed |

## Decisions

- The bake key leaves out the `editor` block, so moving nodes never marks a bake stale; it includes the files a
  document uses, so a changed texture does.
- A stale bake stays on screen instead of being replaced by a spinner: a 20 s wait per edit made the impostor view
  unusable while tuning a tree.
- Sample positions come from a generated table, not from a Python layout: a second layout algorithm would never
  match ELK exactly.
- For an unsaved document a texture pack is unpacked under `<root>/uploads/textures/`, where its relative paths
  resolve, not in the library.
- Cards with a rendered back are single-sided: a two-sided front quad would show through the back quad.

## Follow-up, same day: the impostor was missing from exports

The owner exported trees for Unity and found LOD0 to LOD2 but no impostor. Cause: `impostor.enabled` is off by
default and no sample turns it on, while the preview bakes it anyway, so nothing on screen said it would be left
out. Change: `api.export(…, impostor=None | True | False)`, `impostor` on `POST /api/export`, **Include impostor**
in the export dialog, and two warnings in the export result (left out because the node has it off; a format
without the card). Test: `tests/test_server.py::test_export_impostor_flag`.

Roadmap from the same conversation: `vegetation-shader-research`, `unity-impostor-shader` (new) and
`unity-wind-shader` (scope widened to the whole vegetation shader); `unreal-materials` and `godot-shaders` now
depend on them.

## Verification

- `python -m pytest -q tests`: 253 tests pass (the UI smoke test is flaky when another Edge test profile is still
  open; its timeout went from 180 to 300 s).
- `web`: `npm test` (layout rules) and `npm run build` pass.
- Seen in a browser: debug panels updating during a drag, bake button states and cache hits, impostor fields,
  save dialog with a new category, border push, edge docking, node drop under the pointer, a tidy species graph,
  the Layout menu, a 413 px wide preview.
- Not seen in a browser: dropping a `.pbrpack` on a node, the "own back side" toggle, back-render cards in an engine.

## Docs

`knowledge/product/impostors.md` (debug panels, bake cache, fields), `web-editor.md` (library, layouts, routes,
preview bars), `textures-and-materials.md` (packs), `export-options.md` (card backs), `README.md`, `CHANGELOG.md`.
