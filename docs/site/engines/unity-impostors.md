# Impostors and large forests in Unity

This page goes from the tree file to a forest in the scene: bake an impostor that can use mipmaps, import it, turn on mipmap streaming, check the result, and draw many trees at once. For what an impostor is, see [Impostors](../building/impostors).

You need AskrGarden 1.2.0 or newer and the Unity package 1.1.0 or newer. The GPU forest needs AskrGarden 1.4.0 and the Unity package 1.3.0.

## TL;DR

1. Update AskrGarden and the Unity package together.
2. In **Tree output → Impostor** use 8 or 16 **Views per side** and 256 **Pixels per view**, so the atlas can use mipmaps.
3. Export as **FBX** with **Include impostor**, copy the folder into `Assets/` and use the `_Tree` prefab.
4. Turn **Mipmap Streaming** on in the quality level of your build.
5. Add **GameObject > AskrGarden > Askr Forest** to draw thousands of trees.
6. Pick the anti-aliasing of the camera: MSAA is the sharpest, TAA and FXAA are cheaper.
7. Measure in a build. On a weak graphics card, shorten the shadows of the trees first.

::: info What was checked
URP on Unity 6000.0, 6000.6 and 6000.7, with Direct3D 12 on Windows and Vulkan on Linux (Steam Deck). The mipmap path in HDRP, Metal and mobile were not looked at.
:::

## 1. Update both sides {#update}

The margin is baked by the program and read by the Unity package, so update both.

1. Install the new AskrGarden.
2. **File > Install engine support…**, choose Unity and the project folder.
3. In the Package Manager, check the version of **AskrGarden for Unity**.

Keep a single copy of the package in the project. If you had copied the shaders into `Assets/`, remove or update that copy.

## 2. Set the impostor up {#configure}

In **Tree output → Impostor**, turn **Export the impostor** on and start with:

| Field | Start with | Why |
| --- | --- | --- |
| **Views per side** | 8 | 64 directions; 16 for trees the player looks at ([Sharper impostors](../building/impostors#quality)). 6 and 12 work, but without mipmaps |
| **Directions covered** | `hemi` | use `full` when the camera can look from below |
| **Pixels per view** | 256 | colour atlas of 2048 × 2048; 512 uses four times the memory |
| **Normal + depth size** | 0.5 | 1 only if close views need more detail |
| **LOD photographed** | 0 | the most detailed silhouette |

### When the atlas can use mipmaps {#eligible}

Each view gets an empty margin, so a smaller mip level does not mix neighbouring views. The margin is automatic and needs all of these:

- 8 or 16 views per side;
- pixels per view that are a power of two, 128 or more;
- normal + depth size of 0.5 or 1;
- an atlas side of at most 8192 pixels.

| Pixels per view | Margin on each side | Last safe mip |
| --- | --- | --- |
| 128 | 4 px | 2 |
| 256 | 8 px | 3 |
| 512 | 16 px | 4 |

Any other setting still exports, with no margin and no mipmaps, as before.

## 3. Export and check {#export}

In the export dialog choose **FBX** with **Include impostor**, or run:

```sh
askrgarden-cli export mangrove.askrgarden -f fbx -o out/mangrove --impostor
```

Open `mangrove_export.json` and look at the `impostor` object. With the values above:

```json
"grid": 8, "frame_px": 256, "normal_px": 128, "padding_px": 8, "max_mip": 3
```

- `padding_px` missing: an older AskrGarden made the export.
- `padding_px` is 0: one of the conditions above is not met.

Do not edit the numbers by hand. An atlas baked without the margin shows pieces of other views when mipmaps are on.

## 4. Import in Unity {#import}

1. Copy the whole export folder into `Assets/`: model, json and every texture.
2. Wait for the automatic setup, or right click the model > **AskrGarden > Set Up Tree**.
3. Use the `_Tree` prefab. Its last LOD is the impostor.

The package sets the textures like this:

| Texture | Colour space | Mipmaps | Filter | Detail |
| --- | --- | --- | --- | --- |
| `_Impostor_BaseColor` | sRGB | yes, streamed | Trilinear | keeps alpha coverage at the material's cutoff |
| `_Impostor_NormalDepth` | linear | yes, streamed | Trilinear | no alpha coverage: the alpha is depth |
| `_Impostor_Strips` | linear | no | Point | geometry limits; must never be filtered |

In the impostor material, **Safe Atlas Mip** must equal the export's `max_mip`. 0 is the old behaviour, without mipmaps.

::: warning After changing the cutoff or the size
Run **Set Up Tree** again after changing **Alpha Cutoff**. A smaller **Max Size** in the importer, for all platforms or only one, shrinks the margin too.
:::

### Softer crowns far away {#crown}

Far away a leaf is smaller than a pixel, and lighting each one alone gives hard light and dark speckles. **Soft Crown Shading**, in the impostor material, lights part of the crown as one round shape. It costs no extra texture read.

- 0 lights every leaf alone, as older versions did.
- 0.3 is the default.
- Above 0.5 the trunk and branches get too bright.

Only the hand-written URP shader has it. To keep the old look, set it to 0 on your materials.

### Trees you already have {#migrate}

Old exports keep working as they were. To get the mipmaps, export the tree again with the new program, replace the whole folder and run **Set Up Tree**. If your own component keeps references to the old materials or meshes, update them.

## 5. Turn mipmap streaming on {#streaming}

1. **Edit > Project Settings > Quality**, choose the quality level your build uses.
2. Turn **Mipmap Streaming** on and set the **Memory Budget**.
3. Compare the same camera path with streaming off and on, in a build.

A full mipmap chain takes about one third more memory than the base level alone. Streaming saves memory only when the small levels are enough, so the gain depends on the scene. In our MangroveMarina test the difference was only 3 to 4 MiB of about 880 MiB (1080p) and 1260 MiB (4K).

Unity does not know the distance of trees drawn by indirect calls. If the atlases look blurred near the camera, turn **Mip Streaming** off on the two atlases, or set `requestedMipmapLevel` from your code. Read `loadedMipmapLevel` to see what is in memory.

## 6. Check the look and the shadows {#validate}

1. Force the last LOD and look at the tree from 15, 25, 50, 100 and 200 m. Turn around it. Look for fringes against a bright sky and holes against a dark background.
2. Go back to automatic LODs and adjust the change so you do not notice it. **LOD Bias** and field of view also move it.
3. Use a low sun and a light ground. Cross each LOD and compare the crown with its shadow.
4. If shadows always stop at the same distance, look at **Shadow Distance** and the cascades in the URP asset.

## 7. Draw a large forest {#forest}

A LOD Group per tree is fine for some hundreds of trees. For thousands, let **Askr Forest** draw them: one call draws up to 1023 trees, and the levels dissolve into each other instead of popping.

1. **GameObject > AskrGarden > Askr Forest**. The component finds the Terrains with painted trees.
2. In **Groups**, add the parent objects that hold trees made with the `_Tree` prefabs.
3. Set the distances:

   | Field | What goes there |
   | --- | --- |
   | **Lod Distances** | where LOD0, LOD1 and LOD2 end, in metres; beyond the last one the impostor draws |
   | **Reference Size** | the height of the tree those distances are for; smaller models switch closer |
   | **Cross Fade Band** | the part of each distance where two levels dissolve into each other; 0.2 is a good value |
   | **Shadow Distance** | the same value as in your URP asset |

The trees stay ordinary trees. Paint, place, move and delete them as usual, and click one in the Scene view to select it. Turn the component off and they draw by themselves again.

In URP with the hand-written shaders the graphics card picks the level of each tree. With the Shader Graph shaders, or in HDRP, the component uses plain instancing and the picture is the same; the Inspector says which one is in use and why.

To see the levels, open **Debug** in the Inspector: **Debug View** paints each tree in the colour of its level, the gizmos draw the distances in the Scene view, and below them are the count per level and a map.

![The same forest, and its levels in the debug view: green, yellow and orange meshes, blue impostors, pale where two levels dissolve](/images/unity/forest-levels.png)

::: tip Thin leaves that shimmer
With temporal anti-aliasing (TAA), set **Base Blend Factor** to 0.95 on the camera. At 0.90, the default, thin foliage shimmers.
:::

### From code, without tree objects {#gpu-forest}

`AskrGpuForest` (URP) keeps the positions on the GPU. A compute shader chooses, for each camera, the trees in view, the near mesh or the impostor, and the shadow casters. The CPU only sends the commands.

1. Create one empty GameObject per species and region, and add **Askr Gpu Forest**.
2. Fill it in:

   | Field | What goes there |
   | --- | --- |
   | **Culling** | `AskrForest.compute`, from the package's `Shaders` folder |
   | **View** | the main camera |
   | **Reflection** | the planar reflection camera, or empty |
   | **Near Mesh** / **Near Materials** | a mesh LOD and its materials, in submesh order |
   | **Impostor Mesh** / **Impostor Material** | `_ImpostorCard` and the impostor material |
   | **Details** | up to two closer meshes (LOD0, then LOD1), each with its materials and distance |
   | **Mesh Distance** | where the mesh gives way to the impostor, in metres |
   | **Cross Fade Band** | the part of each distance where two levels dissolve into each other; 0 switches at once |
   | **Draw Distance** | where trees stop being drawn |
   | **Shadow Distance** | how far trees cast shadows, even outside the view |
   | **Radius From Root** | covers the tallest tree, wind included |

3. Send the positions once. XYZ is the world position, W the scale, and **Turns** the rotation around the trunk in degrees. Without turns every tree shows the same side and the forest looks repeated:

```csharp
using UnityEngine;
using AskrGarden;

public class PlantForest : MonoBehaviour
{
    public AskrGpuForest forest;

    void Start()
    {
        if (!AskrGpuForest.Supported) return; // keep your normal renderers here
        var trees = new Vector4[900];
        for (int i = 0; i < trees.Length; i++)
            trees[i] = new Vector4((i % 30 - 15) * 6f, 0f, i / 30 * 6f, 1f);
        var turns = new float[trees.Length];
        for (int i = 0; i < turns.Length; i++) turns[i] = Random.Range(0f, 360f);
        forest.trees = trees;
        forest.turns = turns;
        forest.Rebuild();
    }
}
```

4. Turn off the old renderers of the same trees, or they are drawn twice.
5. Call `Rebuild()` after changing positions, meshes, materials or cameras. Never call it every frame.

### Limits {#gpu-limits}

- Upright, static trees with uniform scale.
- Up to three meshes and the impostor.
- The mesh distances are multiplied by each tree's scale: small trees change sooner.
- No occlusion test: a tree behind a hill is still drawn.
- Only the hand-written URP shaders. Shader Graph materials do not work with it.
- One million positions take 20 MB, plus 12 MB per camera, and 4 MB more for each closer mesh. That is capacity, not a frame rate promise.

## 8. Choose the anti-aliasing {#anti-aliasing}

| Camera | Edges of leaves | Good to know |
| --- | --- | --- |
| **MSAA** | soft: a leaf covers part of a pixel | sharp in motion; the dearest in a dense wood; no depth priming |
| **TAA** (or STP) | soft: the package draws the edge in some frames and TAA blends them | set **Base Blend Factor** to 0.95; fast motion can look softer |
| **FXAA**, **SMAA** | hard, then smoothed in the finished picture | cheapest; far leaves shimmer more; a sharper impostor helps |

- In the vegetation material, **Soft Leaf Edges** turns the first two on; **Set Up Tree** does it for you. The impostor always has them.
- **URP turns TAA off without a message** when MSAA is on in the URP asset, when **Post Processing** is off on the camera or in the Universal Renderer, with dynamic resolution or with stacked cameras. Set **Anti Aliasing (MSAA)** to **Disabled** in the URP asset.
- Without MSAA, set **Depth Priming Mode** to **Forced** in the Universal Renderer: leaves hidden by other leaves are no longer lit. It helps **Askr Forest** in a dense wood; with one LOD Group per tree it can cost more than it saves, so measure it.
- **On a handheld or a weak graphics card, shorten the tree shadows first.** With 40,000 trees on a Steam Deck, tree shadows to 150 m took almost half of the frame; **Shadow Distance** at 50 m gave most of that back, a lower render scale much less.

## 9. Measure the cost {#measure}

Measure in a build, with the same camera path, resolution and quality. Change one thing at a time and repeat each case at least three times. If the results of two cases overlap, the difference is noise.

Record frames per second, CPU time, GPU time and the memory of the process. Keep the window visible: a hidden window may not render at all.

## Troubleshooting

| What you see | Why | Fix |
| --- | --- | --- |
| Pieces of another view at the edges | A mip level mixes neighbouring views | Set **Safe Atlas Mip** to `max_mip`, and check the **Max Size** of the importer |
| The crown thins out or vanishes far away | The mipmaps were made for another cutoff | Check **Alpha Cutoff**, then run **Set Up Tree** again |
| Large, rough leaves near the camera | The forest draws a far mesh too close | Fill in **Details** with LOD0 and LOD1, or raise their distances |
| Large, rough leaves or thin crowns at middle distance | The last mesh looks emptier than the impostor, which is baked from LOD0 | Lower **Mesh Distance**: the impostor is cheaper too |
| Thinner look after replacing a renderer with a crossfade | A fade of 20% starts showing the next level earlier | Use about 90% of its distances |
| Hard light and dark speckles far away | Each leaf is lit alone, smaller than a pixel | Set **Soft Crown Shading** to 0.3 |
| Every tree looks the same | They all have the same turn | Send **Turns** |
| Blurred impostor near the camera | Streaming keeps a small mip level | Look at `loadedMipmapLevel` and the streaming budget |
| Shimmer far away | `max_mip` is 0 | Check the [conditions for mipmaps](#eligible) |
| No shadows far away | A shadow distance is too short | Raise **Shadow Distance** in the URP asset and in the forest |
| Nothing drawn by the GPU forest | A field is empty, or the machine or the material does not support it | Check **Culling**, **View**, `Supported`, the layer in the camera's mask, and use the hand-written shaders |
| Darker or doubled trees | The old renderers are still on | Turn them off |
| A tree disappears at the edge of the screen | Its radius is too small | Raise **Radius From Root** |

## Related

- [Unity package](unity-package.md)
- [Impostors](../building/impostors.md)
- [LODs and wind data](../building/lods-and-wind.md)
- [Several trees and leaf instances](../export/variants.md)
