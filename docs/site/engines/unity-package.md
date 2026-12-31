# Unity package

The package `br.dev.sims.askrgarden.forest` (in `engine/unity/`) sets exported trees up in Unity: shaders that read the wind data and draw the impostor, a scene wind component, and an importer that builds materials, the LOD Group and a prefab.

- **Unity 6** (6000.0) or newer.
- **URP**: hand-written shaders and Shader Graph versions. **HDRP**: the Shader Graph versions. The Built-in pipeline is not supported.

## TL;DR

1. In AskrGarden, open **File > Install engine support…**, choose Unity and your project folder.
2. Export the tree as **FBX** with **Include impostor** on.
3. Copy the whole export folder into `Assets/`. The package sets the tree up by itself.
4. Drop the `_Tree` prefab in the scene.
5. Add **GameObject > AskrGarden > Wind** once per scene.
6. For thousands of trees, add **GameObject > AskrGarden > Askr Forest**.

::: info What was checked
Checked by automated runs with URP on Unity 6000.0, 6000.6 and 6000.7, on Direct3D 12 and Vulkan: every pass of every shader compiles, and an FBX export imports, gets its LOD Group and renders. Since 1.6.0 the package is also in use in a real scene, a valley with a town and its forests: the trees were looked at in built games with URP 17.6 (hand-written shaders) and HDRP 17.6 (Shader Graph versions), on Windows with Direct3D 12. Not checked yet: the GLB route and the wind motion by eye.
:::

![Unity, hand-written URP shaders: the mesh LOD 0 (left) and the impostor at close range (right)](/images/unity/mesh-vs-impostor-urp.png)

## Install {#install}

Pick one:

1. **From GitHub.** Install [Git](https://git-scm.com/downloads) and restart Unity. In **Window > Package Manager**, choose **+ > Install package from git URL…** and paste:

   ```text
   https://github.com/SimStm/AskrGarden.git?path=/engine/unity
   ```

   To stay on one version, add its tag at the end, such as `#v1.8.0`.
2. **From AskrGarden.** In the editor: **File > Install engine support…**, choose Unity and your project folder (the folder with `Assets` and `Packages`). From the command line:

   ```sh
   askrgarden-cli engine-package unity D:/Projects/MyGame
   ```

   The package lands in `Packages/br.dev.sims.askrgarden.forest`, where Unity finds it the next time the project gets focus. Installing again replaces the old version cleanly.
3. **As a zip.** `askrgarden-cli engine-package unity D:/somewhere --zip` (or **Save as a zip file instead** in the same dialog) writes `AskrGarden-Unity-<version>.zip`. Unzip it into the project's `Packages` folder.
4. **From disk.** In Unity: **Window > Package Manager**, **+ > Install package from disk…**, and pick `engine/unity/package.json` of your AskrGarden folder.

Up to 1.7.0 the package was called `com.askrgarden.unity`. **From AskrGarden** removes the old one by itself. In the other ways, remove it first: Unity does not accept both. Your scenes keep working.

An AI agent can do the same with the MCP tool [`install_engine_package`](../mcp/tools#install_engine_package).

## Set up a tree {#setup}

1. Export the tree with its impostor:

   ```sh
   askrgarden-cli export oak.askrgarden -f fbx -o out/oak --impostor
   ```

   or, in the export dialog, **FBX** with **Include impostor**.
2. Copy the whole export folder into `Assets/`: the model, `oak_export.json` and every texture.
3. The package sets the tree up when it is imported. Next to the model you get:

   | File | What |
   | --- | --- |
   | `oak_Materials/` | one material per tree material, textures bound, and a packed `*_ORM.png` (occlusion, roughness, metallic) |
   | `oak_ImpostorCard.asset` | the impostor card, with bounds that keep it from being culled when the shader moves it |
   | `oak_Tree.prefab` | the LOD Group, with the screen sizes of the export and the impostor as the last level |

4. Drop `oak_Tree.prefab` in the scene.
5. Add the wind once per scene: **GameObject > AskrGarden > Wind**. It drives every AskrGarden tree: direction, strength, gusts and fade distance. It can also copy a Unity **Wind Zone**. Without it, each material uses its own default strength.
6. For a forest, thousands of trees, add **GameObject > AskrGarden > Askr Forest**: see [Many trees](./unity-impostors#forest).

To run the setup by hand: right click the model, the json or a folder > **AskrGarden > Set Up Tree**, or **Tools > AskrGarden > Set Up Every Tree In The Project**. Turn the automatic setup off with **Tools > AskrGarden > Set Up Trees When They Are Imported**.

## What is in the package {#contents}

| Part | What |
| --- | --- |
| `AskrGarden/Vegetation` (URP) | bark and leaves: alpha clip or alpha to coverage, normal and ORM maps, crown occlusion, light through leaves, colour variation per tree, three-layer wind, motion vectors |
| `AskrGarden/Impostor` (URP) | the 3 nearest views blended with parallax, the card cut to the silhouette in up to 8 strips, shadows that face the light, three quality levels |
| `AskrGarden/Graph/Vegetation`, `AskrGarden/Graph/Impostor` | the same maths as Shader Graphs, with URP Lit and HDRP Lit targets |
| **Askr Wind** component | the scene wind |
| **Askr Forest** component | draws the trees of Terrains and parent objects in bulk, with levels that dissolve into each other ([many trees](./unity-impostors#forest)) |
| importer | the setup described above |

## Wind from your own system {#external-wind}

When another system already owns the wind, such as a weather system, set **Source** of the **Askr Wind** component to **External**. The component then only sends the leaf flutter and distance fade values, and your script sends direction, strength and gusts with the static method `AskrWind.Publish`, every frame the wind changes:

```csharp
using AskrGarden;
using UnityEngine;

public class MyWind : MonoBehaviour
{
    void LateUpdate()
    {
        // direction the wind blows towards (world), strength 0..1, gust size (m), gust speed (m/s),
        // gust amount 0..1, distance where the motion starts to fade and where it is gone (m)
        AskrWind.Publish(transform.forward, 0.4f, 40f, 6f, 0.5f, 60f, 120f);
    }
}
```

## Hand-written shaders or Shader Graph? {#hlsl-or-graph}

| | Hand-written (URP) | Shader Graph (URP, HDRP) |
| --- | --- | --- |
| Pipelines | URP | URP and HDRP |
| Light through leaves (translucency) | yes | no (the Lit target has no such input) |
| Shine of leaves (no grey, mirrored sky) | follows the leaf, share set by **Surroundings Mirrored By Leaves** | normal turned to the viewer, less smoothness |
| Alpha to coverage | yes | no |
| Impostor quality levels | shader keywords (cheaper variants) | one variant, branches on a value |
| Simpler impostor in depth and shadow passes | yes | no (same cost in every pass) |
| Easy to change the look | edit HLSL | add nodes between the function and the master stack |

URP projects get the hand-written shaders unless **Tools > AskrGarden > Use The Shader Graph Shaders** is ticked. HDRP projects always get the graphs. Run **Set Up Tree** again after changing the choice. Both versions use the same material property names, so values survive the switch. In a URP-only project Unity shows the graphs' HDRP target as unavailable: that is expected and harmless.

![Unity, Shader Graph versions: the mesh LOD 0 (left) and the impostor at close range (right)](/images/unity/mesh-vs-impostor-graph.png)

Close to the camera the impostor looks softer than the mesh: it is meant for the last LOD, seen from afar.

## Things to know {#notes}

- Keep **mesh compression off** on the tree models: the wind reads the pivots from UV1 and UV2 and the weights from the vertex colour, and compression quantises them.
- **FBX** is the checked route. GLB needs glTFast and builds no LOD Group by itself; the package's importer builds it.
- The impostor material's **Strips Drawn** trades overdraw for vertices (8, 4, 2 or 1 strips).
- **Impostor too bright or too dark?** After 1.6.1 the crown shades itself and shines like the leaves. If you had tinted an impostor material to correct it, set its **Tint** back to white. **Shade Between Leaves** and **Shade Of The Crown On Itself** adjust the rest.
- **Grass and small plants:** put the distance where the Terrain or LOD Group stops drawing them in **Dissolve Before This Distance** of their material: they go away dot by dot instead of all at once.
- The wind values and their defaults are the same as in the other engines ([wind values](./shaders#wind-globals)).

## Troubleshooting

| What you see | Why | Fix |
| --- | --- | --- |
| No `_Tree` prefab appears | The json or the textures did not come along, or the automatic setup is off | Copy the whole folder, then right click the model > **AskrGarden > Set Up Tree** |
| Branches fly off in the wind | **Mesh Compression** changed the pivots stored in the UVs | Turn it off in the model importer |
| The trees are pink | The project uses the Built-in pipeline, or the materials belong to the other pipeline | Use URP or HDRP and run **Set Up Tree** again |
| The impostor is brighter or darker than the tree | Its **Tint** was changed for an older version | Set **Tint** back to white |
| Grass vanishes all at once | The Terrain stops drawing it at its distance | Put that distance in **Dissolve Before This Distance** of the material |

## Related

- [Impostors and large forests in Unity](unity-impostors.md)
- [Unity: import routes](unity.md)
- [Engine shaders](shaders.md)
- [The export dialog](../export/dialog.md)
