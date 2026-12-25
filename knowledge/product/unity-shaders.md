---
type: Concept
title: Unity package (shaders, wind component, importer)
description: What ships in engine/unity (com.askrgarden.unity) - vegetation and impostor shaders for URP, Shader Graph versions for URP and HDRP, the AskrWind component and the importer that builds materials and the LOD Group - with its contracts and what was checked.
tags: [product, unity, shader, wind, impostors, engine, urp, hdrp, shader-graph]
---

# Unity package (shaders, wind component, importer)

Source: `engine/unity/` (package `com.askrgarden.unity`; user guide: `engine/unity/README.md`). The wind
and impostor formulas are shared by the three engines. Data it reads: `engine-data.md` (wind layout `treegen_wind_v1`), `impostors.md` (atlases, strips texture, card UV),
`export-and-import.md` (`<name>_export.json`). Install: `engine-packages.md`.

**Status: in validation.** Checked from the command line on Unity 6000.6.10f1 with URP 17.6 (below); not yet used by
a person in a real scene, and the HDRP target of the graphs has been compiled (every pass, no messages) but never
rendered.

## What ships

| File | Role |
| --- | --- |
| `Shaders/AskrVegetation.shader` + `AskrVegetationPasses.hlsl` | "AskrGarden/Vegetation", URP. Passes: ForwardLit, ShadowCaster, DepthOnly, DepthNormals, MotionVectors. |
| `Shaders/AskrImpostor.shader` + `AskrImpostorPasses.hlsl` | "AskrGarden/Impostor", URP. Passes: ForwardLit, ShadowCaster, DepthOnly, DepthNormals. |
| `Shaders/AskrWind.hlsl` | Wind maths: `AskrSceneWind`, `AskrApplyWind` (flutter, branch bend about the pivot, main sway, distance fade). No pipeline include. |
| `Shaders/AskrLeafLight.hlsl` | How a leaf answers to light in URP (see "Leaves"): the counterpart of `UniversalFragmentPBR` for leaves and the impostor. |
| `Shaders/AskrLeafNormal.hlsl` | The normals of a two-sided leaf, shared with the graphs. No pipeline include. |
| `Shaders/AskrImpostor.hlsl` | Impostor maths: grid encode/decode, 3-frame blend, frame sampling with one parallax step, strip cut of the card. No pipeline include. |
| `Shaders/Graph/Vegetation.shadergraph`, `Impostor.shadergraph` | "AskrGarden/Graph/Vegetation" and "…/Impostor": URP Lit and HDRP Lit targets in one graph. |
| `Shaders/AskrVegetationGraph.hlsl`, `AskrImpostorGraph.hlsl` | Custom Function entry points of the graphs. |
| `Runtime/AskrWind.cs` | Scene wind component. |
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
- **Vegetation material properties** (same names in the shader and the graph): `_BaseMap`, `_BaseColor`, `_Cutoff`,
  `_NormalMap` + `_BumpMap` + `_BumpScale`, `_OrmMapOn` + `_OrmMap` (R occlusion, G roughness, B metallic),
  `_Smoothness` (with a map: roughness = map × (1 − `_Smoothness`), as glTF's factor), `_Metallic`, `_OcclusionStrength`,
  `_VertexOcclusion`, `_LeafReflection`, `_HueVariation`, `_Wind`, `_SwayAmp`,
  `_SwayFreq`, `_BranchAmp`, `_BranchFreq`, `_FlutterAmp`, `_FlutterFreq`, `_TreeHeight`, `_AxisSign`; `_AlphaClip`
  and `_Cull` (in the graph these two come from URP's "Allow Material Override"). Shader only: `_Translucency`,
  `_TranslucencyColor`, `_TranslucencyMapOn` + `_TranslucencyMap` (a coloured map is the colour that comes
  out; a grey one is the amount, and the leaf's own colour × `_TranslucencyColor` comes out), `_AlphaToMask`.
- **Impostor material properties**: `_BaseMap`, `_NormalDepthMap`, `_StripsMap`, `_BaseColor`, `_Cutoff`,
  `_Smoothness`, `_LeafShade` (the impostor has no shadows between its leaves: this much darker), `_AskrQuality` (0 high, 1 medium, 2 low), `_Strips` (8, 4, 2, 1), `_StripMargin`, and the bake data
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

## Importer (`AskrTreeSetup.SetUp(jsonPath)`)

Runs when an export is imported (EditorPrefs toggle, `Tools > AskrGarden`) or from `Assets > AskrGarden > Set Up
Tree`. From `<name>_export.json` it:

1. creates `<name>_Materials/<material>.mat` per described material: colour factors, alpha mode and cutoff, double
   sided, roughness and metallic factors, textures by slot (the model format's own textures first), wind on when the
   export has wind data, the tree's own wind numbers (`wind.profile`, `engine-data.md`), tree height;
2. packs occlusion, roughness and metallic maps into `<name>_<material>_ORM.png` (linear);
3. sets texture import options (sRGB or linear, normal map, coverage-preserving mips for cutout leaves);
4. builds the impostor material, and `<name>_ImpostorCard.asset`: a copy of the card mesh whose bounds are the capture
   sphere, so the card is not culled when the shader moves it;
5. builds the LOD Group with the export's screen sizes, the impostor as the last level, cross-fade on;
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
| `AskrCheck.Forest --tree …` | nine trees drawn by `AskrGpuForest` cover the same pixels as the same trees as GameObjects, as meshes and as impostors (`askr_forest_*.png`) |
| `AskrGraphGen.Run` | regenerates the graphs (adds HDRP to the project for that run) |

`Shader.globalRenderPipeline` must be set by hand in batch mode, or shaders tagged for URP fall back to nothing.
For HDRP that is not enough: a real `HDRenderPipelineAsset` must be the active pipeline, or Unity picks a one-pass
fallback and the check proves nothing (`RunHdrp` fails when it sees fewer than 5 passes).

The project asks only for the packages that the check scripts use: a module that the package needs and does not list in its
own `package.json` fails the run.

Run without `--nographics` to see the compiler messages; with it Unity only answers `ShaderHasError`.

## Not checked yet

- Wind motion and motion vectors by eye; Forward+ and the GPU Resident Drawer at run time.
- The GLB route in Unity (needs glTFast), the colour space of vertex colours through each importer.
- HDRP at run time (materials, shadows, the impostor in an HDRP scene).
- Known look issue: close to the camera the impostor shows a lighter, soft patch in the crown (blend and lighting
  differences from the mesh); it is meant for the last LOD.
