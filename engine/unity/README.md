# AskrGarden for Unity

Shaders and import tools for trees exported by [AskrGarden](../../README.md) (`treegen`): wind from the exported
vertex data, two-sided leaves, and the octahedral impostor as the last LOD.

- Package name: `br.dev.sims.askrgarden.forest`. Unity 6 (6000.0) or newer.
- Render pipelines: **URP** (hand-written HLSL shaders and Shader Graph versions) and **HDRP** (the Shader Graph
  versions). The Built-in pipeline is not supported.
- Checked with URP on Unity 6000.0, 6000.6 and 6000.7, on Direct3D 12 and Vulkan: every pass compiles, and an FBX export imports, gets its LOD Group and
  renders. The trees are used in a real scene and were looked at in built games with URP 17.6 and HDRP 17.6 (the graphs),
  on Windows with Direct3D 12.

[Step-by-step impostor guide / Guia de impostores](IMPOSTORS.md)

## Install

For Git installation and updates see [versioned packages](../INSTALL.md).
In Package Manager choose **Install package from git URL** and paste:

```text
https://github.com/SimStm/AskrGarden.git?path=/engine/unity
```

For a local installation pick one:

1. **From AskrGarden**: in the editor, `File > Install engine support…`, choose Unity and your project folder. From
   the command line: `askrgarden-cli engine-package unity D:\MyGame`. The package lands in `Packages/br.dev.sims.askrgarden.forest`.
2. **As a zip**: `askrgarden-cli engine-package unity D:\somewhere --zip` (or the same dialog with "Save as zip"), then
   unzip it into your project's `Packages` folder.
3. **From disk**: Package Manager > `+` > *Install package from disk…* and pick `engine/unity/package.json` of an
   AskrGarden checkout.

## Use

1. Export a tree with the impostor: `askrgarden-cli export oak.askrgarden -f fbx -o out/oak --impostor` (or the export
   dialog with **Include impostor**).
2. Copy the whole export folder into `Assets/`: the model, `oak_export.json` and every texture.
3. The package sets the tree up when it is imported (turn that off in `Tools > AskrGarden > Set Up Trees When They
   Are Imported`; run it by hand with right click > `AskrGarden > Set Up Tree`). You get, next to the model:
   - `oak_Materials/`: one material per tree material, with textures bound and a packed `*_ORM.png`;
   - `oak_ImpostorCard.asset`: the card mesh with bounds that never cull it;
   - `oak_Tree.prefab`: the LOD Group, with the screen sizes of the export and the impostor as the last LOD.
4. Drop `oak_Tree.prefab` in the scene. Add `GameObject > AskrGarden > Wind` once per scene to drive the wind of
   every tree (direction, strength, gusts, fade distance; it can follow a Wind Zone).
5. For a forest (thousands of trees, on Terrains or as objects) add `GameObject > AskrGarden > Askr Forest`: see
   [Many trees](#many-trees-askr-forest).

## What is in the package

| Path | What |
| --- | --- |
| `Shaders/AskrVegetation.shader` | "AskrGarden/Vegetation" (URP): bark and leaves, alpha clip or alpha to coverage, normal and ORM maps, crown occlusion, translucency, colour variation per tree, three-layer wind, motion vectors. |
| `Shaders/AskrImpostor.shader` | "AskrGarden/Impostor" (URP): 3-frame blend with parallax, the card cut to the silhouette in up to 8 strips, shadows that face the light, three quality levels. |
| `Shaders/Graph/Vegetation.shadergraph`, `Impostor.shadergraph` | "AskrGarden/Graph/…": the same maths as Shader Graphs with URP Lit and HDRP Lit targets. |
| `Shaders/AskrLeafLight.hlsl`, `AskrLeafNormal.hlsl` | How a leaf answers to light: shine, light through it, its back. |
| `Shaders/AskrWind.hlsl`, `AskrImpostor.hlsl` | The maths, shared by the shaders and the graphs. |
| `Shaders/AskrVegetationGraph.hlsl`, `AskrImpostorGraph.hlsl` | The Custom Function entry points the graphs call. |
| `Shaders/AskrPipeline.hlsl` | URP keywords that changed their name after Unity 6.0. |
| `Shaders/AskrFade.hlsl` | The dissolve between two levels by distance, and of grass at its draw distance. |
| `Runtime/AskrWind.cs` | The scene wind component. |
| `Runtime/AskrForest.cs` | Draws the trees of Terrains and parent objects in bulk, with levels that dissolve into each other. |
| `Runtime/AskrGpuForest.cs`, `Shaders/AskrForest.compute` | One tree model drawn from the graphics card, with positions from code. |
| `Editor/AskrTreeSetup.cs` | The importer described above. |
| `Editor/AskrBoneSetup.cs`, `Runtime/AskrBones.cs` | For a tree exported with bones: `Assets > AskrGarden > Make Physics And Sway Prefabs` gives a tree of rigid bodies (push it, fell it) and one with a looping sway. |

## HLSL or Shader Graph?

| | Hand-written (URP) | Shader Graph (URP, HDRP) |
| --- | --- | --- |
| Pipelines | URP | URP and HDRP |
| Light through leaves (translucency) | yes | no (the Lit target has no such input) |
| Shine of leaves (no grey, mirrored sky) | follows the leaf, share set by **Surroundings Mirrored By Leaves** | normal turned to the viewer, less smoothness |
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

## Many trees: Askr Forest

A LOD Group per tree is fine for some hundreds of trees. For thousands, add **GameObject > AskrGarden > Askr Forest**:

1. Fill **Terrains** with the Terrains whose painted trees it should draw, and **Groups** with parent objects that hold trees
   (prefabs made by this package). A new component finds the painted Terrains by itself.
2. Set **LOD Distances**: where LOD0, LOD1 and LOD2 end, in metres, for a tree of **Reference Size**. Beyond the last one the
   impostor draws. **Cross Fade Band** is the part of each distance where two levels dissolve into each other.
3. Set **Shadow Distance** to the value of your URP asset.

The trees stay ordinary trees: paint, place, move and delete them as usual, and click one in the Scene view to select it.
Turn the component off and they draw by themselves again. In URP with the hand-written shaders the graphics card picks the
levels; with the Shader Graph shaders or HDRP it uses plain instancing, with the same trees on screen. The **Debug** section paints
the trees by level, counts them and draws a map.

With temporal anti-aliasing (TAA), set the camera's **Base Blend Factor** to 0.95: thin leaves shimmer at 0.90. For grass and
small plants, put the distance where the Terrain or LOD Group stops drawing them in **Dissolve Before This Distance** of their
material.

In a dense wood most of the time goes to near leaves drawn over each other. With Askr Forest and no MSAA, set **Depth Priming Mode** to
**Forced** in the Universal Renderer. Which anti-aliasing to use: [Anti-aliasing](../../docs/site/engines/unity-impostors.md).

## GPU forest from code (URP, optional)

1. Install the package and [export the tree and its impostor](IMPOSTORS.md). Use the supplied hand-written AskrGarden/Vegetation and AskrGarden/Impostor shaders. Shader Graph materials do not read the indirect buffers.
2. Create one empty GameObject per species and spatial cell. Add AskrGpuForest. Assign AskrForest.compute, a camera in View and optionally a second camera in Reflection. Use cameras whose transforms and projection are ready by LateUpdate.
3. Assign a near mesh with its bark and leaf materials in submesh order, then the generated ImpostorCard mesh and impostor material. Both must use the same root and units. Set Radius From Root large enough for the tallest branch including wind. Optionally add LOD0 and LOD1 to Details, each with its materials and distance. Set Mesh Distance, Draw Distance and Shadow Distance in metres.
4. Supply world positions with positive uniform scale in W. This sample creates 900 placements once. Do not create a GameObject per tree.

~~~csharp
if (AskrGarden.AskrGpuForest.Supported)
{
    var positions = new Vector4[900];
    for (int i = 0; i < positions.Length; i++)
        positions[i] = new Vector4((i % 30 - 15) * 6, 0, i / 30 * 6, 1);
    forest.trees = positions;
    forest.turns = System.Array.ConvertAll(positions, p => Random.Range(0f, 360f)); // degrees around the trunk
    forest.Rebuild();
}
~~~

5. Verify the camera and layer mask. Disable the old renderers only for the instances now drawn by the component. Keep the existing prefab path on unsupported hardware. Set Cross Fade Band above 0 for levels that dissolve into each other. Rebuild after replacing meshes, materials, bounds, placements or adding a reflection camera. LateUpdate calls Submit automatically.
6. Check the Frame Debugger for indirect draws. The main camera uses a separate shadow-only impostor list, including off-screen casters. The reflection view has independent visibility and no extra casters. Use the Profiler to compare identical camera paths, shadow distances and resolution. Do not read counters back every frame.

Static upright roots only. Up to three meshes and the impostor, no occlusion test, no per-tree light probes. Each view scans the stand once on the GPU. A million placements use 20 MB for GPU positions and turns plus 12 MB per configured view for index capacity (4 MB more per closer mesh), excluding CPU data, meshes, materials, textures and driver allocations. The same atlas can be shared across cells. This is a capacity example, not a frame-rate target.

### Floresta na GPU — configuração rápida

Crie um objeto por espécie e região. Adicione AskrGpuForest, arraste o compute shader AskrForest, a câmera principal e, se necessário, a câmera de reflexo. Use os shaders HLSL do pacote em URP. Informe a malha próxima, os materiais na ordem dos submeshes, a malha ImpostorCard e seu material. Preencha trees com XYZ em coordenadas de mundo e W como escala positiva, e turns com a rotação em graus de cada árvore. Se quiser, coloque LOD0 e LOD1 em Details. Execute Rebuild uma vez após a carga ou mudança dos dados. O exemplo acima cria 900 árvores.

Use Radius From Root para cobrir a árvore inteira com vento. Mesh Distance controla a troca direta de malha para impostor. Draw Distance limita a distância visível. Shadow Distance limita as sombras por impostor, inclusive de árvores fora da tela. A câmera de reflexo tem seleção própria. Para validar, compare a mesma rota no player e confira as chamadas indiretas no Frame Debugger. Mantenha o sistema anterior em dispositivos sem suporte. Não duplique a vegetação nos dois sistemas.
