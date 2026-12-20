---
type: Change
title: SpeedTree Modeler analysis, .spm/.stt import and new tree/vegetation nodes
description: Study of SpeedTree Modeler 10 compared with AskrGarden; import of SpeedTree .spm/.stt files into editable graphs (CLI, editor, API, MCP); new stem_fork, fronds and lsystem nodes with fern, grass_tuft and forked_oak presets.
tags: [speedtree, spm, import, generators, lsystem, frond, stem-fork, editor, mcp]
---

# SpeedTree Modeler analysis and import

- **Date:** 2026-12-16
- **Request:** owner asked to study how SpeedTree Modeler works and what it does differently, build similar features
  for more complex, game-ready trees/vegetation (Unity, Unreal, Godot...), and let the app load and modify SpeedTree
  files (installed at `G:\Tools\SpeedTree\SpeedTree Modeler v10.2.1`).
- **Affected repositories:** TreeGenerator (AskrGarden) only.
- **Roadmap:** `spm-import`, `stem-fork` and `lsystem-node` moved to `done`; `speedtree-spm-writeback` and
  `speedtree-import-generators` added to `pending`.

## Analysis

- `knowledge/research/speedtree-modeler-10.md`: how SpeedTree Modeler 10 works (generator hierarchy: Tree, Branch,
  Frond, Leaf Mesh, Batched Leaf, Cap, Knot, Fin, Decal, Mesh detail, Zone, Vine; generation modes, curves, variance,
  forces, hand-drawn branches; seasons, growth, wind, LOD/billboards; `.st`/`.st9`/`.stsdk`, FBX/OBJ/USD/Alembic and
  export presets — no Godot preset), the `.spm`/`.stt` gzipped XML format, and a side-by-side comparison with
  AskrGarden. Sources in `knowledge/research/sources.md` (official SpeedTree Modeler 10 docs, local install files,
  community parser notes).
- `knowledge/product/spm-import.md`: user-facing behaviour, mapping table, approximations and limits of the import.

## What changed

| Area | Change |
| --- | --- |
| Import core | NEW `treegen/spm.py`: `load`, `describe`, `convert` (gzip/plain XML; generator hierarchy from `<Links>` / cached `<Nodes>`; Branch→trunk/branches, leaf-like→leaves, radius rule, meshers, plain PBR materials, output; feet→meters scale 0.3048; report of mapped, skipped, warnings, approximations; top-level `source` metadata). |
| API / CLI | `api.import_speedtree`; `askrgarden-cli import file.spm [-o project.treegen.json] [--scale]` (and `.stt`). |
| Server / editor | `GET /api/project?path=<.spm/.stt>` converts and returns `path: null` + `imported` report; File → *Open SpeedTree file (.spm)…* command (`openSpeedTree`), import toast, bilingual strings, `api.open` type. |
| MCP | Tool `import_speedtree` (`path`, `out`, `name`, `scale` → `doc`, `report`, `saved`). |
| Nodes | `stem_fork` (modifiers): cut at `at`, co-dominant limbs with continuous pipe-model radius, repeatable. `fronds` (foliage): paired leaflet cards along stems, size/angle curves, droop, tip leaf, atlas variants, combines with input foliage. `lsystem` (generators): 3D turtle L-system with `binary_tree`, `fern`, `bush` grammars and custom axiom/rules. |
| Presets / samples | `fern` (lsystem + fronds, 1.16 m, 4,970 tris), `grass_tuft` (trunk + fronds, 0.65 m, 936 tris), `forked_oak` (trunk + stem_fork + branches, 6.35 m, 48,316 tris); `samples/*.treegen.json` and `treegen/layouts.json` entries. |
| Editor assets | `web/src/nodeIcons.tsx` icons for the three new node types. |
| Performance | `treegen/mesh/cards.py` `leaf_wind` groups leaves per stem and finds the nearest stem point in one vectorised pass (byte-identical GLB output, about 20 ms faster per broadleaf build); `tests/test_generators.py` keeps the 300 ms target with headroom (450 ms bound) because an unmodified checkout measured 310-320 ms on this host. |
| Docs | `knowledge/product/node-catalog.md`, `export-and-import.md`, `mcp-server.md`, `web-editor.md`, `README.md`, generated docs site pages (`scripts/docs_nodes.py`, `docs_mcp.py`, `docs_cli.py`). |
| Tests | NEW `tests/test_spm.py` + synthetic fixture `tests/fixtures/spm/minimal.spm`; NEW `tests/test_speedtree_nodes.py`; additions to `tests/test_server.py` and `tests/test_mcp.py`. |

## Verified

- `.venv\Scripts\python -m pytest -q tests` → 403 passed, 1 skipped (the skip is an environment-dependent test); the
  same suite passes through Craft Anything's `rebuild_check` (`python3 -m pytest -q -p no:cacheprovider`, build +
  own-tests: both passed).
- Real SpeedTree install (read-only smoke, guarded in `tests/test_spm.py`): templates Blank, Broadleaf, Palm, Grass,
  Conifer, Plant, Vine, Stump, Cluster and samples such as Oak_Sapling/Oak_Hero_Field describe/convert/validate/build;
  converted projects pass `api.validate` with no warnings.
- `tests/test_server.py`, `tests/test_mcp.py`, `tests/test_spm.py`: 73 passed.
- Focused reruns after the fern preset change and performance tweak: 116 passed
  (`test_speedtree_nodes.py`, `test_layouts.py`, `test_species.py`, `test_generators.py`, `test_core.py`) and 86
  passed (`test_generators.py`, `test_engine_data.py`, `test_export_options.py`, `test_mesh_glb.py`,
  `test_leaf_shape.py`, `test_formats.py`).
- `cd web; npm run build` and `npm test` → 18 passed; `scripts/ui_smoke.mjs` passed (1 passed).
- Docs generators re-ran: 17 nodes, 28 MCP tools, CLI pages updated.

## Limits left on the roadmap (at 2026-12-16; see the follow-up)

> Follow-up (2026-12-17): [`roundtrip.md`](roundtrip.md) implements `.spm` write-back and synthesis, maps Cap/Knot/
> Fin/Decal/Mesh detail, copies textures/materials/embedded meshes, and adds native OS file dialogs and the
> standardized File menu. The first two limits below are done (`speedtree-spm-writeback`,
> `speedtree-import-generators`); the generation-mode approximations and the unread binary runtime formats remain,
> and reopening a written `.spm` in a licensed SpeedTree Modeler is still unverified.

- No `.spm` write-back at this point (`speedtree-spm-writeback`): import is one-way, edits are saved as
  `.treegen.json` and exported to GLB/FBX/OBJ/USD. *(Done in the follow-up.)*
- SpeedTree decoration/special generators (Cap, Knot, Fin, Decal, Mesh detail, Zone, Vine, Stitch) are skipped and
  reported (`speedtree-import-generators`). *(Cap/Knot/Fin/Decal/Mesh detail done in the follow-up; Zone children
  attach to the parent; Vine/Stitch helpers still reported.)*
- Generation modes are approximated (counts from cached instances, ranges, simple curves); textures are not copied.
  *(Textures are copied from the follow-up on; modes stay approximated.)*
- SpeedTree runtime exports (`.st`, `.st9`, `.stsdk`) and seasons/growth/wind data are not imported.
