---
type: Change
title: The impostor takes over at 12 % of the screen
description: Suggested LOD switch sizes give way to the impostor at 12 % instead of 6 %, and follow the impostor asked for in the export.
tags: [lod, impostor, export, mcp]
---

# The impostor takes over at 12 % of the screen

- Task: owner's request (2026-12-21), after YmirLand planted 4,003 oaks in Unity.
- Repositories: TreeGenerator (this one). YmirLand uses the result (its bundle `impostor-trees`).

## What changed

- `api.suggested_screen_sizes`: with an impostor the last mesh ends at 0.12 (was 0.06) and the LODs between are spread
  above it. 12 % is about 130 pixels on a 1080p screen, half of a default impostor frame (256 px). Without an impostor
  nothing changes (0.02).
- `api.switch_sizes`: sizes follow what is exported. `--impostor` (CLI, dialog, MCP) on a tree whose node has the
  impostor off used to keep 0.02, so the card was hardly ever seen; every library tree is in that case. An export that
  leaves the impostor out keeps the last mesh until 0.02.
- MCP `build_project` reports the sizes the export will write.
- Sizes typed in the node (`lod_screen_sizes`) win, as before. File format and geometry are the same; only the sizes in
  the manifest (and the glTF LOD data) change. Trees already exported keep theirs until exported again.
- The Unity, Godot and Unreal packages read these sizes, so they needed no change.

## Checks

- `python -m pytest -q tests`: 541 passed (new cases in `tests/test_engine_data.py`).
- Unity 6000.6, URP 17.6, library oak exported with `--impostor`, 4,003 trees, 1920 x 1080, triangles of the visible
  trees: from the air 12.29 M -> 0.06 M, from the street 3.33 M -> 0.94 M (0.02 -> 0.12).
- Not checked: Godot and Unreal in an engine.
