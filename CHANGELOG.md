# Changelog

All notable changes to **TreeGenerator** are documented here (English, macro view).

Deep detail lives in OKF bundles under `knowledge/changes/<yyyy-MM-dd>/<feature-or-fix-name>/`.
Format inspired by [Keep a Changelog](https://keepachangelog.com/).

## [Unreleased]

### Changed

- Leaf placement is vectorised per stem and stem frames are cached, so the fuller broadleaf preset still builds
  its skeleton and meshes in about 250 ms (budget 300 ms). [OKF](knowledge/changes/2026-12-03/presets-and-docs/README.md)

### Added

- Presets and user guide (slice 9): presets `birch` and `bush`, a lighter `conifer` and a fuller `broadleaf`, laid
  out in two rows; README user guide (presets, step by step, textures, Unity, CLI reference, known limitations)
  and screenshots; final validation of the first version.
  [OKF](knowledge/changes/2026-12-03/presets-and-docs/README.md)
- Octahedral impostors (slice 8): headless numpy bake of hemi-octahedral impostor atlases (colour + coverage,
  normal + depth, per-frame strip bounds) as the last LOD, a strip card in GLB/glTF, metadata in
  `<name>_export.json`, and an "Impostor" view in the editor (3-frame blend, depth parallax, side by side with the
  mesh). [OKF](knowledge/changes/2026-12-03/impostor-lod/README.md)
- Engine data and LODs (slice 7): tests that guard the wind channels and the LOD chain (ranges, falling budgets,
  leaf area kept, per-stem wind data identical across LODs), shadow proxies in FBX, Unity import notes.
  [OKF](knowledge/changes/2026-12-03/engine-data-and-lods/README.md)
- OBJ, USD and FBX (slice 6): own binary FBX 7.4 writer (LOD Group in Unity, wind data, texture links), OBJ + MTL
  and USDA writers (one file per LOD), OBJ and FBX readers for `mesh_input`, `treegen pack` / `unpack`
  (`.treegenz`), optional `--fbx-via blender`; checked with the three.js loaders and a Unity 6 batch import.
  [OKF](knowledge/changes/2026-12-03/formats-obj-usd-fbx/README.md)
- Server and web editor (slice 5): `treegen serve` (local, path-confined) and the React Flow + three.js editor with
  node library, typed connections, inspector (curves, varying values, textures, colours), live 3D preview (LODs,
  wireframe, skeleton, vertex data view), undo/redo, save, export dialog and PT/EN; nodes that do not feed the
  output only warn. UI smoke test through the DevTools protocol.
  [OKF](knowledge/changes/2026-12-03/web-editor/README.md)
- PBR materials (slice 4): `pbr_material` node, PBRGenerator manifest import (standalone and engine profiles),
  texture packing and normal conversion per export target, own PNG codec; sample PBRGenerator bark set, leaf atlas
  and `samples/*.treegen.json` projects.
  [OKF](knowledge/changes/2026-12-03/pbr-materials/README.md)
- Mesh and GLB (slice 3): bark tubes and leaf cards with engine vertex data, `tree_output`, GLB/glTF writer and
  reader, `<name>_export.json`; `treegen export -f glb` makes a tree end to end; Khronos validator clean.
  [OKF](knowledge/changes/2026-12-03/mesh-and-glb/README.md)
- Skeleton generators (slice 2): `trunk`, `branches`, `volume_shape`, `space_colonization`, `bend`, `prune`,
  `radius_rule`, `wobble`, `leaves`; presets `broadleaf`, `conifer`, `colonized`.
  [OKF](knowledge/changes/2026-12-03/skeleton-generators/README.md)
- Core graph and native format (slice 1): `.treegen.json` load/save/validate/migrate, node registry and bilingual
  catalog with JSON Schemas, graph evaluator with cache, seeded streams, CLI and launchers.
  [OKF](knowledge/changes/2026-12-03/core-graph-and-format/README.md)
- Agent docs and knowledge system (`AGENTS.md`, `knowledge/`), research on tree tools, papers, real-time
  rendering and file formats with sources, and the product design: architecture, native `.treegen.json` format,
  node catalog, PBR texture binding and PBRGenerator hand-off, export/import routes (own FBX 7.4 writer), engine
  vertex data, and the implementation roadmap.
  [OKF](knowledge/changes/2026-12-03/bootstrap-research-and-design/README.md)
