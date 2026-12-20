---
type: Reference
title: speedtree-spm-writeback
description: Write an edited AskrGarden tree back into a SpeedTree .spm file.
tags: [roadmap, done, speedtree, spm]
---

# speedtree-spm-writeback

**Status:** done · **Priority:** - · **Created:** 2026-12-16 · **Updated:** 2026-12-17 · **Depends on:** spm-import · **Origin:** SpeedTree analysis (2026-12-16): the import is one-way today

## Goal

Let a tree imported from a SpeedTree `.spm` be edited in AskrGarden and saved back as a `.spm` that SpeedTree
Modeler opens and regenerates.

## What was built (2026-12-17)

- `treegen/spm_write.py`: `patch(doc, out_path, original=None, allow_overwrite=False)` updates only the SpeedTree
  properties recorded in `doc.source.spm.generators[guid].bindings` (value and variance, adding a missing property
  with a warning) and keeps the rest of the XML (`<Assets>`, `<Nodes>`, `<Links>`, extra properties) as-is;
  `synthesize(doc, out_path, base_dir=None)` builds a minimal new project (Tree, Branch, Leaf Mesh, Frond, Fin,
  Decal, Cap, Knot; `Material_v8` assets; explicit `<Links>`; deterministic GUIDs; no cached `<Nodes>`/`<Statistics>`);
  `write(...)` dispatches between them. Report: `mode`, `changed`/`unchanged`/`skipped`/`warnings` (patch) or
  `generators`/`skipped`/`warnings` (new).
- CLI: `askrgarden-cli export <project> -f spm [-o out] [--spm-write-back]` (an imported project patches a copy of
  the original or, with `--spm-write-back`, overwrites it; other trees are synthesized) and
  `askrgarden-cli spm-patch original.spm project.treegen.json [-o out.spm] [--in-place]`.
- API: `api.export_speedtree(...)`, `api.speedtree_original(doc)`. Server: `POST /api/export` accepts format `"spm"`
  and `spm_write_back`; answer carries the `spm` report. Editor: Export dialog **SpeedTree** format with the
  **Update the original file** checkbox for imported trees. MCP: `export_project` with `formats: [..., "spm"]` and
  `spm_write_back`.
- Safety: the original file is never overwritten unless explicitly asked (CLI flag / checkbox / server / MCP). A
  patch failure on an export copy falls back to synthesis with a warning; explicit write-back reports an error.
- Docs: `knowledge/product/spm-export.md`; tests `tests/test_spm_write.py` plus CLI/server/MCP cases.

## Open questions (left)

- **Unverified in SpeedTree:** a licensed SpeedTree Modeler 10.2.1 session was not available to open a patched or
  synthesized `.spm` and check regeneration. The files are structurally valid XML and the installed samples
  round-trip through parse/patch; output is marked experimental until a real Modeler reopens it.
- The patch re-serializes the XML with Python's writer (empty tags and indentation may differ where new elements
  were added); semantic content is preserved.

## Acceptance (met without SpeedTree)

- Round-trip test without SpeedTree: parse, patch, re-read with `treegen.spm.load`, values changed, everything
  else equivalent in the XML tree (`test_patch_updates_bound_properties`, `test_patch_real_install_sample_roundtrip`).
- Real-install sample (Palm_Desktop.spm) round-trips; synthesized projects from presets read back with `spm.load`.
