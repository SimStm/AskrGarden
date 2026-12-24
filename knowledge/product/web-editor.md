---
type: Concept
title: Web editor
description: Shell, workspaces, dock layout, welcome window, gallery, 3D view, graph and inspector behaviour, and the server contract of the local node editor.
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

- **Title bar**: brand (icon and wordmark), menus (File, Edit, View, Help), workspace switch, undo / redo / save, the
  tree's name with its state (example, not saved, unsaved changes, saved; the path is its tooltip), command palette,
  preferences, Export. A thin progress bar under it runs while the server builds, bakes, saves or exports. On narrow
  windows media queries drop parts in steps, each label kept as a tooltip: the workspace names (≤1080 px), the wordmark
  (≤1000), the Export text, the state and save (≤880), undo / redo and preferences (≤720; all still in the menus).
- **Workspaces** (switch in the title bar, `data-workspace`, palette): **Model**, **Materials** and **Wind**. Each keeps its
  own dock layout (`prefs.layouts`); the tree, the selection and the camera are the same in all. Reset layout resets the
  one on screen.

  | Workspace | Panels it adds |
  | --- | --- |
  | Model | **Scene** (`ScenePanel.tsx`): the nodes as a tree of what grows on what (`outline.ts`) |
  | Materials | **Materials** and **Maps** of the chosen one (`MaterialPanels.tsx`), **Cutout and mesh** (`leaf-cutouts.md`) |
  | Wind | **Conditions** (calm to storm, only a preview setting) and **Gusts** in time (`WindPanels.tsx`), **Skeleton** (`bones.md`) |

- **Dock**: every block is a panel in a layout tree of splits and tab groups (`web/src/layout.ts`): Nodes (library),
  Graph, Preview (one or more, up to 6), Properties (inspector), Problems and those above. Double-click a tab to maximise it, close a
  panel and bring it back from the View menu. The global `DndContext` lives in `App.tsx`; `components/Dock.tsx` renders
  the tree.
  - **Resizing**: dragging a gutter moves block `i` (the one before the gutter) and the blocks after it are pushed
    from the **last** one back (`resizeAt`): in `A | B | C`, the gutter between A and B grows or shrinks A and takes
    the space from, or gives it to, C; B keeps its size; when C is at its minimum (8 % of the split, or its current
    size when already smaller) B gives the rest (cascade). Same rule for vertical splits and the arrow keys on a
    focused gutter (2 % steps); double-click equalises the two blocks around the gutter.
  - **Docking** (drag a tab): over a tab or a tab bar = join that group (reorder inside a group). Over a panel
    body the dock works out the drop from the pointer (`dropTargetAt`, pure and tested): a band along the dock's
    own edges (8 % of the dock, 36-72 px; the top band starts under the tab bars) = a new full-height column or
    full-width row at the root (`dockPanelAtEdge`: 25 % wide, 30 % high); otherwise the outer 28 % of the hovered
    group on a side = split that group on that side (50 / 50; the nearest side wins in corners) and the middle =
    join as a tab. The area the panel will take is shown as one large translucent block (`.dock-drop`, with
    `data-drop-zone` left / right / top / bottom / center and `data-drop-kind` group / edge): half of the group, its
    whole body, or the edge band. Dropping a panel on its own group (or splitting a group of one tab) changes
    nothing and shows no block. Keyboard drags only reorder / join through tabs and tab bars.
  - **Layouts**: Default: Nodes + Scene | Preview over Graph + Problems | Properties, 16 / 62 / 22 %; Graph (the default
    before the workspaces: Preview | Properties + Nodes | Graph + Problems, 28 / 18 / 54 %); Classic (the first default: Nodes | Graph | Preview over Properties + Problems), Big preview,
    Side by side, Four views. A stored layout is kept as it is. **Saved layouts** (View > Layout and the palette):
    "Save layout as…" asks a name, "Import layout…" picks a `.json` from the computer (validated, applied and stored),
    "Export layout" downloads the current one (`askrgarden.layout.json`), saved ones are applied, renamed and deleted
    from the same menu (`layout:user:<name>`, `layoutRename:<name>`, `layoutDelete:<name>`). They live in
    `<library>/layouts/<name>.json`:
    `{"format": "treegen-layout", "version": 1, "name", "layout": <dock tree>, "viewports": {"viewport:1": <settings>}}`
    (`viewports` optional: each preview's settings, kept only for the previews the layout holds). Validation
    (`parseLayoutFile` in `layout.ts`, Zod): format and version, known panel ids only (`library`, `graph`,
    `inspector`, `problems`, `viewport:<n>`), each panel once, at most 6 previews; a bad file is refused with a message.
- **Status bar**: build state, counts (vertices, triangles, stems, leaves, build time) and the number of problems.
- **Command palette** (Ctrl+K): every menu command, the panels, layout presets and recent files, searchable.
- **Toasts** (`toast` in `ui.tsx`): title, text, detail and an optional button; four at most, errors stay longer.
- **Dialogs**: welcome, gallery (open / new), export, preferences, shortcuts, about; confirm and prompt boxes replace the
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

### Files and folders

Two folders, never mixed:

- **App folder** (`--root`, default the current folder): the examples (`samples/`), the bundled textures and the
  caches. Read-only from the user's point of view: an example opens marked "(example)", autosave skips it, and
  Save asks where to put the user's copy.
- **Library**: the user's own trees and exports. Default `<Documents>/AskrGarden` (`server.documents_dir()`:
  the Windows "Personal" shell folder, `XDG_DOCUMENTS_DIR` / `user-dirs.dirs` on Linux, `~/Documents` elsewhere),
  changed in Preferences → Files, stored in `settings.json` of the per-user config folder
  (`%APPDATA%/AskrGarden`, `~/Library/Application Support/AskrGarden`, `$XDG_CONFIG_HOME/AskrGarden`; override
  with `ASKRGARDEN_CONFIG_DIR`), or fixed for one run by `askrgarden-cli serve --library <folder>`.

  Layout of the library (folders are created on demand, by the first save or export that needs them):

  ```
  AskrGarden/
    trees/<category>/<name>.askrgarden     bushes/<category>/…     grass/<category>/…
    textures/        shared texture sets and imported packs (a source of the texture picker)
    exports/<name>/  exports (the default destination)
    layouts/         saved window layouts
    thumbnails/      only from older versions: pictures now live in each project
    .cache/          caches (impostor bakes in .cache/impostors)
    .trash/          deleted trees
  ```

  `textures`, `exports`, `layouts`, `thumbnails` (at the library's root) and dot folders hold no trees: the gallery
  skips them. A tree that already sits at the root or in any other folder is still listed.

API paths are relative to the app folder (confined to it) or absolute (anywhere on the computer). Documents
themselves never hold absolute paths.

- **Open / Import / Export use the system's own file dialogs first.** `pickPath` (`web/src/components/FileDialog.tsx`)
  calls `POST /api/pick` (the operating system's open / save / choose-folder windows via `treegen/nativepick.py`:
  Windows ctypes, macOS osascript, Linux zenity/kdialog) and falls back to the editor's own dialog over
  `GET /api/browse` (places, folder list, new folder, a name box, replace confirmation) when the server answers
  HTTP 501 (no native dialog available). File → **Abrir projeto…** (`Ctrl+O`) opens the gallery, **Abrir do
  computador…** (`Ctrl+Shift+O`) picks a `.askrgarden` with the native picker, **Importar…** opens
  `ImportDialog.tsx` where **SpeedTree Modeler (.spm, .stt)** is picked with the native dialog (FBX, glTF, OBJ and
  USD are shown as coming soon), and **Exportar…** (`Ctrl+E`) uses the native folder picker for the destination. A
  tree opened from the computer saves straight back to its file (Ctrl+S).
- **SpeedTree import:** the server converts the picked `.spm` / `.stt` (`knowledge/product/spm-import.md`), stages
  the project and its copied textures/meshes under `<library>/Imported/<slug>/` and returns that staged file with
  `imported: {kind: "speedtree", source, report}`; the editor loads it and shows a notice of converted, skipped and
  warned generators.
- **`.spm` export:** the Export dialog lists **SPM** (`spm`). For an imported tree a checkbox **Update the
  original file** appears (off by default): off writes a new `.spm` (a patched copy of the original when it exists),
  on overwrites the original recorded in `doc.source.spm.original` (`knowledge/product/spm-export.md`).
- **Save tree dialog** (`web/src/components/SaveDialog.tsx`, `askSaveTree`): a new tree or an example (and "Save as"
  of a saved tree, pre-filled with its kind, category and name) files the tree as
  `<library>/<kind>/<category>/<name>.askrgarden`. Fields: name; **kind** (tree, bush, grass; guessed from the
  species through the presets' categories and from the name, else tree); **category**, a combobox (native datalist
  plus chips) over the existing folders of that kind and some suggestions (`CATEGORY_SUGGESTIONS` in `server.py`),
  where a new name is slugified (`[a-z0-9_]`) and its folder is created by the save; the resulting path; a warning and
  a confirmation before replacing an existing file. "Other folder…" opens the file dialog above for a free location
  (an example saved there keeps working as before). Hooks: `data-save="name|kind|category|path|other|cancel|ok"`,
  `data-save-cat=<category>` on the chips. Over `GET /api/library`.
- **Saving into another folder** keeps relative references that still resolve (same library); otherwise the server
  copies the referenced textures, manifests (with the maps they list) and meshes into `<new folder>/textures` or
  `/meshes` and rewrites the paths (`localize` in `server.py`); the answer lists `copied`.
- **Thumbnails** live inside the project (`preview`, see `file-format.md`). About a second after a save the server draws a
  256 px PNG in the background and adds it to the file, keeping its modified time. Move, duplicate and copy carry it
  along by nature. A picture older versions kept in `<library>/thumbnails/` or as `<name>.treegen.png` moves into the
  project the first time it is needed, and that file is removed.
- **Textures of a tree saved outside the app folder**: the texture picker (and the manifest / mesh path pickers) lists
  three sources, grouped and labelled: the project's own folder, `<library>/textures/**`, and the app's bundled
  textures (`samples/`, `textures/` of the app folder). A pick the project can reach by a relative path (inside its
  folder, or inside the library for a project in the library, or inside the app folder for an app project) stays a
  relative reference; any other (bundled textures from a saved tree, another place) is copied into
  `<project folder>/textures/` when picked (a manifest brings the maps it lists), through `POST /api/adopt`.

### Welcome window and automatic draft

`Welcome.tsx` opens when the editor starts without a project: new tree, open, import, recover; six ready trees; the recent
projects with their pictures; a link to the documentation. The document is already loaded behind it, so nothing waits for
the choice. It is turned off there or in Preferences, and reopened from the File menu.

**Draft** (`treegen/draft.py`): a few seconds after an edit the unsaved tree is written beside the settings file
(`draft.json`), and cleared when the tree is saved. **Recover draft** brings it back after a crash or a discarded change. It
is not a project file and never replaces one. Tools that drive the editor must set `ASKRGARDEN_CONFIG_DIR`, or they
overwrite the user's own draft.

### Preferences (localStorage)

The dialog has four tabs: General, Files, **Forge apps** (every other Forge app found on this computer, how, its version, and
**Link** for one that was not found: `forge-apps.md`) and Panels.

`web/src/prefs.ts` keeps one object in `localStorage["treegen.prefs"]`, parsed with Zod on load (a broken or old
value falls back to defaults, never crashes): language, theme (dark, light, system), accent, density, the workspace, the dock
layout of each, one config per viewport (LOD, wireframe, skeleton, vertex channel, view, grid, shadows, background,
turntable, impostor toggles and debug panels), graph options (snap to grid, minimap, minimap folded, edge style, animated edges, background, node
previews), the last export choices, gallery view / sort / thumbnail size, inspector options, autosave and recent
files. The node clipboard is `localStorage["treegen.clip"]`, so copy and paste works between projects and tabs.

Saved dock layouts are files in the library folder (see Dock > Layouts), not preferences; only the layout in use is in
`treegen.prefs.layouts`. The single layout of older versions is offered in View > Layout.

### Gallery (open / new)

`web/src/components/Gallery.tsx`: a file-explorer dialog over `GET /api/gallery`, which lists the **library**.
Left: the folder tree (all projects, recent, **Examples** = the app folder's samples, read-only: duplicating one
puts the copy in the library; each folder with its count), and "Open from computer…". Right: cards with a server-rendered thumbnail (`/api/thumb`), name,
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
`Host` is not local or that carry a non-local `Origin` (403), and confines every *relative* path to the app folder
(`--root`); absolute paths reach the rest of the computer (see Files and folders). `/api/file` only serves texture
and mesh extensions. All JSON, all through `treegen.api`:

| Route | Does |
| --- | --- |
| `GET /api/nodes` | node catalog (ports, params with kind, group, range and varying flag, defaults, pt/en help) |
| `GET /api/presets` | `{presets, version, root, categories}`: preset names for the New menu; `categories` maps preset → category when `treegen.presets.PRESET_CATEGORIES` exists, else `{}` |
| `GET /api/settings` / `POST /api/settings` | `{name, version, library, library_default, library_exists, library_fixed, root, examples, settings_file}`; POST `{library}` changes the library (`""` = back to the default) |
| `POST /api/pick` | the operating system's own file dialog (`treegen/nativepick.py`): `{mode: "open" \| "save" \| "folder", title, dir, name, ext}` → `{path}` (forward slashes, `null` = cancelled); HTTP 501 when no native dialog is available (the editor falls back to its own dialog); `ASKRGARDEN_NO_NATIVE_PICK=1` disables it (tests) |
| `GET /api/browse?dir=&ext=` | one folder for the file dialog → `{dir, parent, missing, dirs, files, places}`; `ext` filters the files (`""` = folders only) |
| `POST /api/reveal` | `{path}`: shows a folder in the system's file manager |
| `POST /api/feedback` | Help > Leave your feedback, relayed to the author's feedback API (`feedback.md`); 201 `{status, id}` or `{error, detail, retry_after}` |
| `POST /api/heartbeat`, `POST /api/bye` | the page is open / closing (every 15 s and on `pagehide`); the desktop program stops when its window is gone (`desktop-release.md`) |
| `GET /api/projects` | `.askrgarden` files under the root (Open menu) |
| `GET /api/library` | the library's kinds for the Save dialog: `{root, exists, kinds: {trees|bushes|grass: {categories: [{name, files}], files, suggestions}}}` (`files` = project names without the extension, to detect a replacement) |
| `GET /api/layouts` | the saved dock layouts: `{dir, layouts: [{name, file, modified, data}]}` from `<library>/layouts/*.json` (`data` = the file as stored; unreadable files are skipped; the editor validates) |
| `POST /api/layouts` | `{name, layout}`: stores the JSON object `layout` as `<library>/layouts/<name>.json` (overwrites) → `{name, file, created}`; the name is cleaned to a safe file stem (no `<>:"/\|?*` or control characters, no reserved Windows names, ≤ 60 chars; empty or reserved → 400); a non-object `layout` → 400. The server does not check the layout itself |
| `POST /api/layouts/delete` / `POST /api/layouts/rename` | `{name}` → `{ok, name}` (404 if missing) / `{name, to}` → `{ok, name, from}` (409 if `to` exists; the `name` key inside the file follows) |
| `GET /api/gallery` | walks the library; also returns `examples` (the app folder's projects, each with `example: true`) and `exists`. `{root, folders, projects: [{path, name, file, folder, species, modified, bytes, nodes, error?}]}`; skips the usual folders, `out`, dot folders and (at the library root only) `textures`, `exports`, `layouts`, `thumbnails`; `folders` = folders holding projects, their ancestors and empty folders (sorted); an unreadable project is listed with `error` |
| `GET /api/thumb?path=&size=` / `?preset=&size=` | PNG thumbnail (see Thumbnails); `size` 64–512 (clamped), default 256; `Cache-Control: private, max-age=3600` |
| `POST /api/upload?name=&project=&kind=` | raw file bytes as the body (not JSON, max 64 MB); `kind` texture (`.png`, PNG signature checked), mesh (`.glb .gltf .obj .fbx`) or manifest (`.json`); written to `<project folder>/textures/` or `/meshes/` (`<root>/uploads/…` without a project); name sanitised (`[A-Za-z0-9._-]`, no leading dot, ≤ 100 chars); same name + same bytes is reused, other bytes get `_2`, `_3`… → `{path (relative to the project folder or root), root_path, bytes, reused}` |
| `POST /api/texpack?name=&project=` | raw bytes of a texture pack (`.pbrpack` or `.zip`, max 64 MB) as the body; unpacked into `<project folder>/textures/<pack name>/` (`<root>/uploads/textures/…` without a project; zip-slip, member count/size and PNG signature checked) → `{manifest, params, files, name, kind, folder, reused, notes, skipped}` (`manifest` is the material's `pbrgen_manifest`; format in `textures-and-materials.md`) |
| `GET /api/pbrgen`, `GET /api/pbrgen/options`, `POST /api/pbrgen/run` | PBrokkR (PBRGenerator) integration: status and progress, run options and presets, and the run that makes a texture set from an image and unpacks it like `/api/texpack`; `POST /api/settings {pbrgen}` saves its location; `POST /api/upload?kind=photo` stores the source image in `textures/source/` (see `pbrokkr-integration.md`) |
| `GET /api/engines`, `POST /api/engine-package` | engine support packages (`engine-packages.md`): the list with `available` and `reason`; `{engine, dest, zip}` installs one into a project or folder (or writes the zip) → `{engine, mode, path, files, detected_project, hint}`; 404 when the engine folder is not in this build, 400 bad engine or destination. CLI: `askrgarden-cli engine-package <unity\|godot\|unreal> <dest> [--zip] [--list]`. Editor: File > Install engine support… (`data-engines` hooks in `EngineDialog.tsx`) |
| `POST /api/fs` | `{op, path, to}`; `rename` / `move` / `duplicate` only `.askrgarden` → `.askrgarden` (409 if `to` exists, parents created) → `{ok, path, from, rewritten_paths}`: relative texture, manifest and mesh paths are rewritten (`api.rebase_paths`) when the folder changes, files themselves stay; `delete` moves to `<root>/.trash/<timestamp>_<name>` → `{ok, path, trashed, from}`; `mkdir` (no dot names, no skipped folder names) → `{ok, path, created}` |
| `GET /api/files?ext=.png,.json&project=` | files for pickers → `{files, groups, base}`: `groups` = `[{id: "project" \| "library" \| "app", files: [{path, abs}]}]` (each file once, in that order); `path` is what a document may store (relative to the project's folder) or `null` when the project cannot reach it; `abs` is the full path (previews, adopt); `files` = the flat list of the non-null `path`s |
| `POST /api/adopt` | `{project, source}`: `source` (full path, inside the library or the app folder; a texture, mesh or `*_manifest.json`) is copied into `<project folder>/textures` or `/meshes` (a manifest with the maps it lists; `<root>/uploads/…` without a project), reusing identical files → `{path (relative to the project folder), copied}`; `copied: false` when the project could already reach it |
| `GET /api/project?path=` / `POST /api/project` | open / save; save validates first and refuses blocking errors. A `.spm` / `.stt` path converts and stages the project with its copied textures/meshes under `<library>/Imported/<slug>/` and returns `{path (the staged `.askrgarden`), doc, imported: {kind: "speedtree", source, report}}`. Save body `{path, doc, from}`: when `from` (the file the document came from, `null` = never saved) is present and the folder changes, relative file paths are rewritten → `{path, saved, rewritten, doc?}` (`doc` only when something was rewritten) |
| `POST /api/new` | a preset document (`{preset}`), not saved |
| `POST /api/validate` | `{ok, errors, warnings}`, each with node id and param path |
| `POST /api/build` | `{doc, path, lod, draft?, detail_scale?, client?}` → `{ok, glb, bytes, stats, warnings, skeleton, server_ms, draft}` or `{ok: false, errors}`; a build superseded by a newer request from the same `client` answers `{ok: false, cancelled: true}`. `draft: true` builds at `detail_scale` 0.25 (fewer, larger leaves and thickest stems only) for a fast live preview |
| `POST /api/stems` | `{doc, path}` → `{ok, stems}`: every stem with its path, node, level, points and radii, for the branch tools (`hand-editing.md`) |
| `POST /api/cutout` | `{doc, path, node, region, row, trace?, middle?}` → the leaf cutout of one atlas region with its triangles and how much of it the picture fills; `trace` finds the outline again with that many corners, `middle` puts that many points on the midrib (`leaf-cutouts.md`) |
| `GET /api/apps?probe=1`, `POST /api/apps` | the other Forge apps and how each was found; `{link: path}` or `{unlink: slug}` |
| `GET /api/draft?doc=1`, `POST /api/draft` | the automatic draft; `{doc, path, example}` writes it, `{clear: true}` removes it |
| `POST /api/impostor` | `{doc, path, bake}` → `{ok, metadata, base_color, normal_depth, stale, baked, key, server_ms}`: the impostor as on export (even with `impostor.enabled` off), from the bake cache when it can; `stale: true` = the previous bake of an edited tree; `bake: true` bakes now (`impostors.md`, Bake cache); the ids are blobs |
| `GET /api/blob/<id>?name=` | a result kept in memory (the last 12): build GLBs, impostor atlas PNGs, export downloads; `name` adds `Content-Disposition: attachment` with the sanitised name; `GET /api/glb/<id>` is the same route |
| `POST /api/export` | `{doc, path, formats, out_dir, textures, delivery, archive, spm_write_back}`. `formats` may include `"spm"` (a `.spm` project: a patched copy of the original when the project was imported from a `.spm`, else a newly synthesized project; with only `spm` no geometry is built; `spm_write_back: true` overwrites the original file named in `doc.source.spm.original`; the answer carries `spm: report`, `knowledge/product/spm-export.md`). `textures: false` → no texture files, materials with factors only, no impostor (`api.export(…, textures=False)`; CLI `export --no-textures`). `impostor: true / false` exports the impostor or not, whatever the output node says (left out = as the node says; the dialog's **Include impostor** toggle, `data-export="impostor"`, starts on when the node has it on or it was on in the last export). `atlas: true` packs all materials into one texture set and `cards: {planes, px, only}` adds crossed vegetation cards (`export-options.md`; bad values answer 400). `delivery: "folder"` (default) writes `<library>/exports/<name>/` (or `out_dir`) → `{delivery, out_dir, files, warnings}`; `"download"` exports into `<root>/.cache/tmp/` (removed after) → `{delivery, download (blob id), filename, bytes, files, warnings}`: `archive: "auto"` gives the single file when there is one besides `_export.json`, else `<name>.zip`; `"zip"` always zips (manifest included). Zips are deterministic (sorted, 1980-01-01, deflate) |
| `POST /api/import` | reads a mesh or a PBRGenerator manifest, returns what was found |
| `GET /api/file?path=&project=` | serves a file under the root (textures); with `project`, `path` is relative to that project's folder |
| anything else | static files from `web/dist/` (SPA fallback to `index.html`) |

`askrgarden-cli serve --open` opens the default browser; `--app` opens a chromeless app window (`--app=<url>` of Microsoft
Edge or Chrome/Chromium found in the usual install paths or on the PATH), falling back to the default browser.

### Thumbnails

`api.render_thumbnail(doc, base_dir, size)` builds the lowest-detail LOD that still has leaves (the last LOD first,
private graph cache) and renders one frame with the impostor's CPU rasteriser (`impostor.render_view`: same
textures and alpha masks, 2x2 supersampling, Lambert + ambient light): orthographic three-quarter view from slightly
above, framed to the tree's outline, transparent background, deterministic bytes. A saved project
answers with the picture it carries; one that is missing or out of date is drawn and added. Examples carry theirs, and the presets'
are shipped in `samples/pictures/<preset>-<content key>.png` (`scripts/sample_pictures.py`): the template list used to
draw dozens of trees at once, which held the browser's connections, so a project opened meanwhile waited 7 to 30 s.
Anything else (a read-only folder) uses `<root>/.cache/thumbs/`; at most two render at a time. A project that cannot be read or has blocking
errors answers a 1×1 transparent PNG (status 200) with `X-Treegen-Error: <message>`. Sample trees take about
0.2–0.7 s at 256 px.

Preview builds run asynchronously on one server worker thread (`PreviewBuilds`) with latest-wins cancellation per
editor client: a newer request from the same `client` marks the running job's cancel flag and drops an older pending
job; `graph.evaluate` checks cancellation before every node, and the worker uses a private graph cache so it never
holds `st.lock` (exports, impostors and thumbnails keep their own lock and copy). The editor sends the whole document
(minus `editor` positions, which never change geometry) on every change. For edits to an already built tree whose
last full build took 60 ms or more, it first requests a draft build (40 ms after the change, `draft: true`,
`detail_scale` 0.25) so the viewport updates almost immediately, then the full build after the `rebuildDelay`
preference (150 ms default). Obsolete requests are aborted on the client and cancelled on the server, and draft
results never overwrite a full build. The preference **Fast preview while editing** (`livePreview`) turns drafts off.
Encoded preview textures are cached across builds by pixel content (`treegen/textures.py`). The server's per-node
cache makes unchanged parts free. The skeleton (stem polylines with level) comes back with each build for the
skeleton overlay.

## Detached nodes

Issues on nodes that do not feed `tree_output` (directly or through other nodes) are **warnings**
("not connected to the output: …"), not errors: a half-built branch of the graph never blocks a build or a save.
`treegen.graph.split_issues` decides this for the CLI, the API and the editor alike. The graph draws such a node
with a dashed yellow border; a node with a blocking error gets a red border and its message.

## Viewports

three.js (WebGL 2) with orbit camera, image light plus a sun with shadows, a 1 m grid, wireframe, skeleton overlay
(coloured by level) and an LOD row. glTF viewers multiply the base colour by `COLOR_0`, which holds wind data
(`engine-data.md`), so the preview turns vertex colours off and offers a **vertex data** view instead: it shows one
channel of `COLOR_0` (r flutter, g phase, b bend, a AO) as grey.

The default background is **Scene** (`scene`): a sky-to-horizon gradient, a large matte beige ground
surface with soft contact and sun shadows, a 1 m grid (longer line every 5 m) and fog that fades the ground into the
horizon. Sun and wind settings live in the viewport config: `sunAzimuth`, `sunElevation`, `sunIntensity`, `windDir`,
`windStrength`, `windGust`, `wind` and `scaleFigure`. The **Light** and **Wind** menus have a **drag in the scene** switch
(`data-vp="gizmo-sun"`, `data-vp="gizmo-wind"`): a sun handle with a ground ring or a wind arrow with stream lines
is drawn in the scene and dragged with the mouse (horizontal turns azimuth or direction, vertical changes the sun
elevation); the menus hold the same values as sliders (`data-scene="sunAzimuth"` etc.). The tree bends live with the exported wind vertex data (`viewportWind.ts`, a trimmed
copy of `AskrWind.hlsl`: flutter, branch bend about the pivot, whole-tree sway), with the tree's own wind numbers
(`engine-data.md`, Wind profile), driven by `windDir`, `windStrength` and `windGust`. Beside the tree stands a 1.8 m neutral human silhouette and a vertical height ruler in metres with
labels every 5 m and the tree height in metres and feet (`viewportDressing.ts`; toggle `data-vp="scale"`). The stored
preference migration `sceneV2` switches old dark previews to the scene once. Framing fits the horizontal and
vertical field of view and leaves room for the ruler.

**Light** (`viewportLight.ts`): the tree materials multiply ambient light by the occlusion in `COLOR_0.a`; cut-out
materials (`alphaTest > 0`) also let sunlight through and use alpha to coverage, which is why the canvas is opaque. The
scene look is lit by an image of its own sky and ground colours (`makeSkyLight`), the flat backgrounds by a neutral
room. A tree imported from a `.spm` brings its own sun and sky (`source.spm.light`): the scene look uses them while
`fileLight` is on (`data-vp="file-light"`, on by default, offered only for such a tree), and dragging the sun turns it off.
With that light the leaves also reflect the sky by a constant amount (`FILE_MIRROR`). Light through a leaf
has the colour of the translucency map (`extras.treegen.through_texture` of the preview GLB, 512 px at most) or, without one, a
green tint. The leaf cut reads alpha one mip level sharper and keeps its soft edge narrow, so needles do not merge.
`patchGround` draws the contact shadow and the 1 m grid of the scene ground. The shadow map uses the same wind
code (`customDepthMaterial`), cuts leaves at the material's own alpha cut, and is re-made only when the light, the tree or the wind changes, at most 60 times a second.

**Cost of a frame:** one loop per viewport draws only when something changed, and never while the panel is hidden
(`IntersectionObserver`). `viewportPace.ts` measures the GPU (the pace of the frames where there is no GPU timer) and lowers the resolution of a moving picture above 9 ms;
at rest, and in saved pictures, it is full size. `scripts/render_bench/editor.mjs` measures the editor (`--probe`: the
cost of each part) and `scripts/render_bench/run.mjs` compares WebGL with WebGPU; WebGL won for one tree
(`../changes/2026-12-22/preview-rendering/README.md`).

The toolbar (`ViewportBar.tsx`) is one row: the tools **Rules / Branch / Draw** (`data-tool`, `hand-editing.md`), then menus
(`data-vp-tool`) for light, wind, season (`seasons.md`), what is shown and LOD, then picture and frame. **Show** picks the
render mode (`data-vp="mode"`: lit, colour, normals, occlusion, UV, parts), a channel of the vertex data
(`data-vp-channel`), and wireframe, skeleton, grid, scale and turntable. Labels go away by the width of the view itself
(container queries), not of the window. The **axis gizmo**
(`AxisGizmo.tsx`, top right) replaces the view list: it turns with the camera, a click on an axis ball looks from
that side (X right / left, Y top / bottom, Z front / back; the centre dot = perspective) and a drag orbits. It is an
SVG that rotates the six axis vectors by the inverse of the camera's quaternion: no second WebGL context.

Several previews can be open at once, each with its own config (saved in the preferences): LOD, view (perspective,
front, back, left, right, top, bottom), background, grid, shadows, turntable, wireframe, skeleton, vertex channel. The
editor asks the server for one build per distinct LOD on screen (`builds: Record<lod, BuildInfo>`, cached per
document key), so four previews of LOD 0 cost one build.

The bars and the axis gizmo stack in one column (`.vp-top`), so a bar that wraps in a narrow preview pushes the
rest down. The LOD selector ends with **Impostor**: the server bakes the impostor (`POST /api/impostor`, seconds; the
status says "Baking impostor…") only when a preview shows it and no bake is cached; after an edit the cached one
stays and the **Bake impostor again** button (`data-imp="bake"`) is enabled, and that preview draws it with the shader in
`web/src/impostor.ts` instead of the mesh. Toggles: blend 3 views, parallax, show views, side by side, debug
(`impostors.md`, Display and Debug panels). `window.__treegenView` (first preview) and `window.__treegenViews[id]` hold the three.js
objects for the smoke test and console debugging; `window.__treegen` exposes the editor state and `run(commandId)`.

## Editing

- **LOD table** (`LodTable.tsx`, in the properties of the Tree output): one row per LOD with its detail, switch size and
  triangles; click a number to see that LOD, add one, remove one. The suggested sizes (`lods.ts`) are the same as the
  exporter's `suggested_screen_sizes`, checked by a test on each side.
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
- **Import texture pack…** under a PBR material's manifest field (`data-path="import-pack"`, file input `data-pack-input`, `.pbrpack` / `.zip`), or a pack dropped on a material node in the graph: `POST /api/texpack`, then the manifest and the params the pack brings are set in **one** undoable edit and a toast lists what was set.
- **Make with PBrokkR…** next to it (`data-path="make-pbrokkr"`): a dialog (`data-dialog="pbrgen"`, `PbrgenDialog.tsx`) with the source image (`data-pbrgen="choose"`, input `data-pbrgen-input`), image kind, texture kind, name (`data-pbrgen="name"`), preset (`data-pbrgen="preset"`), the options PBrokkR reports (`data-pbrgen-option=<key>`), the PBrokkR folder (`data-pbrgen="folder"`, change / detect by itself) and Make / Cancel (`data-pbrgen="run"` / `"cancel"`). It uploads the photo, calls `POST /api/pbrgen/run`, shows the elapsed time and the last log lines (`data-pbrgen="progress"`, polling `GET /api/pbrgen` each second) or the error with the log (`data-pbrgen="error"`), and on success sets the manifest and params in one undoable edit. PBrokkR not found: `data-pbrgen="missing"` explains it and names `TREEGEN_PBRGEN`. The location is also in Preferences > Forge apps. The editor only talks to the server.
- Save as into another folder: the server rewrites the relative texture, manifest and mesh paths
  (`api.rebase_paths`) and returns the rewritten document, so the textures still resolve.
- Undo / redo (edits to one param within 800 ms merge), autosave (optional, for a project that has a file), recent
  files, Copy CLI, seed with re-roll (Properties > Tree, `R`), PT / EN (View menu, Preferences), `?project=<path>` in the URL opens a project.

## Export dialog

Formats as cards (GLB, glTF, FBX, OBJ, USD; several at once), **with or without textures**, and the delivery:
**Download** (the single file when there is only one, else a zip; "always zip" forces the archive) or **Folder**
(default `<library>/exports/<name>`, any folder through "Choose…", "Open folder" after the export). With textures:
**Texture files** = separate (one set per material) or a single atlas, and **Vegetation cards** = none, 1, X (2),
3 or 4 planes, frame size, "cards only" (`export-options.md`). The last choice is remembered. Without textures, materials keep their factors and the
impostor is skipped. Copy CLI gives the same export as a command.

## Tests

- `web/tests/*.test.ts` (`npm test`, Node's own runner with type stripping): graph edit rules; dock rules (gutter resize, drop targets and highlights, edge docking, default layout, layout files).
- On a busy machine run `scripts/ui_smoke.mjs --patience 5`: longer waits, and the slow ones are listed on stderr.
- `scripts/ui_smoke.mjs` (wrapped by `tests/test_ui_smoke.py`, skipped without node, a browser or `web/dist`): starts
  the server and a headless Edge/Chrome through the DevTools protocol (no extra npm package) and drives the editor
  with real mouse and key events: a sample builds, the shell is there, a param edit rebuilds with the loading bar,
  info popover, reset + undo, Save as (file dialog, full path) + reopen, export to a folder equals the CLI's bytes, download of one file and
  of a zip, language, theme, select all, Shift box selection, moving a selection, ELK layout, copy / paste, library
  drag and drop, four previews with their own LOD, tab drag to split, gutter resize, layout kept after a reload,
  command palette, gallery (thumbnails, search, templates, open), node texture thumbnail, inspector preview, JPEG
  upload stored as PNG, leaf cutout, seasons, wind, skeleton, LOD table, branch tools, render modes, impostor preview, engine package install, the PBrokkR dialog, no console errors. The server runs with `--library out/ui-smoke/library`,
  so the test never touches the user's Documents. `--screenshot <file>` also takes one
  picture. The pictures of README and site come from `scripts/docs_screenshots.mjs --heroes`.
- React Flow undoes a scroll of its own container: test helpers must not call `scrollIntoView` on a node.

## Rules

- No geometry in JavaScript (`knowledge/rules/one-pipeline.md`).
- No parameter text in the UI code: labels, help and ranges come from `/api/nodes`; only chrome strings live in
  `web/src/i18n.ts`.
