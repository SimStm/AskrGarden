---
type: Change
title: Server and web editor (slice 5)
description: Local stdlib server with path confinement and a GLB build flow, and the React Flow + three.js editor with inspector, viewport, undo, save and export; UI smoke test through the DevTools protocol.
tags: [change, server, web, editor, react-flow, three]
---

# Server and web editor (slice 5)

- **Roadmap item:** `knowledge/roadmap/done/web-editor/` (priority 5).
- **Repositories:** tree-generator.

## What changed

- `treegen/server.py`: `ThreadingHTTPServer` on 127.0.0.1; refuses non-local `Host`; every path confined to the
  root (403 outside); build lock; GLB results kept in a small LRU and served by id; static `web/dist/` with SPA
  fallback. Routes in `knowledge/product/web-editor.md`. `treegen serve [--open] [--port] [--root]`.
- `treegen/graph.py`: `split_issues` — issues on nodes that do not feed `tree_output` become warnings; `evaluate`
  only orders and runs the needed nodes. `treegen/api.py` `validate` returns `{ok, errors, warnings}`.
- `web/`: Vite + React + TypeScript, `@xyflow/react` 13, three.js.
  - `src/docOps.ts`: pure document edits (add/remove nodes, params, positions, connect with type/self/cycle
    refusal, single-input replacement, build key without editor positions).
  - `components/Graph.tsx`, `TreeNode.tsx`, `Library.tsx`, `Inspector.tsx`, `Fields.tsx`, `CurveEditor.tsx`,
    `Viewport.tsx`; `App.tsx` (undo/redo, debounced cancellable builds, save / save as, export dialog, seed, PT/EN).
- Tests: `tests/test_server.py` (8), `web/tests/docOps.test.ts` (6, `npm test`), `scripts/ui_smoke.mjs` wrapped by
  `tests/test_ui_smoke.py`. Screenshot `docs/images/editor.png`.

## Decisions

- **Detached nodes warn, never block.** Adding a node leaves it unconnected for a moment; blocking the build or the
  save at that moment would make editing painful. Only the chain that feeds `tree_output` can block.
- **The preview ignores `COLOR_0`.** It holds wind data, which viewers multiply into the base colour (pink/green
  trees). A vertex-data view shows each channel instead; `engine-data.md` tells plain-viewer users to turn
  `wind_data` off.
- **UI smoke without puppeteer.** The script talks the DevTools protocol over the WebSocket built into Node 22+, with a
  fresh profile per run, so no big npm dependency was added.
- **React Flow 13 notes:** `onNodesChange` gets a changeset (`applyTo`, `getByType`); `colorMode` became
  `forceColorMode`.

## Validation

- `python -m pytest -q tests`: 54 passed, 1 skipped (three.js loader test waits for slice 6).
- `npm run build`, `npm test` in `web/`: ok.
- Manual checks in the browser: build, param edit, undo, LOD2, skeleton and vertex-data views, add node, draw an edge,
  save as and reopen, export dialog (bytes equal to the CLI), curve edit, EN/PT.

## Known gaps (later slices)

- Presets are laid out in one wide row, so the graph opens small; the conifer preset reads as a blob (slice 9).
- No impostor preview yet (slice 8); export formats beyond GLB/glTF arrive in slice 6.
