# Impostors and large forests in Unity

This page goes from the tree file to a forest in the scene: bake an impostor that can use mipmaps, import it, turn on
mipmap streaming, check the result, and draw many trees from the GPU. For what an impostor is, see
[Impostors](../building/impostors).

You need AskrGarden 1.2.0 or newer and the Unity package 1.1.0 or newer. The GPU forest needs AskrGarden 1.4.0 and the
Unity package 1.3.0.

::: info What was checked
Unity 6000.6, URP 17.6, Direct3D 12 on Windows. The mipmap path in HDRP, other graphics APIs and mobile were not
looked at.
:::

## 1. Update both sides {#update}

The margin is baked by the program and read by the Unity package, so update both.

1. Install the new AskrGarden.
2. **File > Install engine support…**, choose Unity and the project folder.
3. In the Package Manager, check the version of **AskrGarden for Unity**.

Keep a single copy of the package in the project. If you had copied the shaders into `Assets/`, remove or update that
copy.

## 2. Set the impostor up {#configure}

In **Tree output → Impostor**, turn **Export the impostor** on and start with:

| Field | Start with | Why |
| --- | --- | --- |
| **Views per side** | 8 | 64 directions. 6 and 12 work, but without mipmaps |
| **Directions covered** | `hemi` | use `full` when the camera can look from below |
| **Pixels per view** | 256 | colour atlas of 2048 × 2048; 512 uses four times the memory |
| **Normal + depth size** | 0.5 | 1 only if close views need more detail |
| **LOD photographed** | 0 | the most detailed silhouette |

### When the atlas can use mipmaps {#eligible}

Each view gets an empty margin, so a smaller mip level does not mix neighbouring views. The margin is automatic and
needs all of these:

- 8 views per side;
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
askrgarden-cli export mangrove.treegen.json -f fbx -o out/mangrove --impostor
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

In the impostor material, **Safe Atlas Mip** must equal the export's `max_mip`. 0 is the old behaviour, without
mipmaps.

::: warning After changing the cutoff or the size
Run **Set Up Tree** again after changing **Alpha Cutoff**. A smaller **Max Size** in the importer, for all platforms or
only one, shrinks the margin too.
:::

### Softer crowns far away {#crown}

Far away a leaf is smaller than a pixel, and lighting each one alone gives hard light and dark speckles. **Soft Crown
Shading**, in the impostor material, lights part of the crown as one round shape. It costs no extra texture read.

- 0 lights every leaf alone, as older versions did.
- 0.3 is the default.
- Above 0.5 the trunk and branches get too bright.

Only the hand-written URP shader has it. To keep the old look, set it to 0 on your materials.

### Trees you already have {#migrate}

Old exports keep working as they were. To get the mipmaps, export the tree again with the new program, replace the
whole folder and run **Set Up Tree**. If your own component keeps references to the old materials or meshes, update
them.

## 5. Turn mipmap streaming on {#streaming}

1. **Edit > Project Settings > Quality**, choose the quality level your build uses.
2. Turn **Mipmap Streaming** on and set the **Memory Budget**.
3. Compare the same camera path with streaming off and on, in a build.

A full mipmap chain takes about one third more memory than the base level alone. Streaming saves memory only when the
small levels are enough, so the gain depends on the scene. In our MangroveMarina test the difference was only 3 to
4 MiB of about 880 MiB (1080p) and 1260 MiB (4K).

Unity does not know the distance of trees drawn by indirect calls. If the atlases look blurred near the camera, turn
**Mip Streaming** off on the two atlases, or set `requestedMipmapLevel` from your code. Read `loadedMipmapLevel` to see
what is in memory.

## 6. Check the look and the shadows {#validate}

1. Force the last LOD and look at the tree from 15, 25, 50, 100 and 200 m. Turn around it. Look for fringes against a
   bright sky and holes against a dark background.
2. Go back to automatic LODs and adjust the change so you do not notice it. **LOD Bias** and field of view also move it.
3. Use a low sun and a light ground. Cross each LOD and compare the crown with its shadow.
4. If shadows always stop at the same distance, look at **Shadow Distance** and the cascades in the URP asset.

## 7. Draw a large forest from the GPU {#gpu-forest}

`AskrGpuForest` (URP) keeps the positions on the GPU. A compute shader chooses, for each camera, the trees in view,
the near mesh or the impostor, and the shadow casters. The CPU only sends the commands.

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
   | **Draw Distance** | where trees stop being drawn |
   | **Shadow Distance** | how far trees cast shadows, even outside the view |
   | **Radius From Root** | covers the tallest tree, wind included |

3. Send the positions once. XYZ is the world position, W the scale, and **Turns** the rotation around the trunk in
   degrees. Without turns every tree shows the same side and the forest looks repeated:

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
- Up to three meshes and the impostor, with a direct change: no crossfade.
- The mesh distances are multiplied by each tree's scale: small trees change sooner.
- No occlusion test: a tree behind a hill is still drawn.
- Only the hand-written URP shaders. Shader Graph materials do not work with it.
- One million positions take 20 MB, plus 12 MB per camera, and 4 MB more for each closer mesh. That is capacity, not a frame rate promise.

## 8. Measure the cost {#measure}

Measure in a build, with the same camera path, resolution and quality. Change one thing at a time and repeat each
case at least three times. If the results of two cases overlap, the difference is noise.

Record frames per second, CPU time, GPU time and the memory of the process. Keep the window visible: a hidden window
may not render at all.

## Problems and fixes {#troubleshooting}

| What you see | What to check |
| --- | --- |
| Pieces of another view at the edges | **Safe Atlas Mip** against `max_mip`; the importer's **Max Size** |
| The crown thins out or vanishes far away | **Alpha Cutoff**, then **Set Up Tree** again |
| Large, rough leaves near the camera | fill in **Details** with LOD0 and LOD1, or raise their distances |
| Large, rough leaves or thin crowns at middle distance | lower **Mesh Distance**: past some point the impostor, baked from LOD0, looks fuller than the last mesh, and it is cheaper |
| Thinner look after replacing a renderer with a crossfade | use about 90% of its distances: a fade of 20% starts showing the next level earlier |
| Hard light and dark speckles far away | **Soft Crown Shading** at 0.3 |
| Every tree looks the same | send **Turns** |
| Blurred impostor near the camera | `loadedMipmapLevel` and the streaming budget |
| Shimmer far away | `max_mip` is 0: check the conditions in step 2 |
| No shadows far away | URP **Shadow Distance**, cascades and the forest's **Shadow Distance** |
| Nothing drawn by the GPU forest | **Culling** and **View** filled in, `Supported`, layer in the camera's mask, hand-written shaders |
| Darker or doubled trees | the old renderers are still on |
| A tree disappears at the edge of the screen | raise **Radius From Root** |
