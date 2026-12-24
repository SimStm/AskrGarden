---
type: Change
title: Workspaces and a new bar over the 3D view
description: Model, Materials and Wind workspaces with their own layouts and panels; the 3D view gets one bar with menus and render modes; a LOD table.
tags: [editor, dock, viewport, lod, wind]
---

# Workspaces and a new bar over the 3D view

- Task: owner's request (2026-12-22), after studying how modelling tools split their views.

## What changed

- **Workspaces** (`1`, `2`, `3`): each keeps its own layout. The single layout of older versions stays in View > Layout.
- New panels: **Scene**, **Materials**, **Maps**, **Conditions**, **Gusts**.
- One bar over the 3D view in place of the icon rows, with menus for light, wind, season, show and LOD, and **render
  modes**: lit, color, normals, occlusion, UV, parts.
- **LOD table** in the Tree output: detail, switch size and triangles of each LOD.
- Doc: [`web-editor.md`](../../../product/web-editor.md).

## Checks

- `web/tests/layout.test.ts`, `outline.test.ts`, `lods.test.ts`, `sliderScale.test.ts`; the suggested LOD sizes have the same expected numbers
  in `tests/test_engine_data.py`; UI smoke.

## Not done

- The panels were not tried on a touch screen.
