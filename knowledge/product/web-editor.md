---
type: Concept
title: Web editor
description: Shell, dock layout, gallery, graph and inspector behaviour, and the server contract of the local node editor.
tags: [product, web, editor, react-flow, three]
---

# Web editor

## Stack

Vite + React + TypeScript in `web/`, React Flow (`@xyflow/react`) for the graph, three.js for the viewports (plain
three, no extra wrapper). Also: dnd-kit (`@dnd-kit/core`, `sortable`, `modifiers`, `utilities`) for every drag and
drop, `elkjs` for the automatic graph layout, `zod` for field and preference validation, `radix-ui` for menus,
dialogs, popovers and tooltips, `lucide-react` for icons, `cmdk` for the command palette. No CSS framework: own
CSS variables in `web/src/styles.css` (themes through `html[data-theme|data-accent|data-density]`). All npm packages
live inside `web/node_modules`. `npm run build` writes `web/dist/`, which the Python server serves. During
development, `npm run dev` proxies `/api` to the Python server.

## Shell (desktop-like)

- **Title bar**: brand (the AskrGarden tree icon and wordmark), menu bar (File, Edit, View, Graph, Help), undo / redo / open / save buttons, project name and
  path with an unsaved mark, seed with re-roll, command palette button, theme, language, Export. A thin progress bar
  under it runs while the server builds, bakes, saves or exports. On narrow windows only the project-name block
  shrinks (it clips, never overlaps); CSS media queries then drop text in steps, each label kept as a tooltip: the
  palette shortcut (≤1500 px), the palette text (≤1360), the path (≤1240), the "Seed" label (≤1120), the wordmark
  (≤1000), the Export text and the open / save buttons (≤880), undo / redo (≤720; all still in the menus).
- **Dock**: every block is a panel in a layout tree of splits and tab groups (`web/src/layout.ts`): Nodes (library),
  Graph, Preview (one or more, up to 6), Properties (inspector), Problems. Drag a tab onto another group (centre =
  join as a tab, edges = split left / right / top / bottom), reorder tabs, drag the gutters to resize, double-click
  a tab to maximise it, close a panel and bring it back from the View menu. Presets: default, large preview, three
  columns, four previews (perspective, front, right, top). The global `DndContext` lives in `App.tsx`.
- **Status bar**: build state, counts (vertices, triangles, stems, leaves, build time) and the number of problems.
- **Command palette** (Ctrl+K): every menu command, the panels, layout presets and recent files, searchable.
- **Dialogs**: gallery (open / new), export, preferences, shortcuts, about; confirm and prompt boxes replace the
  browser's own. Leaving with unsaved changes asks first. The About dialog shows the AskrGarden logo, the
  slogan, the origin of the name, the creator with links and the Sims.dev logos (centred, transparent), the treegen version and the working folder.
- **Keyboard**: Ctrl+S / Ctrl+Shift+S, Ctrl+O, Ctrl+E (export), Ctrl+, (preferences), F1 (shortcuts), Ctrl+Z / Ctrl+Y,
  Ctrl+C / Ctrl+V / Ctrl+D, Ctrl+A, Delete, F (fit), L (auto layout), R (re-roll seed), + / - (zoom).

### Brand images

`web/public/` holds `favicon.ico` (16, 32, 48), `icon-192.png`, `icon-512.png`, `apple-touch-icon.png` and
`manifest.webmanifest` (name, colours and icons when the editor runs as an app window); `web/public/brand/` holds the
title-bar icon and wordmark and the About logo, as drawn (no outline, the owner's choice). The Sims.dev logos are
white: the light theme inverts them with CSS. All of them are made from the originals in `docs/brand/source/` by `scripts/make_brand_assets.py` (Pillow, run with PBRGenerator's
environment).

### Preferences (localStorage)

`web/src/prefs.ts` keeps one object in `localStorage["treegen.prefs"]`, parsed with Zod on load (a broken or old
value falls back to defaults, never crashes): language, theme (dark, light, system), accent, density, the dock
layout, one config per viewport (LOD, wireframe, skeleton, vertex channel, view, grid, shadows, background,
turntable, impostor toggles), graph options (snap to grid, minimap, edge style, animated edges, background, node
previews), the last export choices, gallery view / sort / thumbnail size, inspector options, autosave and recent
files. The node clipboard is `localStorage["treegen.clip"]`, so copy and paste works between projects and tabs.

### Gallery (open / new)

`web/src/components/Gallery.tsx`: a file-explorer dialog over `GET /api/gallery`. Left: the folder tree (all
projects, recent, each folder with its count). Right: cards with a server-rendered thumbnail (`/api/thumb`), name,
species and folder; grid or list, thumbnail size, sort by name, date or folder, search by name. A card's menu
renames, duplicates, moves and deletes (to `.trash`) through `POST /api/fs`; folders can be created. The
**Templates** tab lists the presets grouped by category (`categories` of `/api/presets`) with their own thumbnails.
Double-click or Enter opens.

### Loading feedback

While a build runs: the progress bar under the title bar, a spinner with the step name in the status bar, a veil
with a spinner over each preview that waits for its LOD, animated edges on the part of the graph that reaches the
output, and a busy mark on those nodes. Thumbnails and texture previews show a skeleton placeholder until loaded.

## Server contract

`treegen/server.py`: Python standard library `ThreadingHTTPServer`, bound to 127.0.0.1, refuses requests whose
`Host` is not local, and confines every path to the working folder (`--root`, default the current folder; a path
outside answers 403). All JSON, all through `treegen.api`:

| Route | Does |
| --- | --- |
| `GET /api/nodes` | node catalog (ports, params with kind, group, range and varying flag, defaults, pt/en help) |
| `GET /api/presets` | `{presets, version, root, categories}`: preset names for the New menu; `categories` maps preset → category when `treegen.presets.PRESET_CATEGORIES` exists, else `{}` |
| `GET /api/projects` | `.treegen.json` files under the root (Open menu) |
| `GET /api/gallery` | `{root, folders, projects: [{path, name, file, folder, species, modified, bytes, nodes, error?}]}`; skips the usual folders plus `.trash` and `out`; `folders` = folders holding projects, their ancestors and empty folders (sorted); an unreadable project is listed with `error` |
| `GET /api/thumb?path=&size=` / `?preset=&size=` | PNG thumbnail (see Thumbnails); `size` 64–512 (clamped), default 256; `Cache-Control: private, max-age=3600` |
| `POST /api/upload?name=&project=&kind=` | raw file bytes as the body (not JSON, max 64 MB); `kind` texture (`.png`, PNG signature checked), mesh (`.glb .gltf .obj .fbx`) or manifest (`.json`); written to `<project folder>/textures/` or `/meshes/` (`<root>/uploads/…` without a project); name sanitised (`[A-Za-z0-9._-]`, no leading dot, ≤ 100 chars); same name + same bytes is reused, other bytes get `_2`, `_3`… → `{path (relative to the project folder or root), root_path, bytes, reused}` |
| `POST /api/fs` | `{op, path, to}`; `rename` / `move` / `duplicate` only `.treegen.json` → `.treegen.json` (409 if `to` exists, parents created) → `{ok, path, from, rewritten_paths}`: relative texture, manifest and mesh paths are rewritten (`api.rebase_paths`) when the folder changes, files themselves stay; `delete` moves to `<root>/.trash/<timestamp>_<name>` → `{ok, path, trashed, from}`; `mkdir` (no dot names, no skipped folder names) → `{ok, path, created}` |
| `GET /api/files?ext=.png,.json&project=` | files for pickers; paths relative to the project's folder when given |
| `GET /api/project?path=` / `POST /api/project` | open / save; save validates first and refuses blocking errors. Save body `{path, doc, from}`: when `from` (the file the document came from, `null` = never saved) is present and the folder changes, relative file paths are rewritten → `{path, saved, rewritten, doc?}` (`doc` only when something was rewritten) |
| `POST /api/new` | a preset document (`{preset}`), not saved |
| `POST /api/validate` | `{ok, errors, warnings}`, each with node id and param path |
| `POST /api/build` | `{doc, path, lod}` → `{ok, glb, bytes, stats, warnings, skeleton, server_ms}` or `{ok: false, errors}` |
| `POST /api/impostor` | `{doc, path}` → `{ok, metadata, base_color, normal_depth, server_ms}`: bakes the impostor as on export (even with `impostor.enabled` off); the ids are blobs |
| `GET /api/blob/<id>?name=` | a result kept in memory (the last 12): build GLBs, impostor atlas PNGs, export downloads; `name` adds `Content-Disposition: attachment` with the sanitised name; `GET /api/glb/<id>` is the same route |
| `POST /api/export` | `{doc, path, formats, out_dir, textures, delivery, archive}`. `textures: false` → no texture files, materials with factors only, no impostor (`api.export(…, textures=False)`; CLI `export --no-textures`). `delivery: "folder"` (default) writes `out/exports/<name>/` (or `out_dir`) → `{delivery, out_dir, files, warnings}`; `"download"` exports into `<root>/.cache/tmp/` (removed after) → `{delivery, download (blob id), filename, bytes, files, warnings}`: `archive: "auto"` gives the single file when there is one besides `_export.json`, else `<name>.zip`; `"zip"` always zips (manifest included). Zips are deterministic (sorted, 1980-01-01, deflate) |
| `POST /api/import` | reads a mesh or a PBRGenerator manifest, returns what was found |
| `GET /api/file?path=&project=` | serves a file under the root (textures); with `project`, `path` is relative to that project's folder |
| anything else | static files from `web/dist/` (SPA fallback to `index.html`) |

`treegen serve --open` opens the default browser; `--app` opens a chromeless app window (`--app=<url>` of Microsoft
Edge or Chrome/Chromium found in the usual install paths or on the PATH), falling back to the default browser.

### Thumbnails

`api.render_thumbnail(doc, base_dir, size)` builds the lowest-detail LOD that still has leaves (the last LOD first,
private graph cache) and renders one frame with the impostor's CPU rasteriser (`impostor.render_view`: same
textures and alpha masks, 2x2 supersampling, Lambert + ambient light): orthographic three-quarter view from slightly
above, framed to the tree's outline, transparent background, deterministic bytes. The server caches PNGs in
`<root>/.cache/thumbs/<sha256(file bytes or preset JSON + size + treegen version)>.png` (texture edits do not bust
it; the editor adds `&v=<modified>`); at most two render at a time. A project that cannot be read or has blocking
errors answers a 1×1 transparent PNG (status 200) with `X-Treegen-Error: <message>`. Sample trees take about
0.2–0.7 s at 256 px.

Builds take a lock (one at a time); the editor cancels an older request when a newer edit arrives. The editor sends
the whole document (minus `editor` positions, which never change geometry) on every change, debounced 150 ms; the
server's per-node cache makes unchanged parts free. The skeleton (stem polylines with level) comes back with each
build for the skeleton overlay.

## Detached nodes

Issues on nodes that do not feed `tree_output` (directly or through other nodes) are **warnings**
("not connected to the output: …"), not errors: a half-built branch of the graph never blocks a build or a save.
`treegen.graph.split_issues` decides this for the CLI, the API and the editor alike. The graph draws such a node
with a dashed yellow border; a node with a blocking error gets a red border and its message.

## Viewports

three.js with orbit camera, room environment light plus a sun with shadows, a 1 m grid, wireframe, skeleton overlay
(coloured by level) and an LOD selector. glTF viewers multiply the base colour by `COLOR_0`, which holds wind data
(`engine-data.md`), so the preview turns vertex colours off and offers a **vertex data** view instead: it shows one
channel of `COLOR_0` (r flutter, g phase, b bend, a AO) as grey.

Several previews can be open at once, each with its own config (saved in the preferences): LOD, view (perspective,
front, back, left, right, top), background, grid, shadows, turntable, wireframe, skeleton, vertex channel. The
editor asks the server for one build per distinct LOD on screen (`builds: Record<lod, BuildInfo>`, cached per
document key), so four previews of LOD 0 cost one build.

The LOD selector ends with **Impostor**: the server bakes the impostor (`POST /api/impostor`, seconds; the status
says "Baking impostor…") only when a preview shows it, and that preview draws it with the shader in
`web/src/impostor.ts` instead of the mesh. Toggles: blend 3 views, parallax, show views, side by side
(`impostors.md`, Display). `window.__treegenView` (first preview) and `window.__treegenViews[id]` hold the three.js
objects for the smoke test and console debugging; `window.__treegen` exposes the editor state and `run(commandId)`.

## Editing

- Library: search, grouped by family; drag a node onto the graph (dnd-kit, it lands where it is dropped),
  double-click or "+" adds it near the centre of the view. Hovering an entry shows the node's help.
- Graph (React Flow): box selection with Shift + drag, add to the selection with Ctrl / Shift + click, move a whole
  selection, Ctrl+A, copy / paste / duplicate (with the edges between the copied nodes), Delete, reconnect an edge
  by dragging its end, snap to grid, minimap, zoom controls, fit view, context menus (node: duplicate, copy,
  disconnect, delete; pane: add node by family, paste, select all, auto layout, fit). **Auto layout** (button, `L`)
  arranges the nodes left to right with ELK (`elkjs`, layered) as one undo step.
- Nodes show what they hold: a thumbnail of the texture on a material node, a colour swatch, the main numbers, a
  busy mark while building, the error or warning text. Dropping an image file on a material node uploads it and
  sets its base colour.
- Connections: typed handles coloured by value type; wrong type, self-feed and cycles are refused while dragging; a
  single input keeps only its newest edge, a multi input (square handle) keeps all. Logic in `web/src/docOps.ts`
  (unit tests in `web/tests/`).
- Inspector: params grouped as in the registry (collapsible groups, filter box), each with an **info popover**
  (what it does, range, default, from `/api/nodes`). Field per kind: slider + number, colour picker (linear values,
  sRGB picker, hex), varying values (constant, ± variance, curve over a domain), lists as typed editors (number
  rows, 2D points, atlas rectangles with a preview over the texture; raw JSON only as a fallback), enums, toggles.
  Values are checked with Zod schemas built from the param spec (`web/src/validation.ts`): a bad value shows its
  message under the field and is not sent.
- Texture slots: preview of the selected image, **Browse** or drag and drop a file from the computer, or pick one
  already in the project (thumbnails of the files under the project folder). Any image the browser can read (JPEG,
  WebP…) is converted to PNG in the browser (`web/src/upload.ts`) and sent to `POST /api/upload`, which stores it
  in `<project folder>/textures/`. Colour space, channel, normal convention and invert stay per slot.
- Save as into another folder: the server rewrites the relative texture, manifest and mesh paths
  (`api.rebase_paths`) and returns the rewritten document, so the textures still resolve.
- Undo / redo (edits to one param within 800 ms merge), autosave (optional, for a project that has a file), recent
  files, Copy CLI, seed field with re-roll, PT / EN switch, `?project=<path>` in the URL opens a project.

## Export dialog

Formats as cards (GLB, glTF, FBX, OBJ, USD; several at once), **with or without textures**, and the delivery:
**Download** (the single file when there is only one, else a zip; "always zip" forces the archive) or **Folder**
(under the working folder). The last choice is remembered. Without textures, materials keep their factors and the
impostor is skipped. Copy CLI gives the same export as a command.

## Tests

- `web/tests/*.test.ts` (`npm test`, Node's own runner with type stripping): graph edit rules.
- `scripts/ui_smoke.mjs` (wrapped by `tests/test_ui_smoke.py`, skipped without node, a browser or `web/dist`): starts
  the server and a headless Edge/Chrome through the DevTools protocol (no extra npm package) and drives the editor
  with real mouse and key events: a sample builds, the shell is there, a param edit rebuilds with the loading bar,
  info popover, reset + undo, Save as + reopen, export to a folder equals the CLI's bytes, download of one file and
  of a zip, language, theme, select all, Shift box selection, moving a selection, ELK layout, copy / paste, library
  drag and drop, four previews with their own LOD, tab drag to split, gutter resize, layout kept after a reload,
  command palette, gallery (thumbnails, search, templates, open), node texture thumbnail, inspector preview, JPEG
  upload stored as PNG, impostor preview, no console errors. `--screenshot` refreshes `docs/images/editor.png`,
  `editor-light.png`, `editor-layout.png`, `gallery.png` and `impostor.png`.
- React Flow undoes a scroll of its own container: test helpers must not call `scrollIntoView` on a node.

## Rules

- No geometry in JavaScript (`knowledge/rules/one-pipeline.md`).
- No parameter text in the UI code: labels, help and ranges come from `/api/nodes`; only chrome strings live in
  `web/src/i18n.ts`.
