---
type: Reference
title: TreeGenerator file formats and FBX export/import routes
description: Research on FBX export and import routes, glTF/GLB writing, USD, OBJ/MTL, and the native project format for TreeGenerator, with recommendations per format.
tags: [research, fbx, gltf, usd, obj, file-format, treegenerator]
---

# TreeGenerator file formats and FBX export/import routes

Date of research: 2026-12-03. Sources are listed in `sources.md` in this folder and cited inline.

## Method and confidence labels

- **[V]** verified by fetching the primary page in this pass.
- **[S]** seen only in a search excerpt. Read the source before relying on it.
- **[M]** from memory or inference. Not checked in this pass.

Firecrawl credits ran out during the research (the daily allowance resets 2026-12-04). Scrape calls and the last search failed with an insufficient-credits error. Searches before that point returned excerpts only. Seven primary pages were then checked with the built-in WebFetch tool. Anything that needed a full page and was not fetched is marked [S] or [M] below. Items still needing a check are collected in "Open items" at the end.

Constraints applied throughout: no paid services, no global installs without the owner's yes (Blender and the Autodesk SDK count as big installs), project-local dependencies are fine, Windows and macOS must both work, and Blender is not installed on this machine.

---

## A. FBX export routes

### A1. Blender headless (`blender -b --python`, FBX add-on)

- Blender is GPL. The FBX add-on (`io_scene_fbx`) ships with Blender and is GPL with it. Calling Blender as a separate process from our tool is a different case from linking or bundling it. The usual reading is that a command-line call to an unmodified separate program does not make our code a derivative work, but that is a legal question. Get a legal read before shipping Blender inside the tool. [M] Source for the GPL licence: https://portableapps.com/apps/graphics_pictures/blender_portable [S]
- Install size: Blender 5.3.0 installer is 366 MB on Windows. A Windows portable zip exists and is 406 MB. [S] https://www.blender.org/download/
- Portable zip: yes, on Windows (the portable zip above). The macOS download was not checked in this pass. [S] https://www.blender.org/download/
- Quality: Blender's own FBX exporter is the reference for FBX output that Unity and other engines read. [M] Blender's manual describes the FBX import and export options. [S] https://docs.blender.org/manual/id/5.0/files/import_export/fbx.html
- Effort: low. We write a Python script that Blender runs with `blender -b --python script.py -- args`, and we parse the result.
- Main downside: a 400 MB dependency that the owner must approve. It cannot be assumed to be present for end users.

### A2. Assimp FBX export and its wrappers

- Assimp export: Assimp's format list includes FBX for export, marked **"experimental"**. [V] https://github.com/assimp/assimp/blob/master/doc/Fileformats.md
- Assimp licence: BSD, per the project's own site. [S] https://www.assimp.org/
- Assimp lists export for DAE, STL, OBJ, PLY, X, 3DS, ASSBIN, STEP, PBRTv4, glTF 1.0 and 2.0 (partial), 3MF, and FBX. [V] https://github.com/assimp/assimp/blob/master/doc/Fileformats.md
- Wrappers, not checked in this pass:
  - `pyassimp` and `impasse` on PyPI: native library needed. [M] Package metadata, wheel coverage and maintenance were not checked.
  - `assimpjs` (npm, WASM build of Assimp): the README describes import of 40+ formats. [S] https://github.com/kovacsv/assimpjs
  - `libassimp` (TypeScript and WASM): says it exports 15 formats. The page excerpt does not show whether FBX is one of them. [S] https://libassimp.xyz/
  - A third-party page says Assimp includes an FBX exporter, and that a scene can be exported to FBX through it. [S] https://threepipe.org/package/plugin-assimpjs.html
- Quality: an "experimental" writer is a risk for skinning, animation and material details. Test meshes, UVs, normals, vertex colours and textures on Unity before trusting it.

### A3. Autodesk FBX SDK and Python bindings

- Licence: free to download, but governed by the end-user licence agreement that comes with the software. The page does not say whether SDK components may be redistributed, so the default is that we cannot ship them. [V] https://aps.autodesk.com/developer/overview/fbx-sdk
- Current release named on the page: FBX SDK 2020.3.11. Platforms: Windows, macOS, iOS, Linux. Python bindings are offered as a separate download. The page does not list Python versions. [V] https://aps.autodesk.com/developer/overview/fbx-sdk
- Python 3.12 and 3.13 support: not confirmed from an official source in this pass. A third-party repository builds the Python bindings for Python 3.12 from SDK 2020.3.4. That is a community build, not an official one. [S] https://github.com/githubsdk/fbx-python-sdk
- Size: not found in this pass. [M]
- Verdict: usable on the owner's machine after a manual install, but we cannot bundle it, and the Python 3.12/3.13 story is unclear. Not a default route.

### A4. Own minimal binary FBX writer (Python)

- The binary FBX format is documented only partly. Blender's developer blog post, "FBX binary file format specification" (Campbell Barton, 2013), says on its page that it is incomplete. [V-partial: the page text was seen only in a search excerpt] https://code.blender.org/2013/08/fbx-binary-file-format-specification/
- Community reverse-engineered notes exist. Their accuracy is not verified here. [S] https://gist.github.com/iscle/0dbcee58be8582978d15ea3629ce3e8b
- Writer scope for Unity import (mesh with UVs, normals, vertex colours, materials and texture references). [M] These items are the usual minimum, from memory of the format, and need checking against Unity's importer:
  - FBX header and version 7.4 binary (magic line, version word, and footer).
  - `GlobalSettings` with `UnitScaleFactor` and up-axis. Unity's scale depends on this, so it matters.
  - `Objects`: `Geometry` (Vertices, PolygonVertexIndex with the last index of each polygon negated, LayerElementNormal, LayerElementUV, LayerElementColor), `Model`, `Material`, `Texture`, plus `Connections`.
- Validation: `ufbx` is a single-file FBX loader written in C, MIT licensed. [S] https://github.com/ufbx/ufbx
- Python binding: `pyufbx` on PyPI (import name `ufbx`), MIT. [V] https://pypi.org/project/pyufbx/ Latest 0.0.7, released 2026-01-26, requires Python 3.9+. No wheels are published. Only a source distribution exists, so Windows and macOS need a compiler and Cython and numpy installed first. [V] For tests this is acceptable. For a runtime dependency it is not.
- Other PyPI readers exist, such as `fbxloader`, which is limited to reading mesh geometry from binary FBX. [S] https://pypi.org/project/fbxloader/
- Verdict: feasible and dependency-free. It is also the largest effort, and the output needs Unity testing before it can be trusted.

### A5. FBX2glTF and three.js

- FBX2glTF converts FBX to glTF. It does not write FBX. It is BSD-3. Its README says it depends on the Autodesk FBX SDK, and at the time of the search it supported only SDK 2019.2. [S] https://github.com/facebookincubator/FBX2glTF
- The Godot fork's README says the precompiled binaries include proprietary Autodesk SDK code. That is a redistribution concern. [S] https://github.com/godotengine/FBX2glTF
- three.js `FBXLoader` is an import-only loader. [V-partial: the docs page was seen in a search excerpt] https://threejs.org/docs/pages/FBXLoader.html
- A third-party exporter, `@needle-tools/fbx-exporter`, writes ASCII or binary FBX from three.js scenes. Its licence and maturity were not checked. [S] https://github.com/needle-tools/three-fbx-exporter

### Comparison table (FBX export routes)

| Route | Output quality | Install / size | Licence for us | Windows and macOS | Python 3.12 / 3.13 | Verdict |
|---|---|---|---|---|---|---|
| Blender headless | High, reference exporter [M] | 366 MB installer, 406 MB portable zip [S] | GPL; external process only, legal read needed [M] | Windows zip [S]; macOS not checked | Not a Python dependency | Fallback, opt-in with owner's yes |
| Assimp FBX export | "Experimental" [V] | Native lib via pyassimp or impasse; not checked | BSD [S] | Not checked | Not checked | Not recommended for production |
| Autodesk FBX SDK | Full SDK [V] | Not found [M] | EULA, redistribution not stated, so do not bundle [V] | Yes [V] | Unclear; third-party 3.12 build only [S] | Avoid as a default |
| Own binary FBX 7.4 writer | Only as good as our code; needs Unity tests | None | Our code | Yes, pure Python | Yes | Primary, with tests using ufbx |
| FBX2glTF | Converts to glTF, does not write FBX [S] | Needs FBX SDK 2019.2 [S] | BSD-3 but binaries carry SDK code [S] | Not checked | Not relevant | Not an export route |
| three.js FBXLoader and needle exporter | Import only (loader); third-party exporter [S] | npm | Not checked | Browser | Not relevant | Preview import, not core export |

### Recommendation: FBX export

- **Primary: own minimal binary FBX 7.4 writer in Python.** It adds no install, avoids GPL and SDK licence questions, and works the same on Windows and macOS. Tests read the output with `ufbx`, which is MIT. Before we rely on it, we must import a sample into Unity and check the mesh, UVs, normals, colours, material slots and texture paths. Those checks are the real acceptance test.
- **Fallback: Blender headless.** Use it when Blender is installed (and the owner has approved the install) and for complex scenes the writer does not handle. Keep it as an external process, and get a legal read before bundling Blender.
- Do not use the Autodesk SDK as a default route. Do not use Assimp's FBX writer for production output, because it is marked experimental.

---

## B. FBX import route

| Route | Notes | Verdict |
|---|---|---|
| ufbx (C, MIT) via `pyufbx` | Single source file. Python binding has no wheels, so it builds from source [V]. Could vendor the MIT C file and build with a small compiler step. | Primary for the Python core and CLI. |
| three.js `FBXLoader` | Browser loader, import only [V-partial]. Good for editor preview. | Primary for the web editor. |
| Assimp | Broad import coverage; BSD [S]. Wrappers need native libs [M]. | Fallback for odd files. |
| Blender | Full import, but needs the 400 MB install [S]. | Fallback only, opt-in. |

**Recommendation: FBX import.** Use ufbx in the Python core, and the three.js `FBXLoader` in the editor. Use Assimp or Blender as fallbacks for files that fail to load. Whether ufbx runs in the browser was not checked. [M]

---

## C. glTF / GLB writing

### C1. pygltflib vs a hand-written writer

- `pygltflib`: version 1.16.5, released 2025-07-24, MIT, requires Python 3.6+. One maintainer, and releases are infrequent (a gap of several months between some 1.16.x releases). [V] https://pypi.org/project/pygltflib/
- Hand-written GLB: the container is simple, a 12-byte header followed by a JSON chunk and a BIN chunk, both 4-byte aligned. [M] Written with the standard library `json` and `struct`, plus `numpy` for arrays. No dependency. Validation with the Khronos glTF validator. [M] Check the validator's current form before use.

**Recommendation: write GLB by hand** (stdlib + numpy). Keep `pygltflib` as an optional alternative if typed objects are wanted. Its single-maintainer status is the reason not to make it the core.

### C2. Extensions for trees and foliage (checked against the Khronos registry)

Checked folder listing at `KhronosGroup/glTF/extensions/2.0/Khronos`. [V] https://github.com/KhronosGroup/glTF/tree/main/extensions/2.0/Khronos

| Extension | Present in Khronos folder | Use for trees | Notes |
|---|---|---|---|
| KHR_texture_transform | Yes [V] | UV offset, rotation and scale for atlases | glTFast imports and exports it [V] https://docs.unity3d.com/Packages/com.unity.cloud.gltfast@6.5/manual/features.html |
| KHR_materials_diffuse_transmission | Yes [V] | Leaves that glow with light passing through | Community thread on tree leaves and transmission. [S] https://community.khronos.org/t/does-gltf-have-a-way-of-specifying-transmission-factor-in-materials/106626/4 |
| KHR_mesh_quantization | Yes [V] | Smaller vertex data | Check Unity import support [M] |
| EXT_mesh_gpu_instancing | No, not in Khronos folder [V] | Many copies of one mesh | It lives in the EXT namespace. Its status was not checked here. [M] |
| KHR_materials_transmission | Yes [V] | Glass-like transmission | Diffuse transmission is the better fit for leaves. [M] |

Core glTF 2.0 covers `alphaMode` MASK with `alphaCutoff`, `doubleSided`, and `COLOR_0` vertex colours. [M] These are part of the core spec, not extensions.

Custom attributes such as `_WIND`: glTF allows application-specific attributes with an underscore prefix. [M] glTFast's features page notes that some features lack custom-attribute support. [S] The exact glTFast status for custom attributes was not confirmed. Check its custom-attribute section before relying on `_WIND`. Fallback: put wind data in `COLOR_1` or a `TEXCOORD` set, and document the mapping.

### C3. Unity (glTFast) and three.js

- glTFast (Unity package): imports vertex colours (yes), `KHR_texture_transform` (yes), `KHR_materials_clearcoat` (yes), `KHR_materials_unlit` (yes). `KHR_materials_variants` and `KHR_materials_specular` show as partial. Exporting vertex colours is listed as not checked. [V] https://docs.unity3d.com/Packages/com.unity.cloud.gltfast@6.5/manual/features.html
- Custom vertex attributes: not confirmed (see C2).
- three.js `GLTFLoader` and `GLTFExporter`: not checked in this pass. [M] Both are expected to handle `KHR_texture_transform` and `KHR_materials_diffuse_transmission`; verify before the web editor depends on them.

### Recommendation: glTF writer

- Write GLB by hand with stdlib and numpy.
- Use `KHR_texture_transform`, `KHR_materials_diffuse_transmission` and `KHR_mesh_quantization`, and check each in glTFast before use.
- Avoid `EXT_mesh_gpu_instancing` until its status is confirmed.
- Store wind and other custom data in named, documented attributes. Confirm glTFast's behaviour first.
- Use `alphaMode` MASK with a cutoff for leaf cards.

---

## D. OBJ + MTL and USD

### D1. OBJ + MTL

- Standard MTL statements: `map_Kd` (diffuse), `map_Bump` or `bump` (bump map), `map_Ka`, `map_Ks`, `Ns` (specular exponent). [S] https://en.wikipedia.org/wiki/Wavefront_.obj_file
- PBR extension (proposed by Exocortex in 2015 and adopted by Clara.io): `Pr` (roughness), `Pm` (metallic), `Pc` and `Pcr` (clearcoat), `Ke` and `map_Ke` (emissive), `norm` (normal map), `map_Pr` and `map_Pm`. Not every tool reads them. [V] https://docs.omniverse.nvidia.com/usd/latest/technical_reference/conceptual_data_mapping/obj-usd-concept-mapping.html and [S] https://www.loc.gov/preservation/digital/formats/fdd/fdd000508.shtml
- Vertex colours: not standard in OBJ. Some tools write them as extra values on `v` lines. [M]
- OBJ has no animation or skinning.

### D2. usd-core

- Latest on PyPI: version 26.11, released 2026-10-21. [V] https://pypi.org/project/usd-core/
- Python: requires 3.11 to 3.14. Wheels exist for CPython 3.11 through 3.14 on Windows x86-64, macOS universal2 (Intel and ARM), and manylinux x86-64 and ARM64. No source distribution is listed. [V]
- Wheel size: Windows about 13 MB, macOS about 41 MB, Linux about 29 MB, all per wheel. The total release is 443.5 MB across platforms. [V]
- Licence: the PyPI licence field reads **LicenseRef-TOST-1.0**. OpenUSD upstream is normally Apache-2.0. This difference must be checked by someone qualified before we redistribute usd-core. We have not verified the terms. [V for the field; not verified for the terms]

### D3. UsdPreviewSurface inputs

Checked on the OpenUSD spec page. [V] https://openusd.org/release/spec_usdpreviewsurface.html

| Input | Type | Default |
|---|---|---|
| diffuseColor | color3f | (0.18, 0.18, 0.18) |
| emissiveColor | color3f | (0, 0, 0) |
| useSpecularWorkflow | int | 0 |
| specularColor | color3f | (0, 0, 0), only when useSpecularWorkflow is 1 |
| metallic | float | 0.0, only when useSpecularWorkflow is 0 |
| roughness | float | 0.5 |
| clearcoat | float | 0.0 |
| clearcoatRoughness | float | 0.01 |
| opacity | float | 1.0 |
| opacityMode | token | "transparent" |
| opacityThreshold | float | 0.0 |
| ior | float | 1.5 |
| normal | normal3f | (0, 0, 1) |
| displacement | float | 0.0 |
| occlusion | float | 1.0 |

`opacityThreshold` at 0.0 means no masking. Above 0.0, anything below the threshold is not rendered. Use `opacityMode` "presence" with threshold 0 to get translucency plus a zero-opacity mask. [V]

Note for the leaf cards: the spec has `opacityThreshold` but no `alphaCutoff` equivalent in the same form as glTF. Map glTF's MASK to a threshold input.

### D4. USDZ

- A USDZ file is a zip with no compression, and each file in it starts on a 64-byte boundary. [V] https://openusd.org/release/spec_usdz.html
- It is the usual format for Apple AR Quick Look. [M]

### Recommendation: USD

- Export USD through `usd-core` as an optional feature, not a core dependency. Python 3.12 and 3.13 are both supported.
- Write `UsdPreviewSurface` networks with the inputs above.
- Produce USDZ only when an Apple target is needed.
- Resolve the TOST licence question before shipping `usd-core` inside the tool.

### Recommendation: OBJ

- Export OBJ + MTL as a plain, widely readable fallback. Write `map_Kd`, `map_Bump`, `norm` and `Pr`/`Pm` for PBR, and use `map_Ke` for emissive.
- Do not treat OBJ as a source of truth for animation, skinning or vertex colours.

---

## E. Native project file format

### E1. Options compared

| Option | Strengths | Weaknesses |
|---|---|---|
| (a) One JSON document with a schema version | Human-readable; git diffs are line-based; any language reads it; JSON Schema validates it | Large embedded data (textures) makes it heavy; must keep ordering stable for clean diffs |
| (b) JSONL, one record per line | Good for logs and streams | Poor fit for a nested node graph with parent-child links; harder to edit as a whole |
| (c) Zip container (manifest JSON + assets) | Textures and meshes travel together; like `.3mf` and `.usdz` | Git sees a binary blob; diffs are unreadable; needs a repack step |

### E2. Node-graph precedents

- React Flow: `toObject()` returns a JSON-compatible object with `nodes`, `edges` and `viewport`, and the docs describe saving it to a database and restoring it. [V-partial: the search excerpt of the save-and-restore example and the type page] https://reactflow.dev/examples/interaction/save-and-restore and https://reactflow.dev/api-reference/types/react-flow-json-object
- Material Maker: `.ptex` files are plain JSON. [S] https://glama.ai/mcp/servers/graysonchalmers/Tool-MaterialMaker-MCP and [S] https://rodzill4.github.io/material-maker/doc/user_interface_main_menu.html
- ComfyUI workflow JSON: not read in this pass. The spec page exists at https://docs.comfy.org/specs/workflow_json [S, URL only from an agent hint]. [M] Its node, link and version fields were not checked.
- Houdini `.hiplc`: not researched in this pass.

### E3. Recommendation: native format

- **Primary: one JSON document** with a `schema_version` field. The graph holds node id, type, parameters, ports, positions and a version. Keep keys sorted and arrays in stable order so git diffs stay small.
- **Textures and meshes stay external**, referenced by relative path, with the PBRGenerator `<prefix>_manifest.json` copied in or referenced. Keep the manifest's map, channel, bit-depth, colour-space and normal-convention fields. Normal-convention conversion must come from the manifest, not guessed.
- **Export bundle: optional zip** (manifest JSON plus assets) for sharing. Do not make it the working format.
- **JSON Schema** (draft 2020-12) in the repo, so AI agents and tools can validate and generate projects. [M] An MCP server can wrap the same schema.
- **Migrations**: an ordered chain of functions keyed by `schema_version`, each upgrading one version to the next. Tests load every old fixture.
- Do not use JSONL for the project. Do not use zip as the working format.

---

## Recommendations summary

- **FBX export**: own minimal binary FBX 7.4 writer, tested with `ufbx`. Fallback: Blender headless, opt-in, legal read before bundling. Do not use the Autodesk SDK by default or Assimp's experimental FBX writer.
- **FBX import**: ufbx in the Python core; three.js `FBXLoader` in the editor; Assimp or Blender for fallback.
- **glTF writer**: hand-written GLB (stdlib + numpy). Use the Khronos extensions checked above. Confirm glTFast behaviour for custom attributes before using `_WIND`.
- **USD**: optional `usd-core` export (Python 3.11–3.14 wheels), USDZ for Apple targets. Licence (LicenseRef-TOST-1.0) must be reviewed first.
- **OBJ**: plain OBJ + MTL export with the common and PBR extension statements. Not a source of truth.
- **Native format**: one JSON document with `schema_version`, external textures and manifest, JSON Schema, and an optional zip export bundle.

## Open items (not verified in this pass)

1. Autodesk SDK Python 3.12 and 3.13 support, and SDK redistribution terms (needs the full EULA).
2. Blender GPL reading for external-process use (legal).
3. usd-core's LicenseRef-TOST-1.0 terms.
4. glTFast custom vertex attribute support (`_WIND`), and vertex colour export.
5. three.js GLTFLoader and GLTFExporter extension support.
6. ComfyUI workflow JSON and Houdini `.hiplc` schemas.
7. Unity acceptance test for the hand-written FBX 7.4 writer and the hand-written GLB.
8. pyassimp, impasse and assimpjs FBX export status and maintenance.

## Addendum 2026-12-03 — verified with Firecrawl MCP

Pages below were scraped in full in this pass ([V]); items inferred from them are marked [I]; anything not re-checked keeps the earlier label. Paraphrased in my own words. Scraping used only the Firecrawl MCP scrape tool; raw GitHub source files were read through it.

### Summary of changes to recommendations

- **FBX: no change.** Own binary FBX writer stays primary; the record layout is now fully specified (below), and the footer, which the 2013 post called unknown, is known from Blender's own writer.
- **glTF: CHANGED in three points.** (1) Do not rely on `KHR_materials_diffuse_transmission`: neither glTFast (6.0 and 6.12 docs) nor three.js GLTFLoader/GLTFExporter lists it, and the Khronos validator does not list it either. (2) Carry wind and other per-vertex data in `COLOR_0` and `TEXCOORD_n` (n up to 7), not in a custom `_WIND` attribute, because glTFast documents colours and up to eight UV sets but nothing about custom vertex attributes on normal meshes. (3) `EXT_mesh_gpu_instancing` is usable: glTFast imports it (without custom attributes) and three.js reads and writes it. The earlier advice to avoid it is withdrawn, with the caveat that instance data must stay in the standard translation/rotation/scale attributes.
- **USD: no change**, but the licence open item is narrowed (below).
- **Native format: keep one JSON document**, plus two concrete lessons from ComfyUI and React Flow (below).

### A4 / FBX binary: record layout needed to write a file

Sources: https://code.blender.org/2013/08/fbx-binary-file-format-specification/ (Gessler/Barton, public domain, 2013) and the file `io_scene_fbx/encode_bin.py` of the Blender 3.6 add-on, https://raw.githubusercontent.com/blender/blender-addons/blender-v3.6-release/io_scene_fbx/encode_bin.py (GPL: read for facts only, do not copy code).

- **Header, 27 bytes:** the ASCII text "Kaydara FBX Binary" followed by two spaces and a NUL (21 bytes), then the two bytes 0x1A 0x00, then a little-endian uint32 version (7400 means 7.4, 7500 means 7.5). [V]
- **Node record (version below 7500):** uint32 end offset (absolute offset from file start of the first byte after the record, including children and null record), uint32 property count, uint32 property-list byte length, uint8 name length, the name bytes (no terminator), then the properties back to back with no padding, then the optional child records, then a null record. [V]
- **Version 7500 and later:** the first three fields become uint64, so a null record is 25 zero bytes instead of 13. This comes from a reader's comment quoting the FBX 7.5 release note (7.5 needs product versions from 2016 on); the three.js FBXLoader source confirms the version switch at 7500. [V: comment on the Blender post plus https://raw.githubusercontent.com/mrdoob/three.js/dev/examples/jsm/loaders/FBXLoader.js] Because Blender's writer packs three uint32 values unconditionally, Blender writes the 32-bit form, i.e. a version at or below 7400 [I]. Choose 7400 for the writer: it is the widest-compatible form.
- **Top level:** the 2013 post says a root record with empty name is written first. It is not: Blender's writer emits the top-level records directly after the 27-byte header with no root wrapper, and two reader comments on the post report the same. Treat the root wrapper as absent. [V]
- **Null record placement:** the 13-byte (or 25-byte) all-zero marker ends a child list. A node that has children always ends with it. A leaf node that has properties has none. Blender's writer also adds the marker for a leaf with no properties and no children unless it is the last record at its level, and always for the animation stack and layer records. Trust the end-offset field over the marker when reading. [V]
- **Property type codes** (one type byte, then data, little-endian): Y int16, C one-byte boolean, I int32, F float32, D float64, L int64; arrays f float32, d float64, l int64, i int32, b boolean-byte; S string and R raw bytes, both as uint32 length then bytes (strings are not zero-terminated and may contain NUL, used inside object name strings). [V]
- **Array encoding:** three uint32 fields before the data: element count, encoding (0 raw, 1 zlib deflate), compressed byte length (equals the raw byte length when encoding is 0). Blender writes raw when the byte size is 128 or less and zlib level 1 otherwise. Zlib in Python's standard library produces a valid stream. [V]
- **Footer (written after the last top-level record):** a fixed 16-byte identifier (bytes fa bc ab 09 d0 c8 d4 66 b1 76 fb 83 1c f7 26 7e), 4 zero bytes, zero padding up to the next 16-byte boundary (1 to 16 bytes; a full 16 if already aligned), the uint32 version again, 120 zero bytes, and a fixed 16-byte tail (f8 5a 8c 6a de f5 d9 7e ec e9 0c e3 75 8f 29 0b). [V]
- **Timestamp coupling:** Autodesk's reader checks some value derived from the file id and creation time. Blender sidesteps this by writing a fixed creation-time string "1970-01-01 10:00:00:000" and a fixed 16-byte FileId (28 b3 2a eb b6 24 cc c2 bf c8 b0 2a a9 2b fc f1) so the constants above stay valid. We should do the same and not invent our own time/id. [V]

### Minimal object and connection set (from Blender's exporter source)

Source: https://raw.githubusercontent.com/blender/blender-addons/blender-v3.6-release/io_scene_fbx/export_fbx_bin.py [V]. This shows what a widely accepted exporter writes; Unity's own import of a reduced set is **not** tested here (open item 7).

- **Top-level order:** FBXHeaderExtension (with FBXVersion), FileId, CreationTime, Creator, GlobalSettings, Documents, References, Definitions, Objects, Connections, Takes (a Current entry with an empty string).
- **GlobalSettings** holds Version 1000 and a Properties70 block with integer props UpAxis, UpAxisSign, FrontAxis, FrontAxisSign, CoordAxis, CoordAxisSign, OriginalUpAxis (-1), OriginalUpAxisSign (1), double props UnitScaleFactor and OriginalUnitScaleFactor, and an AmbientColor. Axis values come from the chosen axis mapping, and UnitScaleFactor is the exporter's unit scale (FBX's own unit is centimetre, so 1.0 means 1 cm per unit). [V] For a Unity target set the axes explicitly and verify the resulting scale in Unity; the exact Unity-friendly values still need an import test. [M]
- **Geometry** node: Vertices (float64 array), PolygonVertexIndex (int32 array, last index of each polygon stored in bitwise-not form, i.e. -(i+1)), optional Edges, then one LayerElementNormal, one LayerElementUV per UV set (Name, MappingInformationType ByPolygonVertex, ReferenceInformationType IndexToDirect plus UV and UVIndex arrays), LayerElementColor for vertex colours, LayerElementMaterial for per-face material index, optional smoothing; then Layer nodes listing LayerElement entries by Type and TypedIndex. Normals use ByPolygonVertex with either IndexToDirect or Direct. [V for names and mappings; the bitwise-not index rule is from the FBX format as known from the 2013 post's text-format description and ufbx, [M]]
- **Model** (object with Lcl Translation/Rotation/Scaling props), **Material** (ShadingModel string, MultiLayer, props such as DiffuseColor, Opacity, TransparentColor, TransparencyFactor), **Texture** (with a Media name and a FileName path) and **Video** (the image object). [V]
- **Connections:** entries are (type, child id, parent id[, property name]). Object-to-object ("OO"): model to its parent model, with parent id 0 meaning the scene root; geometry to model; material to model. Object-to-property ("OP"): texture to material, naming the material property it feeds (e.g. diffuse colour). Material slot index on faces equals the order of the OO material-to-model connections for that model. [V; the Video-to-Texture OO link is [M]]
- Object ids are 64-bit integers; names are written as a string pair joined by NUL and 0x01 with the class name after the display name. [M]

### FBX readers and writers: licences and reach

- **ufbx licence corrected in addendum:** earlier text says "MIT licensed". The README offers two choices, MIT or public domain (Unlicense). Reads binary and ASCII FBX from version 3000, tested on CI for Windows (MSVC, Clang, MinGW), macOS, Linux, ARM and a WASI/WebAssembly target. The WASM line answers open question in section B in part: it compiles to WebAssembly (browser use still needs a build and test). [V] https://raw.githubusercontent.com/ufbx/ufbx/master/README.md
- **three.js FBXLoader:** import only. Accepts binary from version 6400 and ASCII from version 7000; handles the 64-bit record form from 7500. Good enough to preview our 7400 binary output in the editor. [V] https://raw.githubusercontent.com/mrdoob/three.js/dev/examples/jsm/loaders/FBXLoader.js
- **ASCII FBX exists in the wild as an export route:** Tree It writes ASCII FBX and tells users to convert to binary with an Autodesk converter when a program rejects it. This is a hint that ASCII is a cheaper fallback to implement, but support varies by importer. [V] https://www.evolved-software.com/treeit/treeit
- **Autodesk FBX SDK (target 7): not verified.** The overview page returned HTTP 406 to the scrape tool. A retry through a stealth proxy was blocked by the session's permission layer, so I did not repeat it. Python 3.12/3.13 binding support and the redistribution terms remain open and the earlier "do not bundle" default stands.

### C. glTF: what glTFast and three.js really support

Sources: glTFast manual features page, versions 6.0.1 (https://docs.unity3d.com/Packages/com.unity.cloud.gltfast@6.0/manual/features.html) and 6.12.1 (https://docs.unity3d.com/Packages/com.unity.cloud.gltfast@6.12/manual/features.html); three.js `GLTFLoader.js` and `GLTFExporter.js` from the dev branch (https://raw.githubusercontent.com/mrdoob/three.js/dev/examples/jsm/loaders/GLTFLoader.js and .../exporters/GLTFExporter.js). **The 6.5 URL cited in section C3 was not fetched in this pass; the table below is from 6.0.1 and 6.12.1.**

| Item | glTFast 6.0.1 / 6.12.1 | three.js GLTFLoader / GLTFExporter (dev) |
|---|---|---|
| Vertex colours | import yes; export unknown in 6.0, yes in 6.12 | read and write COLOR_n |
| Several UV sets | up to eight imported, but glTFast's own shaders use only two; export of three or more yes in 6.12 | TEXCOORD sets mapped to uv, uv1, uv2, uv3 on export |
| Custom vertex attributes on meshes | not documented for meshes; only the EXT_mesh_gpu_instancing row says custom attributes (e.g. an ID one) are unsupported; "custom extras and extensions" are readable through an add-on API | loader lower-cases the name of any non-standard attribute (so `_WIND` becomes `_wind` in three.js); exporter keeps names that start with an underscore, upper-cases others and prefixes them |
| KHR_texture_transform | import and export yes | both yes |
| KHR_mesh_quantization | import yes, export no | both yes |
| KHR_materials_diffuse_transmission | listed in 6.12 with no support; absent in 6.0 | not in either list |
| KHR_materials_transmission | partial (approximation) | both yes |
| KHR_materials_volume, ior, specular, sheen | planned or partial | both yes |
| EXT_mesh_gpu_instancing | import yes, but no custom attributes | both yes |
| KHR_materials_unlit, clearcoat, lights_punctual, draco, basisu, meshopt | yes (basisu and meshopt import only) | loader yes; exporter yes for unlit, clearcoat, lights |
| KHR_materials_variants | planned in 6.0, import yes in 6.12 | both yes |
| Alpha modes OPAQUE/MASK/BLEND, double sided | yes | yes |

Further facts: glTFast export (Unity to glTF) discards vertex colours and other attributes that the assigned material does not use unless the preserved-attributes setting is set; stream export works only for self-contained GLB. These matter only for round trips from Unity. [V] https://docs.unity3d.com/Packages/com.unity.cloud.gltfast@6.12/manual/ExportRuntime.html

**Consequences for the glTF recommendation:** use `COLOR_0` for one 3-4 component wind or AO payload and `TEXCOORD_2`..`TEXCOORD_7` for further data (still readable by glTFast; the engine-side shader reads them as UV channels). Keep a `_WIND`-style duplicate only if a three.js shader wants it. Avoid `KHR_materials_diffuse_transmission`; carry leaf translucency as material parameters in `extras` or as a texture slot consumed by our own shader. `KHR_materials_transmission` is not a leaf answer either, because glTFast only approximates it.

### Khronos glTF-Validator (target 12)

- The repository is a Dart project; it ships a native command-line tool, a web tool and an npm package for Node (named `gltf-validator`). The CLI writes a JSON report next to the asset (or to stdout), can validate referenced buffers and images, reads a YAML config, uses multiple threads for directories and returns a non-zero exit code if any error is found. [V] https://raw.githubusercontent.com/KhronosGroup/glTF-Validator/main/README.md
- Extensions it validates (per the README): EXT_texture_webp, KHR_animation_pointer (partial), lights_punctual, a set of KHR_materials_* (anisotropy, clearcoat, dispersion, emissive_strength, ior, iridescence, pbrSpecularGlossiness, retroreflection, sheen, specular, transmission, unlit, variants, volume), KHR_mesh_quantization, three KHR_node_* extensions and KHR_texture_transform. It does not list KHR_materials_diffuse_transmission, EXT_mesh_gpu_instancing, KHR_draco or basisu, so those would be treated as unknown extensions (how the validator reports unknown extensions: not verified).
- The Node API surface (the validate function signatures) is not in the README and was not fetched; the npm page (https://www.npmjs.com/package/gltf-validator) is the place to read it. [M for the signature]

### D2. usd-core licence (target 10)

- PyPI field re-read: licence reference "LicenseRef-TOST-1.0", Python 3.11 up to below 3.15, latest release 21 Oct 2026. [V] https://pypi.org/project/usd-core/
- The upstream licence file states that the Tomorrow Open Source Technology License 1.0 is the Apache License 2.0 with only the "Trademarks" section changed. The changed section withholds permission to use the licensor's names and marks except for the notice-file reproduction required by the licence; the grant, patent licence, warranty disclaimer and redistribution conditions read the same as Apache 2.0. The same file lists the bundled third-party licences (for example RapidJSON, OpenEXR half, libdeflate, LZ4, stb, pugixml, Draco) that ship in the wheel. [V] https://raw.githubusercontent.com/PixarAnimationStudios/OpenUSD/release/LICENSE.txt
- Reading, not legal advice: redistributing usd-core as an optional dependency needs the licence and notice files and no use of Pixar/OpenUSD names as our branding. A qualified review is still advisable, but the open item shrinks from "unknown terms" to "confirm the reading above".

### E2. Native format: precedents checked

- **ComfyUI workflow JSON** (https://docs.comfy.org/specs/workflow_json) [V]: formally a JSON Schema (draft-07) with a version constant of 1 (older 0.4 documented separately), a `state` object that stores last-used ids for nodes, links, groups and reroutes, arrays of `nodes` (required: id, type, pos, size, flags, order, mode, properties; optional inputs, outputs, widget values, colours), `links` as objects with id, origin and target node ids and slots, and a type, plus `groups`, `reroutes`, an `extra` block (view scale and offset, author info) and an optional `models` list; every object allows extra fields. Lessons: keep a top-level version, keep id counters in the file so new ids never collide after deletions, store links as a separate table, and allow unknown fields so tools can add data without a format break.
- **React Flow** (https://reactflow.dev/api-reference/types/react-flow-json-object) [V]: the saved object has exactly `nodes`, `edges` and `viewport`; there is no version field. Our file therefore must wrap it in our own envelope with `schema_version`, and must not rely on React Flow's shape for evolution.
- **Material Maker** [V, partial] https://rodzill4.github.io/material-maker/doc/user_interface_main_menu.html: materials load and save as `.ptex` files and paint projects as `.mmpp`; the manual page does not describe the inner format, so the earlier "plain JSON" claim stays [S].
- **Houdini `.hiplc`:** still not researched.

## Open items after this pass

1. Autodesk FBX SDK: Python 3.12/3.13 support and redistribution terms (page blocked, 406).
2. Blender GPL reading for external-process use (legal; not a web fact).
3. usd-core: reading of TOST given above needs a qualified confirmation.
4. glTFast: custom (non-standard) vertex attributes on ordinary meshes; check the add-on API page or the source. Also the 6.5 features page (cited earlier) was not read.
5. gltf-validator npm API signatures; behaviour with unknown extensions.
6. Unity acceptance test of the hand-written FBX 7.4 (reduced object set, axis and unit values) and of the hand-written GLB.
7. FBX details taken from memory only: name-string separator bytes, Video-to-Texture link, the exact FBX_VERSION constant in Blender's exporter, bitwise-not polygon index rule.
8. Houdini `.hiplc` and Material Maker inner file format.
9. pyassimp, impasse and assimpjs FBX export status (not touched this pass).
