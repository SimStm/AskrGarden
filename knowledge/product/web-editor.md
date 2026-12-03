---
type: Concept
title: Web editor
description: Layout, stack and server contract of the local node editor with its three.js preview.
tags: [product, web, editor, react-flow, three]
---

# Web editor

## Stack

Vite + React + TypeScript in `web/`, React Flow (`@xyflow/react`) for the graph, three.js for the viewport (plain
three, no extra wrapper), all npm packages inside `web/node_modules`. `npm run build` writes `web/dist/`, which the
Python server serves. During development, `npm run dev` proxies `/api` to the Python server.

## Layout

- **Top bar**: project name, Open / Save / Save as, Export (format, LODs, folder), PT / EN switch, Copy CLI.
- **Left**: node library (search, grouped by family as in `node-catalog.md`), drag to the graph.
- **Centre**: the graph. Typed ports are coloured by value type; a wrong connection is refused with a tooltip.
- **Right**: the 3D viewport (orbit camera, ground grid with a 1 m scale, light direction, wireframe, show skeleton,
  LOD selector, stats: vertices, triangles, stems, leaves, build time) above the **inspector** of the selected node
  (its params with bilingual help, curve widgets, file pickers for textures).

## Server contract

`treegen/server.py`: Python standard library `ThreadingHTTPServer`, bound to 127.0.0.1, refuses requests whose
`Host` is not local, and confines every path to the working folder (`--root`, default the current folder; a path
outside answers 403). All JSON, all through `treegen.api`:

| Route | Does |
| --- | --- |
| `GET /api/nodes` | node catalog (ports, params with kind, group, range and varying flag, defaults, pt/en help) |
| `GET /api/presets` | preset names for the New menu |
| `GET /api/projects` | `.treegen.json` files under the root (Open menu) |
| `GET /api/files?ext=.png,.json&project=` | files for pickers; paths relative to the project's folder when given |
| `GET /api/project?path=` / `POST /api/project` | open / save; save validates first and refuses blocking errors |
| `POST /api/new` | a preset document (`{preset}`), not saved |
| `POST /api/validate` | `{ok, errors, warnings}`, each with node id and param path |
| `POST /api/build` | `{doc, path, lod}` → `{ok, glb, bytes, stats, warnings, skeleton, server_ms}` or `{ok: false, errors}` |
| `POST /api/impostor` | `{doc, path}` → `{ok, metadata, base_color, normal_depth, server_ms}`: bakes the impostor as on export (even with `impostor.enabled` off); the ids are blobs |
| `GET /api/blob/<id>` | a preview result kept in memory (the last 12): build GLBs and impostor atlas PNGs; `GET /api/glb/<id>` is the same route |
| `POST /api/export` | `{doc, path, formats, out_dir}` → writes `out/exports/<name>/` (or the folder given), returns the file list |
| `POST /api/import` | reads a mesh or a PBRGenerator manifest, returns what was found |
| `GET /api/file?path=` | serves a file under the root (textures) |
| anything else | static files from `web/dist/` (SPA fallback to `index.html`) |

Builds take a lock (one at a time); the editor cancels an older request when a newer edit arrives. The editor sends
the whole document (minus `editor` positions, which never change geometry) on every change, debounced 150 ms; the
server's per-node cache makes unchanged parts free. The skeleton (stem polylines with level) comes back with each
build for the skeleton overlay.

## Detached nodes

Issues on nodes that do not feed `tree_output` (directly or through other nodes) are **warnings**
("not connected to the output: …"), not errors: a half-built branch of the graph never blocks a build or a save.
`treegen.graph.split_issues` decides this for the CLI, the API and the editor alike. The graph draws such a node
with a dashed yellow border; a node with a blocking error gets a red border and its message.

## Viewport

three.js with orbit camera, room environment light plus a sun with shadows, a 1 m grid, wireframe, skeleton overlay
(coloured by level) and an LOD selector. glTF viewers multiply the base colour by `COLOR_0`, which holds wind data
(`engine-data.md`), so the preview turns vertex colours off and offers a **vertex data** view instead: it shows one
channel of `COLOR_0` (r flutter, g phase, b bend, a AO) as grey.

The LOD selector ends with **Impostor**: the server bakes the impostor (`POST /api/impostor`, seconds; the status
says "Baking impostor…") and the viewport draws it with the shader in `web/src/impostor.ts` instead of the mesh.
Toggles: blend 3 views, parallax, show views, side by side (`impostors.md`, Display). `window.__treegenView` holds
the viewport's three.js objects for the smoke test and console debugging.

## Editing

- Library: search, grouped by family; drag, double-click or "+" adds a node near the centre of the view.
- Connections: typed handles coloured by value type; wrong type, self-feed and cycles are refused while dragging; a
  single input keeps only its newest edge, a multi input (square handle) keeps all. Logic in `web/src/docOps.ts`
  (unit tests in `web/tests/`).
- Inspector: params grouped as in the registry (main, advanced, textures…), with slider + number, colour picker
  (linear values, sRGB picker), varying values (constant, ± variance, curve over a domain), texture slot picker
  (file, colour space, channel, normal convention, invert), and a re-roll button (`seed_offset` + 1).
- Undo / redo (Ctrl+Z / Ctrl+Y; edits to one param within 800 ms merge), Save (Ctrl+S), Save as, Copy CLI, seed field
  with re-roll, PT / EN switch (remembered in the browser), `?project=<path>` in the URL opens a project.

## Tests

- `web/tests/*.test.ts` (`npm test`, Node's own runner with type stripping): graph edit rules.
- `scripts/ui_smoke.mjs` (wrapped by `tests/test_ui_smoke.py`, skipped without node, a browser or `web/dist`): starts
  the server and a headless Edge/Chrome through the DevTools protocol (no extra npm package) and checks: a sample
  builds, the graph draws, a param edit rebuilds, Save as + reopen gives the same document, the editor's export
  equals the CLI's bytes, the language switch, the impostor preview (baked, drawn in place of the mesh, side by
  side), no console errors. `--screenshot` refreshes `docs/images/editor.png` and `docs/images/impostor.png`.

## Rules

- No geometry in JavaScript (`knowledge/rules/one-pipeline.md`).
- No parameter text in the UI code: labels, help and ranges come from `/api/nodes`; only chrome strings live in
  `web/src/i18n.ts`.
