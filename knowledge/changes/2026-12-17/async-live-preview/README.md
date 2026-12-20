---
type: Change
title: Async live preview (draft-while-editing preview pipeline)
description: Faster on-screen updates in the editor preview: a server-side latest-wins build worker with cooperative cancellation, fast low-detail draft builds while editing followed by the full build, and a cache for encoded preview textures.
tags: [editor, preview, performance, async, server, textures]
---

# Async live preview

- **Date:** 2026-12-17
- **Request:** owner asked whether AskrGarden can reproduce SpeedTree Modeler's asynchronous computation/rendering so
  changes appear on screen almost in real time, and to make edits render faster.
- **Affected repositories:** TreeGenerator (AskrGarden) only.

## What changed

| Area | Change |
| --- | --- |
| Graph cancellation | `treegen/graph.py`: `BuildCancelled` and a `cancel` callable on `evaluate`, checked before every node. |
| Draft builds | `treegen/api.py`: `build` / `build_preview_glb` accept `detail_scale` (multiplies the LOD detail) and `cancel`; preview info carries `draft`; `detail_scale=1` output is unchanged. |
| Texture cache | `treegen/textures.py`: encoded PNG bytes cached across `TextureExporter` instances (LRU 12, keyed by pixel content), removing repeated PNG encoding from every preview build; bytes stay deterministic. |
| Server queue | `treegen/server.py`: `PreviewBuilds` single worker thread with latest-wins per client (`client` field), cancels superseded running/pending jobs, and runs preview builds on a private graph cache without holding `st.lock`. `POST /api/build` accepts `draft`, `detail_scale`, `client`; a superseded build answers `{ok: false, cancelled: true}`. |
| Editor | `web/src/App.tsx`: two-phase rebuild — after a short delay a draft build (detail scale 0.25) updates the viewport while editing, then the full build replaces it once editing pauses; controllers abort obsolete requests. `livePreview` preference toggle; `data-draft` on the viewport. |
| Docs | `knowledge/product/web-editor.md` (build pipeline and `/api/build`), `CHANGELOG.md`. |

## Behaviour

- First open of a project builds the full quality directly; draft builds are only used for edits of an already built
  tree and only when the previous full build took at least 60 ms, so fast trees skip the extra round trip.
- The progress bar appears immediately on an edit; the preview keeps showing the previous mesh until the draft (or
  full) result arrives, then swaps to the draft mesh and finally to the full mesh when the build completes.
- Multiple previews/LODs still share one full build per distinct LOD; stale drafts never overwrite full results.

## Verification

- `.venv\Scripts\python -m pytest -q tests`: 525 passed, 1 skipped (including new `tests/test_preview_async.py`).
- `cd web; npm run build; npm test`: build OK, 18/18 tests.
- `node scripts/ui_smoke.mjs --screenshot out/fresh-editor.png`: all checks passed.
- Measured edit of `english_oak` leaf mesher (`fold`): draft 124 ms (8,941 tris, 2.9 MB GLB) vs full 360 ms
  (72,146 tris, 7.9 MB); repeated draft 17 ms. `royal_palm`: draft 21 ms vs full 23 ms (cached); textured broadleaf:
  draft 38 ms vs full 71 ms.
- Visual comparison of a fresh editor screenshot against `reference/picture-1.png`–`picture-4.png`: the preview look
  (scene sky/ground/grid/shadows/figure/ruler) is unchanged; only update latency and the new preference toggle
  changed.
