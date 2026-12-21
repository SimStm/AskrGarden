---
type: Reference
title: Roadmap
description: Every planned item, by status folder. Priorities 1-9 are the implementation slices, in order.
tags: [roadmap, index]
---

# Roadmap

Rule: `knowledge/rules/roadmap.md`. Priorities 1–9 are the implementation slices of the first version, done in
order, one change bundle each. Items without priority are designed for later.

| Item | Status | Priority | Goal |
| --- | --- | --- | --- |
| [`core-graph-and-format`](done/core-graph-and-format/README.md) | done | 1 | Native file format, node registry and graph evaluator, with the CLI skeleton. |
| [`skeleton-generators`](done/skeleton-generators/README.md) | done | 2 | Skeleton data type and the first generators and modifiers. |
| [`mesh-and-glb`](done/mesh-and-glb/README.md) | done | 3 | Turn the skeleton into meshes and write GLB/glTF. |
| [`pbr-materials`](done/pbr-materials/README.md) | done | 4 | PBR material node, texture binding and the PBRGenerator hand-off. |
| [`web-editor`](done/web-editor/README.md) | done | 5 | Local server and the React Flow + three.js editor. |
| [`formats-obj-usd-fbx`](done/formats-obj-usd-fbx/README.md) | done | 6 | OBJ, USD and FBX export; glTF, OBJ and FBX import; `mesh_input` node. |
| [`engine-data-and-lods`](done/engine-data-and-lods/README.md) | done | 7 | Wind vertex data, LOD chain, crown normals and AO. |
| [`impostor-lod`](done/impostor-lod/README.md) | done | 8 | Billboard / hemi-octahedral impostor final LOD. |
| [`presets-and-docs`](done/presets-and-docs/README.md) | done | 9 | Sample trees, user guide and README screenshots. |
| [`mcp-server`](in-validation/mcp-server/README.md) | in-validation | — | MCP server on stdio (`askrgarden-cli mcp`): 27 tools, resources and prompts implemented; real-client check open. |
| [`desktop-app`](recheck-in-future/desktop-app/README.md) | recheck-in-future | — | `askrgarden` + `askrgarden-cli` with PyInstaller, released by a manual GitHub Actions workflow as a Windows installer, a macOS `.dmg` and zips: delivered, with `askrgarden-cli` on the PATH; signing, file association and non-Windows desktop checks left. |
| [`web-publication`](pending/web-publication/README.md) | pending | — | Public web version (design only). |
| [`impostor-other-formats`](in-validation/impostor-other-formats/README.md) | in-validation | — | Impostor card in FBX, OBJ and USDA exports: implemented; the FBX card joins the LOD Group in Unity 6000.6 (batch check), OBJ and USD not opened in a DCC yet. |
| [`vegetation-shader-research`](done/vegetation-shader-research/README.md) | done | — | Study of what the vegetation and impostor shaders need, with a first-version feature cut: `knowledge/research/vegetation-shaders.md`. |
| [`unity-impostor-shader`](in-validation/unity-impostor-shader/README.md) | in-validation | — | Unity impostor shader (URP HLSL; Shader Graph for URP and HDRP) with the importer: compiles and renders in batch checks, not yet used in a real scene. |
| [`unity-wind-shader`](in-validation/unity-wind-shader/README.md) | in-validation | — | Unity vegetation shader (URP HLSL; Shader Graph for URP and HDRP) with wind component: compiles and renders in batch checks; grass mode and motion check open. |
| [`unreal-materials`](in-validation/unreal-materials/README.md) | in-validation | — | Unreal 5 materials built by a Python script from Custom-node HLSL (wind, leaves, impostor): written, never run in Unreal. |
| [`godot-shaders`](in-validation/godot-shaders/README.md) | in-validation | — | Godot 4 shaders, wind node and import helper for wind, leaves and impostors: written, never run in Godot. |
| [`pbrgen-integration`](in-validation/pbrgen-integration/README.md) | in-validation | — | Make textures with PBrokkR (installed or from source) from the editor: implemented, run with the installed PBrokkR from the CLI; the dialog still to check in a browser. |
| [`lsystem-node`](done/lsystem-node/README.md) | done | — | L-system generator node: built as `lsystem` with built-in grammars and custom rules. |
| [`spm-import`](done/spm-import/README.md) | done | — | Open SpeedTree `.spm`/`.stt` files: converted into an editable graph from the CLI, editor and MCP. |
| [`growth-sim-node`](pending/growth-sim-node/README.md) | pending | — | Self-organizing growth node. |
| [`bone-export`](pending/bone-export/README.md) | pending | — | Optional skeleton (bones) export for skinned wind. |
| [`seasons`](pending/seasons/README.md) | pending | — | Season-ready leaves. |
| [`variants-batch`](pending/variants-batch/README.md) | pending | — | Size classes and variants in one export. |
| [`rt-and-shadow-proxies`](pending/rt-and-shadow-proxies/README.md) | pending | — | Ray-tracing and shadow proxy LODs. |
| [`unity-forest-rendering`](pending/unity-forest-rendering/README.md) | pending | — | Unity package: instanced forest renderer, distance LOD cross-fade in the shaders, grass fade and storm-proof leaf flutter, moved in from the first real scene. |
| [`assembly-export`](pending/assembly-export/README.md) | pending | — | Export a tree as a base mesh plus instanced twig/leaf-cluster parts. |
| [`photo-reference`](pending/photo-reference/README.md) | pending | — | Starting graph from tree photos: mark the tree, trace branches, fit crown/trunk/limbs (numpy only). |
| [`photo-depth-lift`](pending/photo-depth-lift/README.md) | pending | — | Optional CPU depth model (ONNX) that gives traced limbs their 3D direction. |
| [`stem-fork`](done/stem-fork/README.md) | done | — | A node that splits a stem into several co-dominant limbs (figs, oaks, acacias): built as `stem_fork`. |
| [`stem-hand-edit`](pending/stem-hand-edit/README.md) | pending | — | Reshape a branch by dragging it in the 3D preview (a modifier node that stores hand edits). |
| [`speedtree-spm-writeback`](done/speedtree-spm-writeback/README.md) | done | — | Write an edited tree back into a SpeedTree `.spm` file (patch the original or synthesize a new project); reopening in a licensed Modeler stays unverified. |
| [`speedtree-import-generators`](done/speedtree-import-generators/README.md) | done | — | Map SpeedTree Cap/Knot/Fin/Decal/Mesh detail generators on import; Zone/Vine/Stitch reported with reasons. |
