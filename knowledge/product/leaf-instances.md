---
type: Concept
title: Leaves as instances
description: GLB, glTF and USD files that hold each leaf shape once, with the places it is drawn at, instead of every leaf as triangles.
tags: [product, export, gltf, usd, instancing, leaves]
---

# Leaves as instances

`tree_output.leaf_instances` (**Leaves as instances**, off by default). For leaves made of many triangles, in an engine that
draws instances: the file and the memory hold one leaf shape and a list of places.

| Format | How |
| --- | --- |
| GLB, glTF | the node `<name>_LOD<n>` keeps what is not repeated (bark); each shape is a child node with `EXT_mesh_gpu_instancing` (`TRANSLATION`, `ROTATION`, `SCALE`). The extension is in `extensionsRequired`: a reader without it would show a single leaf at the origin |
| USD | a `PointInstancer` per shape (`positions`, `orientations`, `scales`), with the shape below it |
| FBX, OBJ | no such thing: every leaf stays in the mesh, and the export says so |

Broadleaf sample: GLB 0.83 MB instead of 1.37 MB, with leaves of only two triangles. The more triangles a leaf has, the more
it saves.

## What a shape is

Cards that differ only in place, turn and size. One shape per picture of the leaf atlas (`foliage.variants`) and mesh: plain,
crossed and folded cards, cutouts and custom meshes. These are all different and stay in the mesh: leaves with
`shape_jitter`, fronds and cards that bend along their stem, and shapes with a single copy.

Bones need every leaf in the mesh: GLB and glTF are then written as usual, with a warning.

## Data of each copy

The vertex data that is the same over a leaf moves to the copy (only with wind data on):

| glTF | USD | Holds |
| --- | --- | --- |
| `_TREEGEN_WIND` (vec4) | `primvars:treegen_wind_copy` | phase, bend weight, crown occlusion (mean over the leaf), level: `COLOR_0.g`, `.b`, `.a` and `TEXCOORD_2.y` of `engine-data.md` |
| `_TREEGEN_PIVOT` (vec3) | `primvars:treegen_pivot_copy` | pivot of the stem: `TEXCOORD_1.xy`, `TEXCOORD_2.x` |

The shape keeps `COLOR_0.r` (flutter, 0.5 at the base to 1 at the tip) and its own normals. In a mesh the normals lean
towards the crown and differ in every leaf; a shader can redo that from the place of the copy: blend with
`normalize((position - centre) / radii²)` of the crown.

`<name>_export.json` lists them under `leaf_instances`: LOD, part, material, copies, triangles of the shape. `lods[].triangles`
stays what is drawn.

## In the code

`treegen/mesh/parts.py`. The mesher only notes which cards share a shape (`Mesh.copies`); meshes stay whole, so LODs, the
impostor, the preview, the atlas and the statistics do not know about it. `split` takes the notes at export time.
`io.gltf.read` understands the extension, so such a file can be imported again.

## Checked

Copies rebuild every vertex of the mesh within 0.1 mm; three.js reads the same bounds from both files. **Not checked** in an
engine. The Unity package does not use it: there a whole forest is instanced instead (`AskrForest`), which saves more.
