---
type: Change
title: OBJ, USD and FBX formats (slice 6)
description: Own OBJ+MTL, USDA and binary FBX 7.4 writers, OBJ and FBX readers, .treegenz bundles, an optional Blender FBX route, three.js loader checks and a Unity import check.
tags: [change, export, import, fbx, obj, usd, bundle]
---

# OBJ, USD and FBX formats (slice 6)

- **Roadmap item:** `knowledge/roadmap/done/formats-obj-usd-fbx/` (priority 6).
- **Repositories:** tree-generator.

## What changed

- `treegen/io/obj.py`: OBJ + MTL writer (one `.obj` per LOD, shared `.mtl` with PBR keywords) and reader (fan
  triangulation, negative indices, v flipped back).
- `treegen/io/usda.py`: USD text writer, one file per LOD, `UsdPreviewSurface` materials, wind data as primvars.
- `treegen/io/fbx.py`: binary FBX 7.4 writer (LOD models, one geometry per LOD with material layer, normals, three
  UV sets, vertex colours, Phong materials with texture links, deterministic header and footer) and a 7.x reader
  (32/64-bit records, unit scale, all mapping modes, corner welding).
- `treegen/io/blender.py`: `--fbx-via blender` (Blender as an external process; clear error when absent).
- `treegen/bundle.py`: `treegen pack` / `unpack` for `.treegenz` (referenced files, PBRGenerator manifest maps,
  `external/<n>/` for files outside the project, unsafe paths refused, deterministic zip).
- `web/scripts/load-three.mjs`: loads GLB, glTF, FBX, OBJ + MTL and USDA with the three.js loaders in Node.
- `scripts/unity_fbx_check.py` + `scripts/unity/FbxCheck.cs`: imports an FBX into a throwaway Unity project in
  batch mode and prints what Unity made of it.
- `scripts/ui_smoke.mjs`: closes the browser through `Browser.close` (the Edge launcher exits early, so killing
  it left 46 helper processes holding old profiles).
- Tests: `tests/test_formats.py` (12), the three.js loader test in `tests/test_node_tools.py` now runs.

## Unity import check (2026-12-03)

`scripts/unity_fbx_check.py out/s6/broadleaf_textured.fbx` with Unity 6000.6.10f1, default import settings:

| Check | Result |
| --- | --- |
| Scale | `fileScale` 1, tree 8.52 m tall (= our meters) |
| LOD Group | created automatically, 3 LODs from the `_LOD<n>` names |
| Meshes | LOD0 7606 / LOD1 1878 / LOD2 468 triangles, 2 submeshes each (bark, leaves) |
| Vertex data | `uv`, `uv2`, `uv3` and `colors` on every vertex (wind layout), normals present |
| Materials | `bark`, `leaves` (Standard), base colour textures found beside the FBX |
| Import log | no warnings, 0.4 s |

## Decisions

- **One USDA per LOD**, like OBJ. A `LOD` variant set is the idiomatic USD answer, but the three.js USDA parser
  reads `variantSet` blocks as attributes and ignores `active` / `visibility`, so every LOD would be drawn at once.
- **FBX materials are Phong** with textures linked by property (`DiffuseColor`, `NormalMap`, `SpecularFactor` =
  roughness file, `ReflectionFactor` = metallic file): the one material type every importer maps. Unity turns them
  into Standard materials with the base colour and normal maps.
- **FBX attributes by polygon vertex** with index-to-direct UV and colour layers whose indices are our vertex
  indices: the mapping Unity, Blender and three.js all read; Unity welds them back to our vertex count.
- **Blender route not exercised**: Blender is not installed (installing it needs the owner's yes); the code path is
  tested only for its error message.

## Validation

- `python -m pytest -q tests`: all pass, none skipped.
- three.js loaders: GLB, glTF and FBX give the same 9952 triangles (all LODs), three UV sets and vertex colours;
  OBJ and USDA give LOD0 (7606).

## Lessons

- In this agent environment the Bash tool turns a double backslash into a single one, even inside a quoted
  heredoc; a Python snippet written there then reads `\t` / `\n` as tab and newline and corrupts Windows paths in
  the files it writes. Write text with backslashes through the Edit tool, or build them with `chr(92)`.
