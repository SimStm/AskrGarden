---
type: Change
title: Files outside the app, viewport gizmo, node icons, leaf shaping, atlas and vegetation cards
description: Trees are saved, opened and exported anywhere on the computer with a default library in Documents; thumbnails are saved with each tree; the preview gets an axis gizmo, icon toolbars and impostor debug panels; nodes get their own icons; leaf cards can be subdivided and folded; export can pack one atlas and write crossed vegetation cards.
tags: [change, web, editor, files, viewport, impostor, export, atlas, leaves]
---

# Files outside the app, viewport gizmo, node icons, leaf shaping, atlas and vegetation cards

- **Origin:** owner's request of 2026-12-03 (second improvement list, items 1 to 13); thread
  `criar-o-treegenerator-gerador-de-arvores-por-nodes` of the unity.playbook hub (local file, no URL).
- **Repositories:** tree-generator.
- **Roadmap:** not from a roadmap item. Item 10 (hand-editing a branch in 3D) was assessed, not built:
  `pending/stem-hand-edit`.

## What changed

| Request | Result |
| --- | --- |
| 1. Save as on the computer; save back to a file opened from it | Own file dialog (`FileDialog.tsx`, `GET /api/browse`); Ctrl+S writes to the opened file; a new tree or an example asks where |
| 2. Open, export and save outside the tool | API paths may be absolute; the export folder is chosen with the dialog; nothing is written to `out/` by default |
| 3. App folder keeps the originals | The app folder (`--root`) holds the examples, shown read-only as "Examples" in the gallery |
| 4. Default folder in the settings | Library, default `<Documents>/AskrGarden` (found per system), changed in Preferences → Files or `serve --library`; `GET/POST /api/settings` |
| 5. Minimap can be folded | Fold button on the minimap, remembered (`graph.minimapCollapsed`) |
| 6. Thumbnail saved with the tree | Sidecar `<name>.treegen.png` written after each save; the gallery renders one only when it is missing or stale |
| 7. Vegetation textures and simple impostor | `cards` export: 1 to 4 crossed planes (billboard, X, star) with colour and normal maps and a small mesh (`treegen/vegcards.py`) |
| 8. Several files or one atlas | `atlas` export: all materials packed into one texture set with the UVs remapped (`treegen/atlas.py`) |
| 9. Leaf mesh shaping | `leaf_mesher`: `subdiv_x`, `subdiv_y`, `fold`, `curl`, `cup`, `twist`, `shape_jitter` (`treegen/mesh/cards.py`) |
| 10. Drag a branch in 3D | Assessed only: roadmap `pending/stem-hand-edit` |
| 11. Icons per node, arrows in the menu | `web/src/nodeIcons.tsx` (original drawings) in the Nodes panel, node headers and the context menu, with submenu arrows |
| 12. 3D-editor preview controls | Axis gizmo (`AxisGizmo.tsx`) instead of the view list; icon rows for LOD and shading |
| 13. Impostor debug | Debug toggle: camera on the octahedron, atlas cells and weights, nearest frame, overlap, quad fill (`ImpostorDebug.tsx`) |

## Decisions

- **Two folders**: the app folder is confined and read-only in spirit; the library is the user's. Relative API paths
  stay confined to the app folder, absolute paths are allowed because the server is local, single-user, bound to
  127.0.0.1, and now also refuses non-local `Origin` headers. `/api/file` serves only texture and mesh extensions.
- **Documents stay portable**: no absolute path is ever written into a document. Saving into a folder that cannot
  reach the old references copies the files beside the new project.
- **Own file dialog, not the browser's**: the File System Access API is Chromium-only and cannot return a real
  path; the server needs one to write textures beside the project.
- **Atlas limits** (`knowledge/product/export-options.md`): bark keeps tiling in V by baking a power-of-two number
  of repeats; a triangle wider than one repeat in U is squeezed (counted in the manifest, 0 on the samples); mips
  above level 2 mix neighbouring regions; the impostor stays a separate asset.
- **Leaf shaping defaults are flat**: with every new param at its default the 4-vertex card is byte-identical to
  before, so existing documents and tests do not change.
- **Gizmo and debug panels are overlays** driven by the camera's `change` event: no second WebGL context, no
  permanent animation loop.

## Checks

- `python -m pytest -q tests` and the UI smoke test (`scripts/ui_smoke.mjs`, now run with `--library`).
- Server tests for browse, settings, refused origins, saving an example into the library (textures copied,
  thumbnail written); 23 export-option tests; 15 leaf-shape tests.
- Looked at in the browser: save dialog, gallery with examples, node icons, gizmo click and drag, LOD and shading
  rows, impostor debug panels, export with atlas and two-plane cards.

## Known limits

- A tree saved outside the app folder only lists the textures of its own folder in the texture picker.
- Vegetation cards: each plane is one render, so its back shows the same picture mirrored.
- The debug panels use the centre ray; the shader blends per pixel, so weights differ slightly toward the card's edge.
