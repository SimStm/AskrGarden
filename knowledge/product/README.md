---
type: Reference
title: Product knowledge
description: Durable docs on how TreeGenerator works.
tags: [product, index]
---

# Product knowledge

| File | Topic |
| --- | --- |
| [`architecture.md`](./architecture.md) | headless core, graph → skeleton → mesh → output, front ends, invariants |
| [`file-format.md`](./file-format.md) | `.askrgarden`, versioning, migrations, JSON Schema, `.treegenz` bundle |
| [`node-catalog.md`](./node-catalog.md) | value types, varying params (curves), every node family |
| [`textures-and-materials.md`](./textures-and-materials.md) | PBR slots, colour spaces, normal conventions, bark/leaf UVs, PBRGenerator |
| [`export-and-import.md`](./export-and-import.md) | glTF, FBX route, OBJ, USD, import |
| [`spm-import.md`](./spm-import.md) | open SpeedTree Modeler `.spm`/`.stt` files: materials, textures, embedded card meshes, generator mapping, approximations |
| [`spm-export.md`](./spm-export.md) | write `.spm` files: patch the original project or synthesize a new one, from CLI, server, editor and MCP |
| [`export-options.md`](./export-options.md) | texture atlas export (one material, UVs remapped), vegetation cards for grass and foliage |
| [`variants.md`](./variants.md) | several trees of one project in one export: size classes, seeds, weights for a scatter tool |
| [`leaf-instances.md`](./leaf-instances.md) | GLB, glTF and USD with each leaf shape once and the places it is drawn at |
| [`engine-data.md`](./engine-data.md) | wind vertex layout, LOD chain, Unity |
| [`hand-editing.md`](./hand-editing.md) | change, hide and draw single branches; how edits are named and stored |
| [`leaf-cutouts.md`](./leaf-cutouts.md) | the mesh of a leaf card drawn over its picture |
| [`seasons.md`](./seasons.md) | spring to winter: leaf colours, pictures and fallen leaves |
| [`collision-pruning.md`](./collision-pruning.md) | leave out leaves and branches that grew into each other |
| [`bones.md`](./bones.md) | optional skeleton for physics and animation |
| [`impostors.md`](./impostors.md) | octahedral impostor bake, atlases, strip card, shaders |
| [`mcp-server.md`](./mcp-server.md) | MCP server for AI agents: start, folders it may touch, tools, client config |
| [`engine-packages.md`](./engine-packages.md) | install the Unity package, Godot addon and Unreal scripts from the editor's File menu, the CLI or MCP, or save them as a zip |
| [`unity-shaders.md`](./unity-shaders.md) | Unity package: URP shaders, Shader Graph versions for URP and HDRP, AskrWind component, importer, checks |
| [`godot-shaders.md`](./godot-shaders.md) | Godot 4 addon: vegetation and impostor shaders, wind node, import helper (not yet run in Godot) |
| [`unreal-materials.md`](./unreal-materials.md) | Unreal 5 materials built by a Python script from Custom-node HLSL (not yet run in Unreal) |
| [`pbrokkr-integration.md`](./pbrokkr-integration.md) | make textures with PBrokkR from the editor: how it is found and run, routes, limits |
| [`forge-apps.md`](./forge-apps.md) | the Forge app contract (`manifest`, `call`), the registry entry, finding other Forge apps |
| [`web-editor.md`](./web-editor.md) | editor layout, stack, server routes |
| [`species-library.md`](./species-library.md) | 41 species presets, archetypes, library files, texture binding, LOD tuning |
| [`desktop-release.md`](./desktop-release.md) | the `askrgarden` and `askrgarden-cli` programs (PyInstaller), window presence, the GitHub Actions release |
| [`feedback.md`](./feedback.md) | Help > Leave your feedback: the dialog, the relay to the author's API, errors, privacy |
