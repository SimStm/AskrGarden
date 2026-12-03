---
type: Change
title: Mesh and GLB (slice 3)
description: Bark tubes and leaf cards with engine vertex data, tree_output node, GLB/glTF writer and reader, export manifest. First milestone: the CLI makes a tree and exports GLB.
tags: [change, mesh, gltf, export]
---

# Mesh and GLB (slice 3)

- **Roadmap item:** `knowledge/roadmap/done/mesh-and-glb/` (priority 3).
- **Repositories:** tree-generator only.

## What changed

- `treegen/mesh/__init__.py`: `Mesh` (positions, normals, tangents, UV0, COLOR_0, UV1, UV2, indices, material, kind),
  merge by material, finite checks.
- `treegen/mesh/tube.py`: resampled rings on parallel-transport frames, sides by radius, normals tilted by the taper
  slope, whole UV tiles around (auto from the material's `tile_size_m`), V by world length (decreasing along the
  stem, so tangent w = +1 in glTF), per-stem UV offset, closed tips, wind data per vertex.
- `treegen/mesh/cards.py`: quad / cross / custom cards, atlas regions with the leaf base at `v1`, crown normals
  (ellipsoid gradient blend), tangents kept orthogonal, wind data per leaf.
- `treegen/nodes/meshers.py` (`bark_mesher`, `leaf_mesher`, `mesh_input`), `treegen/nodes/output.py`
  (`tree_output`).
- `treegen/io/gltf.py`: GLB and glTF (external `.bin`) writer: a root node with one child per LOD, one primitive per
  material, 16-bit indices when they fit, images embedded in GLB, samplers repeat (bark) / clamp (leaves), tree data
  in `extras.treegen`; reader with node transforms, strides and normalized accessors.
- `treegen/export.py`: one call per format plus `<name>_export.json`.

## Decisions

- **Junction blend dropped for now**: `COLOR_0.a` holds crown AO in `treegen_wind_v1`, so there is no free channel
  for a junction ramp. Recorded in `knowledge/product/node-catalog.md`.

## Verification

`tests/test_mesh_glb.py`: finite attributes, almost no zero-area triangles, outward winding, leaf UVs in the atlas,
GLB read back with the same counts per LOD and material, deterministic bytes, wind data off, CLI end to end.
`tests/test_node_tools.py`: Khronos glTF-Validator 2.0.0-dev.3.10 reports 0 errors and 0 warnings for GLB and glTF.
