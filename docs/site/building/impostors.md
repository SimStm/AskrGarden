# Impostors

An **impostor** is a small card that shows pictures of the tree taken from many directions. As the camera moves, the card shows the pictures taken closest to the camera's direction. Far away, a few triangles and one texture replace thousands of triangles. AskrGarden bakes an **octahedral** impostor as the last LOD of the same export.

## TL;DR

1. Turn **Export the impostor** on in the **Tree output** node, or **Include impostor** in the export dialog.
2. Pick an **Impostor quality**: **Standard** for most trees, **High** for those the player looks at.
3. Look at the result with **Impostor**, the last button of the LOD row in the preview.
4. Export. The impostor is the last LOD, a card and three textures.
5. Use the shader of your engine: a plain viewer shows only one view of the tree.

![The mesh (left) and its impostor (right) in the editor](/images/impostor.png)

## How the bake works {#bake}

1. **Views.** The tree is rendered from directions on a grid folded over a half sphere (**hemi**, the default: trees are rarely seen from below) or a full sphere. An 8 × 8 grid gives 64 views.
2. **Atlases.** Each view is one cell of two textures:
   - `<name>_Impostor_BaseColor.png`: colour (sRGB) and coverage in alpha;
   - `<name>_Impostor_NormalDepth.png`: object-space normal in RGB and depth in alpha (half the colour size by default);
   - `<name>_Impostor_Strips.png`: data for engine shaders, one line per view and one texel per strip: the left and right edge of the tree in that strip (R, G) and the radius of its silhouette (B). It must be read with a point filter, no mip maps and no compression (the engine packages set this).
3. **Card.** A card sized to the tree, cut into horizontal **strips** (8 strips = 16 triangles) that follow the outline, so fewer transparent pixels are drawn. The card always keeps all its strips, so an engine shader can re-cut them for each view. Its UV0 points into the first atlas cell, with v moved slightly towards the inside of each strip: from UV0 alone a shader knows which strip edge a vertex belongs to, since UV0 is the one attribute every format and importer keeps.
4. **Metadata** in the export manifest: grid, frame size, the sphere around the tree, the pivot, the strip edges of every view and the suggested switch size.

![Colour atlas: 8 × 8 views of the broadleaf_textured sample](/images/export/Impostor_BaseColor.png)

![Normal (RGB) atlas of the same bake](/images/export/Impostor_NormalDepth.png)

The graphics card draws the views: about a second for an 8 × 8 grid, plus a few seconds to open the card the first time. Without a compatible card the processor draws them, in about 10 to 25 s at 256 px per view ([Graphics card](#card)).

## Graphics card {#card}

Impostors are drawn by the graphics card by default; everything else runs on the processor. If the card is missing or stops, the processor draws that impostor, a window says why, and the option is turned off and saved. Turn it on again in **Preferences → General → Draw impostors with the graphics card**.

![The window shown when there is no compatible graphics card](/images/editor/gpu-notice.png)

- A few edge pixels change from one card to another. For the same files on every computer, set `TREEGEN_GPU=0`.
- From source, the card needs `pip install -r requirements-gpu.txt`. The installers already carry it.

## Settings {#settings}

In **Tree output → Impostor**:

| Field | Key | Default | What it does |
| --- | --- | --- | --- |
| **Export the impostor** | `enabled` | off | adds the impostor as the last LOD of every export |
| **Views per side** | `grid` | 8 | 6 (mobile), 8, 12 or 16; more views = smoother change as the camera moves, and leaves that break less. 16 is the sharpest choice, 12 has no smaller copies for far away |
| **Directions covered** | `layout` | `hemi` | `hemi` (upper half) or `full` (whole sphere) |
| **Pixels per view** | `frame_px` | 256 | 128 to 1024; the atlas is grid × this size |
| **Normal + depth size** | `normal_scale` | 0.5 | 0.25, 0.5 or 1: size of the normal/depth atlas relative to the colour one |
| **Card strips** | `strips` | 8 | 8, 4, 2 or 1 strips on the card |
| **LOD photographed** | `source_lod` | 0 | which LOD is photographed |
| **Mask atlas** | `extra_maps` | off | also writes a mask atlas (AO, roughness, translucency) |

The labels above are those of the Properties panel; each field has its own explanation there.

Step by step in Unity, with mipmaps, streaming and shadows: [Impostors and large forests in Unity](../engines/unity-impostors).

## Sharper impostors {#quality}

**Impostor quality**, in the export dialog, sets the views and their size for that export and leaves the project as it is. On the command line: `--impostor-quality high`.

| Quality | Views × pixels | Atlas | Memory on the graphics card | For |
| --- | --- | --- | --- | --- |
| **Light** | 8 × 8 of 128 px | 1024 px | about 2 MB | phones, trees that are always far away |
| **Standard** | 8 × 8 of 256 px | 2048 px | about 7 MB | most trees |
| **High** | 16 × 16 of 256 px | 4096 px | about 27 MB | the trees of a scene that the player looks at |
| **Max** | 16 × 16 of 512 px | 8192 px | about 107 MB | a few hero trees seen in 4K |

- **More views beat bigger views.** Between two views the shader mixes three pictures of the tree, and leaves that do not line up break. With 16 views per side the pictures are closer to each other. At the same memory, 16 × 256 comes closer to the tree than 8 × 512, in the leaves and in the outline.
- The memory is per kind of tree, not per tree in the scene.
- Leaves that look like blocks up close almost always mean 128 px per view: for a tree of 20 m, one pixel of the picture is 16 cm. Export again; the sharpness is made in the bake and no setting in the engine brings it back.

## When the impostor is exported {#when}

Only when one of these is true:

- **Export the impostor** is on in the Tree output node;
- **Include impostor** is on in the export dialog;
- `--impostor` or `--impostor-quality` on the command line.

**Include impostor** off (or `--no-textures`, or a cards-only export) leaves it out even when the node has it on. The export warns you when the impostor was left out only because the node has it off.

## What each format gets {#formats}

| Format | Atlases | Card |
| --- | --- | --- |
| GLB / glTF | yes | `<name>_LOD<n>_Impostor` |
| FBX | yes | model `<name>_LOD<n>`, so Unity puts it in the LOD Group as the last level |
| OBJ | yes | `<name>_LOD<n>_Impostor.obj` |
| USD | yes | `<name>_LOD<n>_Impostor.usda` |

The card in FBX has been checked in Unity (it imports as the last LOD and renders with the Unity package). The card in OBJ and USD is **not checked** in an engine yet (roadmap `impostor-other-formats`, in validation). With `--fbx-via blender` the FBX gets the atlases but no card.

::: warning A plain viewer shows only one view
A GLB opened in any viewer shows the card with view 0 through a normal material. The blending of views needs an engine shader: the [Unity package](../engines/unity-package) has one, and Unreal and Godot versions are written but not yet run ([Engine shaders](../engines/shaders)).
:::

## In the preview {#preview}

Pick **Impostor**, the last button of a preview's LOD row. The editor bakes it (the status bar says *Baking impostor…*) and draws it with a shader that does what an engine shader would: it blends the 3 nearest views, adds one parallax step from the depth and lights the result from the baked normals.

| Toggle | What it shows |
| --- | --- |
| **Blend 3 views** | off = the nearest view only, which shows the popping between views |
| **Parallax** | the depth-based shift of each view |
| **Show views** | tints each pixel by the view that won |
| **Side by side** | the mesh and the impostor next to each other |
| **Debug** | the debug panels below |

### Bake cache {#cache}

A bake is kept on disk (`<library>/.cache/impostors/`, the newest 24). After you edit the tree, the old impostor stays on screen and **Bake impostor again** lights up; click it when you want a new bake. **Impostor up to date** means nothing needs baking. The preview can bake and show the impostor even when **Export the impostor** is off.

### Debug panels {#debug}

**Debug** adds five small panels that follow the camera live, computed with the same maths as the shader from the baked atlases (nothing is baked again). It also draws the card of the nearest view as a cyan wireframe in the 3D view.

![The impostor preview with Debug on: the debug panels at the bottom](/images/editor/impostor-debug.png)

| Panel | Shows |
| --- | --- |
| dome | the impostor's views in 3D, the camera (yellow) and the three views around it |
| atlas | the atlas cells in use, with the weight of each; the yellow dot is the camera |
| frame | the nearest view, the angle to it and the parallax shift of each point (arrows) |
| overlap | the blended views over each other: white where all cover the point, colour where only one does |
| card | the card's strips: how much of the view it takes and how much of that is tree |

## Limits {#limits}

- An impostor does not sway: the wind should fade out before the switch to it.
- The lighting in the preview is fitted to look like the mesh preview, without shadows, so it reads a little flatter.

## Troubleshooting

| What you see | Why | Fix |
| --- | --- | --- |
| The impostor is missing from the export | The node has it off, or the export has no textures | Turn on **Include impostor** and **Include textures** |
| Leaves look like blocks up close | 128 px per view is about 16 cm of a 20 m tree per pixel | Export again with a higher **Impostor quality** |
| Leaves break when the camera turns | There are few views, so the pictures it mixes are far apart | Use 16 views per side: **High** or **Max** |
| The tree always shows the same side | The program has no impostor shader | Install the package of your engine |
| A window says there is no compatible graphics card | The processor drew the impostor instead | Nothing is lost. To try again: **Preferences → General → Draw impostors with the graphics card** |

## Related

- [Impostors and large forests in Unity](../engines/unity-impostors.md)
- [The export dialog](../export/dialog.md)
- [LODs and wind](lods-and-wind.md)
- [A distant forest with impostors](../tutorials/2-far-forest.md)
