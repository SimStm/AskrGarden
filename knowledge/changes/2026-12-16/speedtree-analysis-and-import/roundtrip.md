---
type: Change
title: SpeedTree round-trip — faithful import, .spm write-back and native file dialogs
description: Follow-up of the SpeedTree change set (2026-12-17). The importer maps every SpeedTree geometry generator to a node and copies materials, textures and embedded card meshes; edited trees can be written back into the source .spm or synthesized as a new project (CLI, API, server, editor, MCP); the editor File menu uses native OS file dialogs for open, import and export.
tags: [speedtree, spm, writeback, import, editor, native-dialogs, mcp]
---

# SpeedTree round-trip (follow-up, 2026-12-17)

- **Date:** 2026-12-17 (follow-up of `2026-12-16/speedtree-analysis-and-import`)
- **Request (follow-up):** open, edit and write back SpeedTree `.spm` projects; export a native tree to `.spm`; import
  SpeedTree files faithfully (textures, materials, embedded card meshes, settings, every generator type as a
  matching node); standardize the File menu (*Abrir projeto* / *Abrir do computador* / *Importar…* / *Exportar…*)
  with the operating system's own file dialogs. Everything must work through the Python CLI / `treegen.cmd` and
  through the React editor with `serve` / `treegen.cmd serve`.
- **Affected repositories:** TreeGenerator (AskrGarden) only.
- **Roadmap:** `speedtree-spm-writeback` and `speedtree-import-generators` moved from `pending` to `done`.

## Evidence used

- Installed corpus: 139 XML `.spm`/`.stt` files under `G:\Tools\SpeedTree\SpeedTree Modeler v10.2.1` (samples,
  tree templates, combined templates): `Material_v8` assets with 12 map slots and relative `TexFilename`s,
  `EmbeddedData_v7` meshes (148-byte vertices, uint32 indices), generator census (Branch 557, Leaf Mesh 166, Cap 91,
  Tree 77, BatchedLeaf 59, Frond 58, Knot 32, MeshDetail 31, Decal 27, BranchMesh 18, Base 11, Stitch 11,
  Target 10, BaseRef 8, Zone 5, Fin 3), material property names and units (feet, radians). Recorded in
  `knowledge/research/speedtree-modeler-10.md` section 6.
- Functional smoke: `Palm_Desktop.spm` imported through `treegen.cmd import` (30,348 LOD0 triangles), textures
  copied under `palm_textures/` (6 materials, 30 PNG maps), 3 embedded card meshes under `palm_meshes/`, and
  re-exported with `treegen.cmd export -f spm` (168 KB patched copy).

## What changed

| Area | Change |
| --- | --- |
| Import core | `treegen/spm.py` maps `Tree`, `Branch` (trunk/branches), `Leaf Mesh`, `BatchedLeaf`, `Frond`, `Cap` → `cap` mesher, `Knot` → `knots` mesher, `Fin` → `fins` layer, `Decal` → `decals` layer, `MeshDetail` → custom card `leaves`; one `pbr_material` per SpeedTree material; `Material_v8` maps (Color, Opacity, Normal, Gloss, Specular/Metallic, AO, Height, SubsurfaceColor) with factors; material groups resolved; referenced textures copied to `<name>_textures/<material>/`; embedded meshes decoded to OBJ in `<name>_meshes/` and wired to `mesh_input` → `leaf_mesher.custom_card`; `Zone` children attach to the zone parent; helper generators reported in `skipped`. `doc.source.spm` records per-generator bindings for write-back. |
| Write-back core | NEW `treegen/spm_write.py`: `patch` updates only bound SpeedTree properties/variance in the original gzipped XML and preserves everything else; `synthesize` builds a minimal new project (Tree/Branch/Leaf Mesh/Frond/Fin/Decal/Cap/Knot, `Material_v8`, explicit `<Links>`, deterministic GUIDs, no cached `<Nodes>`/`<Statistics>`, marked experimental); `write` dispatches. `SpmWriteError` for unreadable originals/invalid documents. Reports `mode: patch/new`, `changed`/`unchanged`/`skipped`/`warnings`, `generators`. |
| API / CLI | `api.export_speedtree`, `api.speedtree_original`; `askrgarden-cli export -f spm [--spm-write-back]` (patched copy of original, synthesized otherwise; only `spm` builds no geometry); NEW `askrgarden-cli spm-patch original.spm project.treegen.json [-o out] [--in-place]`; `import -o` copies textures/meshes and records the source. |
| Nodes | NEW `cap` and `knots` meshers (dome/collar stem tips, burls along stems), NEW `fins` and `decals` foliage layers; `bark_mesher.levels` already selects skeleton levels for multiple bark materials; all with registry entries, bilingual help, icons and tests. |
| Server / editor | `POST /api/pick` + NEW `treegen/nativepick.py` (Windows ctypes comdlg32/shell32, macOS osascript, Linux zenity/kdialog; `ASKRGARDEN_NO_NATIVE_PICK` test guard) with in-app file dialog fallback; `GET /api/project` converts and stages SpeedTree imports under `<library>/Imported/<slug>/` with assets; `POST /api/export` accepts `formats: ["spm"]` and `spm_write_back`; File menu: *Abrir projeto…*, *Abrir do computador…*, *Importar…* (new `ImportDialog.tsx` with SpeedTree entry, others coming soon), *Salvar*, *Salvar como…*, *Exportar…*; Export dialog has **SpeedTree** format and **Update the original file** checkbox; native dialogs used for open, import and export folder. |
| MCP | `export_project` accepts `"spm"` in `formats` and `spm_write_back`; `import_speedtree` tool description updated for copied assets; tool docs regenerated. |
| Docs | NEW `knowledge/product/spm-export.md`; updated `spm-import.md`, `export-and-import.md`, `web-editor.md`, `mcp-server.md`, `node-catalog.md`, `product/README.md`, `research/speedtree-modeler-10.md` (sections 5–6), `README.md`, `CHANGELOG.md`; docs site regenerated (`scripts/docs_nodes.py` 21 nodes, `docs_cli.py`, `docs_mcp.py`). |
| Tests | NEW `tests/test_spm_write.py`, `tests/test_nativepick.py`; extended `tests/test_spm.py`, `tests/test_server.py`, `tests/test_mcp.py`; `tests/test_speedtree_extra_nodes.py` covers `cap`/`knots`/`fins`/`decals`. |

## Verified

- `.venv\Scripts\python -m pytest -q tests`: 509 passed, 1 skipped (environment-dependent skip); the UI smoke test
  passed standalone (`tests/test_ui_smoke.py`, 109.8 s; one earlier full-suite run hit a transient browser
  connection reset, not reproduced). `tests/test_spm_write.py`, `test_nativepick.py`, `test_spm.py`: 100 passed.
- `cd web; npm run build`: built; `npm test`: 18 passed.
- CLI smoke through `treegen.cmd` on `Palm_Desktop.spm` (import, build, `export -f spm`) passed; the patched copy
  re-reads through `treegen.spm.load`.
- Real-install round-trip guarded test patches a copy of `Palm_Desktop.spm` and diffs the XML: only bound values
  change.

## Limits left

- **Unverified in licensed SpeedTree Modeler 10.2.1:** opening a patched or synthesized `.spm` and regenerating
  was not checked (the installed Modeler needs a licensed desktop session); output is marked experimental.
- Native OS dialogs are unit-tested on their pure helpers and platform commands, not exercised from the packaged
  Windows/macOS/Linux program window.
- Generation modes/curves remain approximated; seasons, growth, wind settings and billboard/LOD compile settings
  are not imported or written; `Vine` and photogrammetry helpers are still skipped; SpeedTree runtime exports
  (`.st`, `.st9`, `.stsdk`) are not read.
