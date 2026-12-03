---
type: Reference
title: web-editor
description: Local server and the React Flow + three.js editor.
tags: [roadmap, done]
---

# web-editor

**Status:** done · **Priority:** 5 · **Created:** 2026-12-03 · **Updated:** 2026-12-03 · **Depends on:** pbr-materials · **Origin:** TreeGenerator plan, 2026-12-03

## Goal

Local server and the React Flow + three.js editor.

## What exists today

`treegen/server.py` (stdlib, 127.0.0.1, path-confined) and the editor in `web/`: library, typed graph with refusal of wrong links and cycles, inspector from `/api/nodes` (curves, varying values, texture slots, colours), three.js viewport (stats, LOD, wireframe, skeleton, vertex data view), undo/redo, open/save/save as, export dialog, PT/EN. Tests: `web/tests/`, `tests/test_server.py`, `scripts/ui_smoke.mjs` via `tests/test_ui_smoke.py`. See `knowledge/product/web-editor.md`.

## Proposal

- `treegen/server.py` (stdlib, 127.0.0.1) with the routes of `knowledge/product/web-editor.md`; `treegen serve --open`.
- `web/`: Vite + React + TS, `@xyflow/react`, three.js; node library, typed ports, inspector built from `/api/nodes`, curve widget, viewport with stats and LOD switch, open/save, export, PT/EN.
- `scripts/ui_smoke.py` (or a Node script) driving the system Edge/Chrome headless.

## Acceptance (draft)

UI smoke: open sample, change a param, the viewport updates, save, reopen gives the same document; editor export bytes = CLI export bytes. **Second milestone: the editor opens, edits the graph and shows the tree.**
