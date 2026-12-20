# AskrGarden for Unity

Shaders and import tools for trees exported by [AskrGarden](../../README.md) (`treegen`): wind from the exported
vertex data, two-sided leaves, and the octahedral impostor as the last LOD.

- Package name: `com.askrgarden.unity`. Unity 6 (6000.0) or newer.
- Render pipelines: **URP** (hand-written HLSL shaders and Shader Graph versions) and **HDRP** (the Shader Graph
  versions). The Built-in pipeline is not supported.
- Checked on Unity 6000.6 with URP 17.6: every pass compiles, and an FBX export imports, gets its LOD Group and
  renders. The HDRP target of the graphs compiles (HDRP 17.6, every pass, no messages) but has not been looked at in
  an HDRP scene yet.

## Install

For Git installation and updates see [versioned packages](../INSTALL.md).
In Package Manager choose **Install package from git URL** and paste:

```text
https://github.com/SimStm/AskrGarden.git?path=/engine/unity
```

For a local installation pick one:

1. **From AskrGarden**: in the editor, `File > Install engine support…`, choose Unity and your project folder. From
   the command line: `askrgarden-cli engine-package unity D:\MyGame`. The package lands in `Packages/com.askrgarden.unity`.
2. **As a zip**: `askrgarden-cli engine-package unity D:\somewhere --zip` (or the same dialog with "Save as zip"), then
   unzip it into your project's `Packages` folder.
3. **From disk**: Package Manager > `+` > *Install package from disk…* and pick `engine/unity/package.json` of an
   AskrGarden checkout.

## Use

1. Export a tree with the impostor: `askrgarden-cli export oak.treegen.json -f fbx -o out/oak --impostor` (or the export
   dialog with **Include impostor**).
2. Copy the whole export folder into `Assets/`: the model, `oak_export.json` and every texture.
3. The package sets the tree up when it is imported (turn that off in `Tools > AskrGarden > Set Up Trees When They
   Are Imported`; run it by hand with right click > `AskrGarden > Set Up Tree`). You get, next to the model:
   - `oak_Materials/`: one material per tree material, with textures bound and a packed `*_ORM.png`;
   - `oak_ImpostorCard.asset`: the card mesh with bounds that never cull it;
   - `oak_Tree.prefab`: the LOD Group, with the screen sizes of the export and the impostor as the last LOD.
4. Drop `oak_Tree.prefab` in the scene. Add `GameObject > AskrGarden > Wind` once per scene to drive the wind of
   every tree (direction, strength, gusts, fade distance; it can follow a Wind Zone).

## What is in the package

| Path | What |
| --- | --- |
| `Shaders/AskrVegetation.shader` | "AskrGarden/Vegetation" (URP): bark and leaves, alpha clip or alpha to coverage, normal and ORM maps, crown occlusion, translucency, colour variation per tree, three-layer wind, motion vectors. |
| `Shaders/AskrImpostor.shader` | "AskrGarden/Impostor" (URP): 3-frame blend with parallax, the card cut to the silhouette in up to 8 strips, shadows that face the light, three quality levels. |
| `Shaders/Graph/Vegetation.shadergraph`, `Impostor.shadergraph` | "AskrGarden/Graph/…": the same maths as Shader Graphs with URP Lit and HDRP Lit targets. |
| `Shaders/AskrWind.hlsl`, `AskrImpostor.hlsl` | The maths, shared by the shaders and the graphs. |
| `Shaders/AskrVegetationGraph.hlsl`, `AskrImpostorGraph.hlsl` | The Custom Function entry points the graphs call. |
| `Runtime/AskrWind.cs` | The scene wind component. |
| `Editor/AskrTreeSetup.cs` | The importer described above. |

## HLSL or Shader Graph?

| | Hand-written (URP) | Shader Graph (URP, HDRP) |
| --- | --- | --- |
| Pipelines | URP | URP and HDRP |
| Light through leaves (translucency) | yes | no (the Lit target has no such input) |
| Alpha to coverage | yes | no |
| Impostor quality levels | shader keywords (cheaper variants) | one variant, branches on a value |
| Simpler impostor in depth and shadow passes | yes | no (same cost in every pass) |
| Easy to change the look | edit HLSL | add nodes between the function and the master stack |

URP projects get the hand-written shaders unless `Tools > AskrGarden > Use The Shader Graph Shaders` is ticked. HDRP
projects always get the graphs. Run **Set Up Tree** again after changing the choice. Both versions use the same
material property names, so values survive the switch.

In a URP-only project Unity shows the graphs' HDRP target as unavailable; that is expected and harmless.

## Notes

- Keep **mesh compression off** and **Read/Write** as you like on the tree models: the wind reads the pivots from
  UV1 and UV2 and the weights from the vertex colour, and compression quantises them.
- FBX is the best checked route. GLB needs a glTF importer package (glTFast); it builds no LOD Group, the importer of
  this package does.
- The impostor material's **Strips Drawn** trades overdraw for vertices (8, 4, 2 or 1 strips).
- The graphs are generated: `scripts/unity/graphgen` in the AskrGarden repository writes them with Shader Graph's
  own data model. Edit them freely in your project; to change the shipped ones, change the generator.
