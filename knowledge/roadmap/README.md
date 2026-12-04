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
| [`mcp-server`](pending/mcp-server/README.md) | pending | — | MCP server so AI agents can build trees (design only for now). |
| [`desktop-app`](pending/desktop-app/README.md) | pending | — | Installable app for Windows, macOS and Linux with PyInstaller: one package with the editor app and the `treegen` CLI. |
| [`web-publication`](pending/web-publication/README.md) | pending | — | Public web version (design only). |
| [`impostor-other-formats`](pending/impostor-other-formats/README.md) | pending | — | Impostor card in FBX, OBJ and USDA exports (GLB has it). |
| [`vegetation-shader-research`](pending/vegetation-shader-research/README.md) | pending | — | Study what the vegetation and impostor shaders need, with a first-version feature cut (comes before the shader items). |
| [`unity-impostor-shader`](pending/unity-impostor-shader/README.md) | pending | — | Unity URP impostor shader (HLSL and Shader Graph) with an import helper and a strip / distance quality control. |
| [`unity-wind-shader`](pending/unity-wind-shader/README.md) | pending | — | Unity URP vegetation shader (HLSL and Shader Graph) for trees, bushes and grass: wind, leaves, fine tuning. |
| [`unreal-materials`](pending/unreal-materials/README.md) | pending | — | Reference Unreal materials for wind, leaves and impostors, with an import guide. |
| [`godot-shaders`](pending/godot-shaders/README.md) | pending | — | Reference Godot 4 shaders and import script for wind, leaves and impostors. |
| [`pbrgen-integration`](pending/pbrgen-integration/README.md) | pending | — | Call PBRGenerator from the editor. |
| [`lsystem-node`](pending/lsystem-node/README.md) | pending | — | L-system generator node. |
| [`growth-sim-node`](pending/growth-sim-node/README.md) | pending | — | Self-organizing growth node. |
| [`bone-export`](pending/bone-export/README.md) | pending | — | Optional skeleton (bones) export for skinned wind. |
| [`seasons`](pending/seasons/README.md) | pending | — | Season-ready leaves. |
| [`variants-batch`](pending/variants-batch/README.md) | pending | — | Size classes and variants in one export. |
| [`rt-and-shadow-proxies`](pending/rt-and-shadow-proxies/README.md) | pending | — | Ray-tracing and shadow proxy LODs. |
| [`assembly-export`](pending/assembly-export/README.md) | pending | — | Export a tree as a base mesh plus instanced twig/leaf-cluster parts. |
| [`photo-reference`](pending/photo-reference/README.md) | pending | — | Starting graph from tree photos: mark the tree, trace branches, fit crown/trunk/limbs (numpy only). |
| [`photo-depth-lift`](pending/photo-depth-lift/README.md) | pending | — | Optional CPU depth model (ONNX) that gives traced limbs their 3D direction. |
| [`stem-fork`](pending/stem-fork/README.md) | pending | — | A node that splits a stem into several co-dominant limbs (figs, oaks, acacias). |
| [`stem-hand-edit`](pending/stem-hand-edit/README.md) | pending | — | Reshape a branch by dragging it in the 3D preview (a modifier node that stores hand edits). |
