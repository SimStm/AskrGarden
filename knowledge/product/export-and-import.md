---
type: Concept
title: Export and import
description: Which formats TreeGenerator writes and reads, how each writer is built, and the chosen FBX route with its fallback.
tags: [product, export, import, gltf, fbx, usd, obj]
---

# Export and import

Research: `knowledge/research/file-formats-and-fbx.md`.

## Formats

| Format | Export | Import | Built with |
| --- | --- | --- | --- |
| GLB / glTF 2.0 | yes (main format) | yes | own writer and reader, stdlib + numpy |
| FBX (binary 7.4) | yes | yes (meshes, UVs, normals, materials) | own writer and reader, stdlib + numpy |
| OBJ + MTL | yes | yes | own, text |
| USD (`.usda`) | yes | no (later) | own text writer, no `usd-core` |
| `.askrgarden` / `.treegenz` | yes | yes | `treegen/project.py` (`file-format.md`) |
| `.spm` / `.stt` (SpeedTree, import) | yes: patch of the original or a new synthesized project (`spm-export.md`) | yes, converted to `.askrgarden` (`spm-import.md`) | `treegen/spm.py`, `treegen/spm_write.py` |

Every export also writes `<name>_export.json`: the files written, the LODs, the material slots and texture files,
units and axes, and the meaning of each engine vertex channel (`engine-data.md`).

## glTF / GLB — the reference output

- Hand-written: a JSON chunk and a binary chunk, accessors from numpy arrays. No `pygltflib` (one maintainer,
  infrequent releases) and nothing to install.
- One mesh per LOD, one primitive per material. `alphaMode: "MASK"` + `alphaCutoff` and `doubleSided` for leaves.
- No `KHR_texture_transform`: bark tiling is baked into the UVs (`textures-and-materials.md`). Not used:
  `KHR_materials_diffuse_transmission` (glTFast, the three.js loader and the validator do not support it), so leaf
  translucency travels in `extras.treegen`. `EXT_mesh_gpu_instancing` works in glTFast and three.js and is kept for a
  later leaf-instancing option; `KHR_mesh_quantization` stays off.
- Engine vertex data goes in `COLOR_0`, `TEXCOORD_1`, `TEXCOORD_2` (standard attributes every importer keeps), not
  in custom `_ATTRIBUTES`: glTFast documents only colours and UV sets, and three.js lower-cases custom names.
- Tree data the format has no place for (LOD screen sizes, wind channel meanings, height textures) goes in
  `extras.treegen`.
- Validation: tests parse the output back; the Khronos `gltf-validator` (npm, inside `web/`) runs in the test suite
  when Node is present.

## FBX — the chosen route

**Our own minimal binary FBX 7.4 writer in Python.**

| Route | Why not the default |
| --- | --- |
| Blender headless | needs a ~400 MB install (owner's yes), GPL program (fine as an external process, not bundled) |
| Autodesk FBX SDK | licence does not allow us to bundle it; Python 3.12/3.13 bindings unclear |
| Assimp | its FBX exporter is marked experimental; native library per platform |
| three.js / FBX2glTF | import only, or need the SDK |

Why our own writer is reasonable: the binary format's node-record structure is publicly described (Blender
developer notes, 2013), a game tree needs a small subset (one model per LOD, geometry with positions, normals, UV
sets, vertex colours, materials, texture file references, global settings for axis and units), and a writer of
that subset is a few hundred lines with zlib-compressed arrays. It adds no install, and it is the same on Windows
and macOS.

How we make sure it works:

1. Round-trip tests: our FBX reader reads what the writer wrote.
2. An independent reader: the three.js `FBXLoader` (in `web/node_modules`) loads every test FBX in a Node test.
3. A manual Unity import check (recorded in the change bundle): mesh, UVs, normals, vertex colours, material slots,
   texture paths, scale 1 = 1 m, Y up.

**Fallback:** if Unity rejects something our writer cannot fix quickly, `askrgarden-cli export --fbx-via blender` runs
Blender headless on the GLB (`blender -b --python`), only when Blender is installed. Installing it needs the owner's
yes. Run with Blender 5.3.1 on 2026-12-23: three LODs under one empty, scale 1, the three UV sets and the vertex colours.

**Blender 5.3.1 opens** GLB, FBX, OBJ and USD (2026-12-23): same size, up is up, textures on, bones in GLB and FBX. In
GLB the wind data tints the tree (`engine-data.md`); in OBJ Blender opens the normal map as sRGB, which darkens the bark:
set that image to *Non-Color*.

**FBX import** uses our own reader (binary 7.x; ASCII FBX is refused with a message to re-save as binary). In the
editor, an FBX dropped on a `mesh_input` node is sent to the server and read by the core, so the result is the
same as from the CLI.

## FBX — what the writer writes (`treegen/io/fbx.py`)

- Binary 7.4, deterministic (fixed creation time and file id, ids in creation order, zlib level 6 for arrays over
  128 bytes).
- A `Null` model `<name>` with one mesh model per LOD, `<name>_LOD<n>`: the suffix Unity turns into an LOD Group.
- One geometry per LOD holding all its materials (`LayerElementMaterial` by polygon, `AllSame` for one material).
  Layers: normals (by polygon vertex), UV set 0 `UVMap`, vertex colours `treegen_wind` (wind layout), UV set 1
  `treegen_pivot_xy`, UV set 2 `treegen_pivot_z_level` (Unity `uv`, `uv2`, `uv3` = mesh channels 0, 1, 2).
- Phong materials (the type every importer maps), with textures linked by property: `DiffuseColor` (base colour,
  alpha = opacity when cut out), `NormalMap` (OpenGL), `SpecularFactor` (roughness file), `ReflectionFactor`
  (metallic file), `TransparentColor` (base colour with alpha, cut-out leaves). Texture files sit beside the FBX
  and are referenced by relative name. Occlusion and translucency maps have no FBX slot: they are written beside it too and
  listed in the sidecar, where the engine packages read them.
- A baked impostor adds one more model, the card, named `<name>_LOD<N>` (N = number of mesh LODs, so it is the last
  LOD Group level; Unity only groups names that END in `_LOD<n>`, so the GLB name `<name>_LOD<N>_Impostor` is not
  used here). Layers: normals, UV set 0 (atlas cell (0, 0)), UV set 1 `treegen_card_uv` (card-local), no wind data.
  One material `<name>_impostor` with the BaseColor atlas linked as `DiffuseColor` and `TransparentColor` (cut-out).
  With `--fbx-via blender` the card is left out (warning); the atlases and metadata are still written.
- With `tree_output.bones` on: limb nodes, one skin per LOD and a bind pose (`bones.md`).
- Global settings: Y up, front +Z, right-handed, `UnitScaleFactor` 100 (1 unit = 1 m).
- The reader parses 7.x binary (32- and 64-bit records), applies `UnitScaleFactor`, triangulates polygons, reads
  normals and UV set 0 in every mapping mode, and takes only LOD0 of a treegen file.

## OBJ + MTL

A fallback for tools that read nothing else. One `.obj` per LOD (`<name>.obj` is LOD0, then `<name>_LOD<n>.obj`)
sharing `<name>.mtl`. Writes `Kd`, `d`, `Pr`, `Pm`, `map_Kd` (alpha = opacity for leaves), `map_d` (opacity, in grey and in
alpha: Blender reads the alpha; the base colour itself when it carries the alpha),
`norm` + `map_Bump`, `map_Pr`, `map_Pm`, `disp`, `map_Ka` (AO). UV v is flipped (OBJ v grows upwards). No engine
vertex data. A baked impostor adds `<name>_LOD<N>_Impostor.obj` (one object, material `<name>_impostor` in the same
`.mtl` with `map_Kd` = the BaseColor atlas; UV0 only, OBJ has no second set).

## USD

A hand-written `.usda` (text) per LOD, like OBJ (`<name>.usda` = LOD0, `<name>_LOD<n>.usda`), with
`UsdGeomMesh`, `primvars:st` (v flipped), `displayColor`, engine data as primvars (`treegen_wind` colour4f, `st1`,
`st2`), and one `UsdPreviewSurface` per material (`diffuseColor`, `normal` via a scale/bias `UsdUVTexture`,
`roughness`, `metallic`, `occlusion`, `opacity` from the base colour alpha + `opacityThreshold`, `displacement`).
`upAxis = "Y"`, `metersPerUnit = 1`. A `LOD` variant set would be the USD way to hold LODs in one file, but the
three.js reader does not compose inline variant sets (nor `active` / `visibility`), so each LOD gets its own file.
No `usd-core` dependency (its licence still needs review and it adds 13+ MB). USDZ later, if an Apple target
appears. A baked impostor adds `<name>_LOD<N>_Impostor.usda` (Xform `LOD<N>_Impostor`, `primvars:st` into atlas cell
(0, 0), `primvars:st1` card-local, opacity from the atlas alpha).

## How each writer is checked

- pytest round trips: our reader reads what each writer wrote (triangle counts, bounds, UV range), the FBX record
  tree has the expected models, layers and texture links, and every writer is byte-for-byte deterministic.
- An independent reader: `web/scripts/load-three.mjs` loads GLB, glTF, FBX, OBJ (+MTL) and USDA with the three.js
  loaders (`tests/test_node_tools.py`): same triangle totals for GLB, glTF and FBX, three UV sets and vertex colours
  in GLB and FBX, the same LOD0 in OBJ and USDA.
- Unity: `scripts/unity_fbx_check.py <file.fbx>` imports the FBX into a throwaway Unity project in batch mode
  and prints scale, LOD Group, meshes, UV sets, colours and materials (result of the first run in
  `knowledge/changes/2026-12-03/formats-obj-usd-fbx/`).

## Bundles — `.treegenz`

`askrgarden-cli pack <project>` zips the project and every file it references (texture slots, `mesh_input` files,
PBRGenerator manifests with the maps they list); files outside the project folder go under `external/<n>/` and
the document is rewritten to point there. `askrgarden-cli unpack` refuses unsafe paths (`..`, absolute). Layout in
`file-format.md`.

## Import

`askrgarden-cli import <file>` prints what a mesh, a PBRGenerator manifest or a texture pack (`.pbrpack`, `.zip`; `--extract DIR` unpacks it) holds. Readers: `treegen.io.read_mesh`
(GLB, glTF, OBJ, FBX), joining all parts into one mesh (only LOD0 of a treegen file).

Imported meshes feed a `mesh_input` node: a custom leaf card, a fruit, a hand-made trunk base, or a reference model
to compare against. Importing a whole tree from another tool keeps it as a mesh: it does not become an editable
graph.
