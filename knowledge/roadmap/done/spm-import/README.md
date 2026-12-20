---
type: Plan
title: spm-import - open SpeedTree .spm/.stt files in AskrGarden
description: Read SpeedTree Modeler files (gzipped XML) and convert their generator hierarchy into an editable node graph, from the CLI, editor and MCP.
tags: [roadmap, done, import, speedtree, spm]
---

# spm-import: open SpeedTree Modeler files

**Status:** done · **Priority:** - · **Created:** 2026-12-16 · **Updated:** 2026-12-16 · **Depends on:** core-graph-and-format, web-editor, mcp-server · **Origin:** Owner request (2026-12-16): load SpeedTree-generated files and modify them, alongside the SpeedTree comparison study

## Goal

Load a tree saved by SpeedTree Modeler (`.spm`) or a generator template (`.stt`) and turn it into a native
`.treegen.json` tree that can be edited, rebuilt and exported to Unity, Unreal, Godot or any glTF/FBX/OBJ/USD target.

## What was built (2026-12-16)

- `treegen/spm.py`: gzip/plain XML reader (`load`), summary (`describe`) and converter (`convert`) with a report of
  mapped generators, skipped generators, warnings and approximations. Hierarchy and per-parent counts come from the
  cached `Nodes` tree; lengths convert from feet to meters; unsupported generators are skipped and reported.
- `treegen/api.py` `import_speedtree`; CLI `askrgarden-cli import file.spm [-o project.treegen.json] [--scale]`.
- Server `GET /api/project?path=<.spm>` returns the converted document with an `imported` report; editor
  *File > Open SpeedTree file…* (i18n pt/en) loads it unsaved and shows a count notice.
- MCP tool `import_speedtree` (optional `out` saves the native project).
- Tests in `tests/test_spm.py` (synthetic fixture plus optional checks against the installed SpeedTree templates),
  `tests/test_server.py`, `tests/test_mcp.py`; product doc `knowledge/product/spm-import.md`; study
  `knowledge/research/speedtree-modeler-10.md`.

## Known limits

- One-way import: no `.spm` write-back yet (`speedtree-spm-writeback`); Cap/Knot/Fin/Decal/Mesh detail/Zone/Vine
  (`speedtree-import-generators`); textures are not copied (plain PBR colours).
- Generation modes are approximated by counts from cached instances plus ranges/curves.
