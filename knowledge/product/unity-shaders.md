---
type: Concept
title: Unity package (shaders, wind component, importer)
description: What ships in engine/unity (br.dev.sims.askrgarden.forest) - vegetation and impostor shaders for URP, Shader Graph versions for URP and HDRP, the AskrWind component, the AskrForest component that draws many trees, and the importer that builds materials and the LOD Group - with its contracts and what was checked.
tags: [product, unity, shader, wind, impostors, engine, urp, hdrp, shader-graph, forest, instancing]
---

# Unity package (shaders, wind component, importer)

Source: `engine/unity/` (package `br.dev.sims.askrgarden.forest`; user guide: `engine/unity/README.md`). The wind
and impostor formulas are shared by the three engines. Data it reads: `engine-data.md` (wind layout `treegen_wind_v1`), `impostors.md` (atlases, strips texture, card UV),
`export-and-import.md` (`<name>_export.json`). Install: `engine-packages.md`.

**Status: in validation.** Checked from the command line on Unity 6000.6.10f1 with URP and HDRP 17.6 on Direct3D 12, and on Unity
6000.0.85f2 and 6000.7.1f1 with URP on Vulkan (below): every pass compiles and the trees, impostors and forests are drawn and
measured. Builds of 40 000 trees ran on a Steam Deck with both. The trees are also used in a real scene.

## What ships

| File | Role |
| --- | --- |
| `Shaders/AskrVegetation.shader` + `AskrVegetationPasses.hlsl` | "AskrGarden/Vegetation", URP. Passes: ForwardLit, ShadowCaster, DepthOnly, DepthNormals, MotionVectors. |
| `Shaders/AskrImpostor.shader` + `AskrImpostorPasses.hlsl` | "AskrGarden/Impostor", URP. Passes: ForwardLit, ShadowCaster, DepthOnly, DepthNormals. |
| `Shaders/AskrWind.hlsl` | Wind maths: `AskrSceneWind`, `AskrApplyWind` (flutter, branch bend about the pivot, main sway, distance fade). No pipeline include. |
| `Shaders/AskrLeafLight.hlsl` | How a leaf answers to light in URP (see "Leaves"): the counterpart of `UniversalFragmentPBR` for leaves and the impostor. |
| `Shaders/AskrLeafNormal.hlsl` | The normals of a two-sided leaf, shared with the graphs. No pipeline include. |
| `Shaders/AskrImpostor.hlsl` | Impostor maths: grid encode/decode, 3-frame blend, frame sampling with one parallax step, strip cut of the card. No pipeline include. |
| `Shaders/AskrFade.hlsl` | The dissolve between two levels by distance, for trees without a renderer of their own, and the dissolve of grass at its draw distance. No pipeline include. |
| `Shaders/AskrPipeline.hlsl` | Keywords of the URP lit pass that have another name in Unity 6.0 than in 6.1 and newer (fog, Forward+). |
| `Shaders/Graph/Vegetation.shadergraph`, `Impostor.shadergraph` | "AskrGarden/Graph/Vegetation" and "…/Impostor": URP Lit and HDRP Lit targets in one graph. |
| `Shaders/AskrVegetationGraph.hlsl`, `AskrImpostorGraph.hlsl` | Custom Function entry points of the graphs. |
| `Runtime/AskrWind.cs` | Scene wind component. |
| `Runtime/AskrForest.cs` (+ `.Gpu.cs`, `.Debug.cs`), `Editor/AskrForestEditor.cs`, `AskrForestPicker.cs`, `AskrForestMap.cs` | Draws the trees of Terrains and of parent objects in bulk (see "Forests"), its Inspector, picking in the Scene view and the map of the levels. |
| `Runtime/AskrGpuForest.cs`, `Shaders/AskrForest.compute`, `AskrForest.hlsl` | One tree model drawn from the graphics card. AskrForest makes one per model; it can also be used alone, with positions from code. |
| `Editor/AskrTreeSetup.cs`, `AskrJson.cs` | Importer and its JSON reader. |

The hand-written shaders keep the SRP Batcher (one `UnityPerMaterial` block, the same in every pass; wind values are
globals) and compile with `DOTS_INSTANCING_ON` for the GPU Resident Drawer. Shared pass code lives in the
`*Passes.hlsl` files because a ShaderLab `HLSLINCLUDE` block is pasted before a pass's own `#define`s.

## Contracts

- **Axis sign.** Unity's importers mirror X when they bring a right-handed file in. Data that is not a position or
  normal is not mirrored, so the materials carry `_AxisSign = (-1, 1, 1)`: the shaders multiply the exported pivots
  (UV1, UV2) and the impostor's tree-space values by it. Checked by render for FBX.
- **Wind globals** (set by `AskrWind` with `Shader.SetGlobalVector`): `_AskrWindDirection` (xyz direction the wind
  blows to, w strength 0–1), `_AskrWindGust` (x size m, y speed m/s, z amount, w = 1 when a component is active),
  `_AskrWindFade` (x start, y end, m), `_AskrWindFlutter` (x knee, y frequency scale; knee 0 = off: the flutter
  amplitude is divided by `1 + strength / knee`, so a storm trembles the leaf cards instead of tearing them). `Source =
  External` lets another system (for example Arcade Weather Physics) own the wind and call the static
  `AskrWind.Publish(direction, strength, gustSize, gustSpeed, gustAmount, fadeStart, fadeEnd)`. With no component the material's own defaults are used (`_WindDefaultStrength`,
  `_WindFadeStart`, `_WindFadeEnd`). A Unity `WindZone` is not passed to custom shaders by the engine; the component
  can copy one (source **Wind Zone**).
- **Leaf flutter is a hinge.** The base of a leaf stays on its twig and the leaf turns about it: the flutter weight of the
  vertex (0.5 at the base, 1 at the tip, at most 0.35 on wood) goes through `saturate(2 * weight - 1)`. Until 1.6.1 the
  whole card shifted along its normal, and a strong wind tore the leaves off. Same formula in Godot, Unreal and the preview.
- **Distance fade** (`AskrFade.hlsl`), set per draw through a `MaterialPropertyBlock` and never saved: `_AskrFade` (x..y the
  level appears, z..w it goes, metres for a tree of scale 1; w = 0 off) and `_AskrFadeColor` (debug colour). The global
  `_AskrFadeFrame` moves the dots each frame, only for a camera with TAA. It is a plain uniform, not a keyword: no extra
  variants. LOD Group cross-fade (`LOD_FADE_CROSSFADE`) keeps working next to it.
- **Vegetation material properties** (same names in the shader and the graph): `_BaseMap`, `_BaseColor`, `_Cutoff`,
  `_NormalMap` + `_BumpMap` + `_BumpScale`, `_OrmMapOn` + `_OrmMap` (R occlusion, G roughness, B metallic),
  `_Smoothness` (with a map: roughness = map × (1 − `_Smoothness`), as glTF's factor), `_Metallic`, `_OcclusionStrength`,
  `_VertexOcclusion`, `_LeafReflection`, `_HueVariation`, `_Wind`, `_SwayAmp`,
  `_SwayFreq`, `_BranchAmp`, `_BranchFreq`, `_FlutterAmp`, `_FlutterFreq`, `_TreeHeight`, `_AxisSign`; `_AlphaClip`
  and `_Cull` (in the graph these two come from URP's "Allow Material Override"), `_FadeOut` (metres, 0 = off: the plant
  dissolves over the last fifth before that distance; for grass and small plants, see "Forests"). Shader only: `_Translucency`,
  `_TranslucencyColor`, `_AlphaToMask` (soft leaf edges on cameras with MSAA or TAA; the importer turns it on for leaves),
  `_TranslucencyMapOn` + `_TranslucencyMap` (a coloured map is the colour that comes
  out; a grey one is the amount, and the leaf's own colour × `_TranslucencyColor` comes out).
- **Impostor material properties**: `_BaseMap`, `_NormalDepthMap`, `_StripsMap`, `_BaseColor`, `_Cutoff`,
  `_Smoothness`, `_SunShade` (what the shadows between the leaves take from the sun), `_CrownShadow` (how fast the crown
  dims the sun as it goes through it), `_CrownRadius` (half width of the crown; 0 = half the capture radius; the importer
  sets it), `_AtlasSharpness` (how much sharper than usual the smaller copies are read, 0.7), `_AskrQuality` (0 high, 1 medium, 2 low), `_Strips` (8, 4, 2, 1), `_StripMargin`, and the bake data
  `_Centre`, `_Radius`, `_Grid`, `_FramePx`, `_Hemi`, `_MeshStrips`, `_AxisSign`. Shader only: `_Translucency`,
  `_TranslucencyColor`, `_LeafReflection`.
- **Textures.** Impostor atlases: clamp, no mip maps on the strips texture (point filter, uncompressed); the
  importer sets this. The strips texture is sampled in the vertex stage.

## Leaves

A Lit surface makes grey leaves. What the shaders do instead, and why:

- **The shine follows the leaf, the diffuse light follows the crown.** Leaf normals are bent towards the outside of the
  crown, so many point away from the viewer. URP's reflection term reads that as "seen edge-on" and mirrors the sky at
  full strength (`(1 - N·V)^4 = 1`, times smoothness). The reflection and the highlight use the flat side of the leaf
  that the viewer sees (from the derivatives of the position) plus the relief of the normal map.
- **The back of a leaf** mirrors the normal about the leaf instead of negating it: a crown normal keeps pointing out of
  the crown, so the backs of sunlit leaves are lit and not dark.
- **`_LeafReflection` (0.25)**: the share of the mirrored surroundings that arrives, times the occlusion; the leaves
  around it hide the rest. The web preview has used the same value. The importer sets 1 for bark.
- **Metallic is 0** on leaves, whatever the map says.
- **Light through the leaf** follows the leaf's own colour × `_TranslucencyColor` (a yellower green). A leaf transmits
  about as much visible light as it reflects, so the library's translucency 0.35 counts as 0.875 of the diffuse
  colour. Its shadow is looked up 0.25 m towards the sun, or the leaf would shade its own far side.
- Applies to every light, not only the sun. "Leaf" = cut out (`_AlphaClip`) or `_Translucency` above 0, so materials
  made by an older version of the package get it without being set up again.
- Good values: roughness 0.35 (waxy) to 0.8 (hairy), 0.6 for most; metallic 0; normal strength 1; translucency 0.35
  for broad leaves, less for needles and thick evergreen leaves. Sources: Bousquet et al. 2005, *Leaf BRDF measurements
  and model for specular and diffuse components differentiation* (roughness 0.08 to 0.5, refractive index 1.2 to 1.7), as
  used by Habel, Kusternig and Wimmer 2007, *Physically Based Real-Time Translucency for Leaves*.
- The graphs feed a Lit master stack, which has one normal and no such share: their normal is mirrored the same way and
  turned until it no longer faces away from the viewer, and the smoothness is scaled by √`_LeafReflection`.

## Soft edges of leaves

A cut-out draws a pixel or not, so leaves get stairs. How the shaders soften them depends on what the camera offers:

- **MSAA**: alpha to coverage, with the alpha sharpened to one pixel (`AlphaClip` of URP, which needs `_ALPHATEST_ON` defined).
- **Without MSAA the lit pass returns alpha 1** (`IsAlphaToMaskAvailable`). Direct3D 12 ignores alpha to coverage on a target with one
  sample, Vulkan does not: it thinned the leaves to a chequered pattern.
- **TAA and STP**: `AskrSoftEdge` (`AskrFade.hlsl`) draws a pixel that a leaf covers by a third in a third of the frames; the blend
  makes it soft. `AskrTemporal` tells the shaders per camera whether the frames are blended (`_AskrFadeFrame`), and asks every
  condition under which URP drops TAA without a word: MSAA in the asset, no post-processing on the camera, a renderer without
  *Post Processing* data, dynamic resolution, stacked cameras.
- **A fully covered pixel is drawn in every frame.** All leaves share the same dots, so a pixel that each of them leaves out is a hole
  through the whole wood: white dots of sky.
- **FXAA, SMAA**: nothing. They see the finished picture, not how much of a pixel a leaf covers.
- **Every camera pass cuts the same pixels.** With depth priming, a pixel that the depth pass draws and the lit pass does not is a
  hole (`AskrCheck.Priming`). Shadow maps keep the hard edge.

## Sharpness of the impostor

- **The bake decides.** 128 px per view is 16 cm per texel on a tree of 20 m; see the qualities in `impostors.md`.
- **Three parallax steps** and squared blend weights: leaves far from the trunk line up between the three views.
- **`_AtlasSharpness` 0.7**: a mip chain averages leaves into a smooth mass, a real crown keeps its contrast at the same size.
- **Colour of the nearest surface**: where the views disagree about the depth, the one in front wins.
- `AskrCheck.Quality` measures all of it against LOD0.

## Light on the impostor

The impostor is one flat card, so it cannot receive the shadow that a crown throws on itself: with the card's own shadow
map it came out black from some sides and too bright from others (0.14 to 1.97 times the brightness of the mesh). Now:

- **The card does not shade itself.** The shadow is looked up on the side of the crown that faces the light, so the shadow of
  a hill, a building or another tree still lands on it.
- **The card that casts the shadow stays above the ground**, by more than the bias of the shadow map, or the ground swallows the
  shadow: a bush had almost none (`AskrUprightCard`, `lift`). Too much is wrong as well: the card then darkens its own crown.
  `AskrShadowLift` works it out from `_ShadowBias`; Unity 6000.7 has a second bias mode, the default of new projects, in which that
  value says little, so the shape of the card and the width of the shadow map count too. Check both with `AskrCheck.Shadows` and `Match`.
- **Many leaves share a pixel**, and they do not all face the way of their mean normal: 15 % of them take the same light from every
  side (`AskrDirect`), or the crown is too bright with the sun behind the viewer and too dark from the side.
- **The crown shades itself from the atlas.** The normal and depth atlas also holds the view from the sun. The shader reads
  there how much crown lies between a point and the sun and dims the sun with it, `exp(-_CrownShadow * depth)`; a flat share
  `_SunShade` stands for the shadows between leaves that are smaller than a pixel.
- **The shine and the light through the leaves** use the same functions as the leaves (`AskrLeafLight.hlsl`).
- The graphs do the same with the main light, before their Lit master stack.

`_LeafShade` of older versions is gone and `_SunShade` has its own name on purpose: a saved value of the old property means
something else, so old materials take the new default. A tint (`_BaseColor`) that was used to correct the old brightness is
the user's own value and is left alone: set it back to white.

`AskrCheck.Match` compares both, tree by tree, with the sun at five sides and three heights. Twelve trees of six species: 0.58
to 1.39 times the brightness of the mesh. The graphs: 0.55 to 1.60 in URP, 0.53 to 1.58 in HDRP (five trees).

## Forests

**When to use what.** A LOD Group per tree is enough for some hundreds of trees. `AskrForest` (`GameObject > AskrGarden >
Askr Forest`) is for thousands: one call draws up to 1023 trees, where a Terrain makes one call per tree. `AskrGpuForest`
alone is for positions that come from code, with no tree objects at all.

**AskrForest.** Sources: Terrains (painted trees) and parent objects (trees with a LOD Group and AskrGarden materials below
them). The trees stay ordinary trees: painted, placed, moved, deleted as usual. While the component is on, their renderers
are silent (`Renderer.forceRenderingOff`; the Terrain stops drawing its trees through `Terrain.editorRenderFlags`; neither is saved)
and they come back when it goes off.

- **Levels**: `lodDistances` for a tree of `referenceSize`; smaller models switch closer (0.3 to 1.25 times), the last level
  (the impostor) beyond the last distance. Before each distance there is a band (`crossFadeBand`, 20 %) where both levels draw
  and share the pixels between them; the shadows dissolve the same way and come from a lighter mesh,
  except those of the closest level: there a coarser trunk would shade the one that is seen.
- **Two ways to draw, the same trees.** *Graphics card*: one `AskrGpuForest` per model picks the levels in a compute shader;
  needs URP, the hand-written shaders and compute shaders. *Instancing*: any pipeline, any material with instancing; the trees
  are kept in cells and only the cells that touch the last distance look at each tree. Beyond the closest level the graphics
  card draws every shadow with the lightest mesh, instancing with the mesh one level coarser than what is seen. *Automatic* takes the first where it
  can; the Inspector says why when it cannot (`WhyInstancing`).
- **HDRP**: plain instancing with the graphs. Unity gives a graph the dissolve through the same `_AskrFade` value.
- **In the Editor**: reads the trees again a moment after they change, a click in the Scene view selects a tree, edits of a
  material show at once. Debug View paints the levels, gizmos draw the rings, cells and trees, and the Inspector shows the
  counts per level and a map (saved as PNG and text).
- **Limits**: static trees; the graphics card way draws one to three mesh levels before the impostor (another number of
  distances: plain instancing); no occlusion test; light probes only with plain instancing.

**What a dense wood costs.** Leaves close to the camera, drawn over each other; not the script and not the impostors. So:

- `AskrGpuForest` draws the closest level first. URP sorts calls by the centre of their bounds, so each level gets a box whose
  centre lies where that level begins. Hidden leaves then fail the depth test before they are lit.
- Without MSAA, *Depth Priming Mode* **Forced** in the Universal Renderer lights each pixel once (13.0 → 11.0 ms). It does not work with MSAA, and with one
  LOD Group per tree the extra depth pass cost more than it saved.
- The quality of the impostor changes the memory, not the time.

**Advice for the scene**

- TAA: set the camera's *Base Blend Factor* to 0.95. With URP's 0.90, thin foliage shimmers.
- Shadow distance: give the component the same value as the URP asset.
- Grass and small plants that a Terrain or a LOD Group stops drawing at a distance: put that distance in *Dissolve Before This
  Distance* of their material and they go away dot by dot.

## Importer (`AskrTreeSetup.SetUp(jsonPath)`)

Runs when an export is imported (EditorPrefs toggle, `Tools > AskrGarden`) or from `Assets > AskrGarden > Set Up
Tree`. From `<name>_export.json` it:

1. creates `<name>_Materials/<material>.mat` per described material: colour factors, alpha mode and cutoff, double
   sided, GPU instancing on, roughness and metallic factors, textures by slot (the model format's own textures first), wind on when the
   export has wind data, the tree's own wind numbers (`wind.profile`, `engine-data.md`), tree height;
2. packs occlusion, roughness and metallic maps into `<name>_<material>_ORM.png` (linear);
3. sets texture import options (sRGB or linear, normal map, coverage-preserving mips for cutout leaves);
4. builds the impostor material, and `<name>_ImpostorCard.asset`: a copy of the card mesh whose bounds are the capture
   sphere, so the card is not culled when the shader moves it;
5. builds the LOD Group with the export's screen sizes, the impostor as the last level, cross-fade on. Unity fades a LOD Group by
   time and then ignores the fade width, but the **GPU Resident Drawer** reads only the width (`fadeTransitionWidth`): the
   importer writes the one that dissolves over the last fifth of each level's distance, or trees would pop there;
6. saves `<name>_Tree.prefab`.

Shader choice: hand-written on URP; the graphs when the project runs HDRP or `Tools > AskrGarden > Use The Shader
Graph Shaders` is ticked. For HDRP it also sets `_AlphaCutoffEnable` and `_DoubleSidedEnable` and calls
`HDMaterial.ValidateMaterial` (found by name; the package has no HDRP dependency).

## Shader Graph versions

- One graph per shader, each with a **URP Lit** and an **HDRP Lit** target. In a URP-only project the HDRP target is
  reported as unavailable and ignored.
- A graph is: mesh data nodes → one Custom Function for the vertex stage → Position / Normal (/ Tangent) blocks, and
  one Custom Function for the fragment stage → surface blocks. The functions read material values **by reference
  name**; Shader Graph declares a graph's properties before its Custom Function includes in both pipelines.
  Because HLSL checks every function of an included file, each graph has its own include file.
- World space: the functions convert through `GetAbsolutePositionWS` / `GetCameraRelativePositionWS`, so HDRP's
  camera-relative rendering and URP share one code path. The wind takes the **Time node** as an input, so the
  pipelines' motion vector passes can evaluate the previous frame.
- Impostor: the viewer (camera, or the light in a shadow pass) is derived from the **view matrix** alone
  (`origin = -Rᵀt`, direction = the view's back axis, parallel when `UNITY_MATRIX_P._m33` is 1), so one function
  serves lit, depth and shadow passes in both pipelines. The fragment normal space is Object.
- Not in the graphs: translucency, alpha to coverage, cheaper depth and shadow variants, quality as keywords.
- The `.shadergraph` files are **generated** by `scripts/unity/graphgen/AskrGraphGen.cs` through Shader Graph's own
  data model (`GraphData`, `FileUtilities.WriteShaderGraphToDisk`), run with
  `scripts/unity_shader_check.py --method AskrGraphGen.Run`. The generator's assembly is named after one that
  Shader Graph, URP and HDRP list as friends (`InternalsVisibleTo`), which gives it their internal types. It is a
  development tool in `scripts/`, never part of the package; the generated graphs are committed.

## Checks (`scripts/unity_shader_check.py`)

Runs Unity in batch mode on a throw-away project in `.cache/unity-askr-check` that references the package in place.

| Method | What it proves |
| --- | --- |
| `AskrCheck.Run` (default) | every pass of every shader in the package compiles with several keyword sets (alpha test, normal map, ORM, wind, quality, cross-fade, shadows, Forward+, DOTS instancing); any compiler message fails the run and names the pass |
| `AskrCheck.Render --tree <export folder>` | the export imports, the importer builds the prefab, and the mesh LOD0 and the impostor render from 6 views; reports the mean difference |
| `AskrCheck.RenderGraph --tree …` | the same with the Shader Graph shaders |
| `AskrCheck.Leaves --tree <folder with one or more exports>` (`LeavesGraph` for the graphs) | how leaves look under a sky, with the roughness map on and off and as the impostor, with the sun in front, at the side and behind (`askr_leaves_*.png`); reports the share of the light that is mirrored sky and the share of grey pixels |
| `AskrCheck.RunHdrp --hdrp` | in a project with HDRP and **without URP**: the URP shaders import without an error, and the HDRP passes of the two graphs compile (11 passes each: shadow, depth, motion vectors, GBuffer, Forward, ray tracing prepass…); creates an HDRP asset for the run |
| `AskrBonesCheck.Run --tree DIR` (FBX with bones) | the physics and sway prefabs, simulated and drawn |
| `AskrBonesCheck.Wind --tree DIR` | the shader wind over 3 s: still at strength 0, more motion at 0.3 and 1 |
| `AskrCheck.Match --tree …` (`MatchGraph` for the graphs) | the brightness of the impostor against the mesh, with the sun at five sides and three heights; fails outside 0.55 to 1.45 (`askr_match_*.png`: mesh above, impostor below) |
| `AskrCheck.Quality --tree …` | the impostor next to LOD0 at the size where it takes over: outline, likeness, detail, light, contrast of the crown and flicker, with and without MSAA (`askr_quality_*.png`); for comparing bakes and shader values |
| `AskrCheck.Priming --tree …` | depth priming changes no pixel, with hard and with soft edges, so the depth pass and the lit pass cut the same ones; over 63 frames of TAA a fully covered pixel is always drawn |
| `AskrCheck.Lights --tree …` | a point light gives the same picture in Forward and in Forward+, on the mesh and on the impostor, and full fog covers both |
| `AskrCheck.Shadows --tree …` | the shadow of the impostor on the ground against the one of the mesh, from above, seven directions of the sun, a sharp and a coarse shadow map, every bias mode of the URP it runs on (`ShadowsGraph` for the graphs; `askr_shadows_*.png`); fails outside 0.6 to 1.6 times its area |
| `AskrCheck.Bulk --tree …` | `AskrForest`: the same picture as LOD Groups in both of its ways to draw, shadows on the trunks included, 40 000 trees painted on a Terrain and the cost of the script, how many pixels jump while the camera passes the distances, with and without the dissolve, the dissolve of grass, and its rules: material variants of a mesh, two forests on the same trees, what comes back when it is off (`askr_bulk_*.png`) |
| `AskrCheck.Forest --tree …` | nine trees drawn by `AskrGpuForest` cover the same pixels as the same trees as GameObjects, as meshes and as impostors (`askr_forest_*.png`) |
| `AskrCheck.MatchHdrp --hdrp --tree …` | HDRP: mesh and impostor with the sun around them (brightness reported), and trees drawn by `AskrForest` against their LOD Groups (`askr_hdrp_*.png`) |
| `AskrGraphGen.Run` | regenerates the graphs (adds HDRP to the project for that run) |

`Shader.globalRenderPipeline` must be set by hand in batch mode, or shaders tagged for URP fall back to nothing.
For HDRP that is not enough: a real `HDRenderPipelineAsset` must be the active pipeline, or Unity picks a one-pass
fallback and the check proves nothing (`RunHdrp` fails when it sees fewer than 5 passes).

The project asks only for the packages that the check scripts use: a module that the package needs and does not list in its
own `package.json` fails the run.

Run without `--nographics` to see the compiler messages; with it Unity only answers `ShaderHasError`.

## Not checked yet

- `AskrForest`: its picking and automatic rebuild were not clicked through.
- Wind motion and motion vectors by eye; Forward+ and the GPU Resident Drawer at run time.
- The GLB route in Unity (needs glTFast), the colour space of vertex colours through each importer.
- HDRP with fog, volumetrics, ray tracing or automatic exposure.
- Known look issue: the Shader Graph impostor is less exact than the URP shader (0.5 to 1.6 times the brightness of the mesh,
  darkest against the sun): a Lit surface has no light through leaves.
