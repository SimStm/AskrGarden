---
type: Change
title: Desktop-like editor, dock layout, gallery, uploads and export delivery
description: The editor becomes a desktop-style shell with a draggable dock layout, several previews, a thumbnail gallery, loading feedback, full React Flow and dnd-kit interactions, texture upload, a typed and validated inspector, and export as download or zip.
tags: [change, web, editor, ux, dnd-kit, react-flow, gallery, export]
---

# Desktop-like editor, dock layout, gallery, uploads and export delivery

- **Origin:** owner's request of 2026-12-03 (items 1 to 9 of the improvement list); thread
  `criar-o-treegenerator-gerador-de-arvores-por-nodes` of the unity.playbook hub (local file, no URL).
- **Repositories:** tree-generator.
- **Roadmap:** not a roadmap item; it touches `pending/desktop-app` (the browser shell now behaves like an app and
  `treegen serve --app` opens it chromeless; packaging as a real desktop app stays pending). Added to the roadmap in
  the same request: `pending/unreal-materials`, `pending/godot-shaders`, `pending/stem-fork`.

## What changed

| Request | Result |
| --- | --- |
| 1. Desktop look and feel | Title bar with menu bar, status bar, command palette (Ctrl+K), dialogs, toasts, shortcuts, dark / light / system themes, accent and density; `serve --app` |
| 2. Draggable interface | Dock layout tree (`web/src/layout.ts`): drag tabs to split or join, resize gutters, maximise, close and reopen panels, layout presets, up to 6 previews each with its own view, LOD and display options; everything in `localStorage` (`web/src/prefs.ts`, Zod) |
| 3. Gallery | `Gallery.tsx` over `/api/gallery`, `/api/thumb` and `/api/fs`: folder tree, thumbnails rendered by the server, search, sort, grid or list, rename / duplicate / move / delete, templates by category |
| 4. Loading feedback | Progress bar, status spinner, veil on waiting previews, animated edges and busy nodes |
| 5. dnd-kit | One `DndContext`: sortable and dockable tabs, library nodes dropped on the graph, drag overlay, keyboard sensor, modifiers |
| 6. React Flow | Box and multi selection, group move, copy / paste / duplicate, reconnect, snap, minimap, controls, context menus, ELK auto layout (`elkjs`), texture thumbnails and colour swatches on nodes |
| 7. Texture upload | Browse or drop an image from the computer (converted to PNG in the browser), or pick one already in the project; `POST /api/upload` |
| 8. Inspector | Collapsible groups, search, image previews, typed list editors (numbers, points, atlas rectangles), Zod validation with messages, info popovers fed by `/api/nodes` |
| 9. Export | Folder or download (single file or zip), with or without textures; `treegen export --no-textures` |

Server and API side: `/api/gallery`, `/api/thumb`, `/api/upload`, `/api/fs`, `/api/blob/<id>?name=`, new
`/api/export` options, `api.render_thumbnail`, `api.rebase_paths`; "Save as" into another folder rewrites the
relative file paths and returns the rewritten document. Contract in `knowledge/product/web-editor.md`.

## Decisions

- **No UI kit and no Tailwind.** 21st.dev was searched for references (app shells, command palettes, file
  galleries); the components there assume Tailwind + shadcn, so only the patterns were used and the code is our own
  CSS over Radix primitives. Keeps the bundle and the dependency list small.
- **Own dock layout over dnd-kit**, not a docking library: the layout is a small pure tree (splits and tab groups)
  with unit-testable operations, and dnd-kit only reports "tab X dropped on zone Y of group Z".
- **Thumbnails come from the server** (the impostor's CPU rasteriser), so the gallery never builds geometry in the
  browser (`knowledge/rules/one-pipeline.md`) and a thumbnail matches the export.
- **Textures are uploaded as PNG**: the browser decodes JPEG / WebP and re-encodes, so the numpy-only core keeps
  its single PNG codec.
- **One build per distinct LOD on screen**, not per preview.
- Help text stays in the registry; the UI only renders it (`knowledge/rules/node-registry.md`).

## Verification

- `python -m pytest -q tests` and `npm test` in `web/` (numbers in the thread report).
- `scripts/ui_smoke.mjs`: all checks pass (list in `knowledge/product/web-editor.md`, Tests).
- Screenshots refreshed: `docs/images/editor.png`, `editor-light.png`, `editor-layout.png`, `gallery.png`,
  `impostor.png`.

## Notes and lessons

- React error 185 (update loop) came from `info?.warnings ?? []`: a new array on every render fed an effect in the
  graph. Empty defaults that reach effect dependencies must be module constants.
- React Flow reads the Shift key from real key events, not from the mouse event's modifier flag; a test must send
  the key down and up.
- React Flow undoes any scroll of its own container, so `scrollIntoView` on a node leaves a stale rectangle: the
  smoke test clicked 37 px off until the helper skipped nodes inside `.react-flow`.
- A relative texture path is relative to the project file's folder: "Save as" elsewhere broke the textures until the
  save route started rebasing them.
