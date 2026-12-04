---
type: Reference
title: Vegetation and impostor shaders for Unity, Unreal and Godot - study and implementation brief
description: What a good real-time vegetation shader and octahedral impostor shader need, verified against current Unity 6 / URP 17.6, Unreal 5.9 and Godot 4.7 docs and source, with the exact engine plumbing, a wind formula set for treegen's vertex data, and the first-version feature table.
tags: [research, shaders, unity, urp, unreal, godot, wind, foliage, impostors, alpha]
---

# Vegetation and impostor shaders: study and implementation brief

Written 2026-12-04 for roadmap item `vegetation-shader-research`. It extends, and does not repeat,
`realtime-rendering.md`, `industry-talks-*.md`, `impostors-kvyverse.md` and `research-implications.md`. Other tools and
engines are studied for concepts only (`knowledge/rules/originality.md`): every formula below is either a published
concept cited with its source or **our own design** and marked as such. No shader code of any engine is reproduced;
identifiers (pass tags, keywords, function names) are quoted because a brief needs them.

**Marks.** **[V]** read on a fetched official page or source file in this pass. **[U]** unverified: from memory,
reasoning or a single forum post; test before relying on it. **[D]** our design, derived from the cited concepts.
Source links are reference-style (`[name][key]`); the key list is at the end and is mirrored in `sources.md`.

**Version facts.** The target project uses Unity 6000.6 with URP 17.6 and glTFast 6.20. The URP source was read on the
`6000.6/staging` branch (its `package.json` says 17.6.0) and diffed against `master` (17.7.0); a staging branch can
differ in small ways from the released 17.6.0 package, so identifiers marked [V] below were read in the source, not
compiled. Unity docs moved to `docs.unity.com/en-us/engine/6000.x/...`; the old `docs.unity3d.com` URLs still resolve
for 6000.0 to 6000.2.

## 0. Decisions in one page

The ten that shape the Unity shaders (details and sources in the sections named).

1. **Hand-written URP HLSL is the primary shader; Shader Graph is the secondary form** (section B2). One shared
   `.hlsl` include holds the maths; Shader Graph reaches it through Custom Function nodes. A `.shadergraph` cannot be
   generated through a public API and is impractical to hand-write, so ship the include plus a documented node recipe
   and one Sub Graph authored once in Unity (option A+E).
2. **Wind comes from global shader properties set by a small component** (`AskrWind` in this brief). A `WindZone` is
   not delivered to custom shaders, so the component copies a zone (optional) or its own artificial values into
   `Shader.SetGlobal*` values (section A1). Globals stay outside `UnityPerMaterial`, so the SRP Batcher is unaffected.
3. **No `MaterialPropertyBlock`, no per-instance material properties.** GPU Resident Drawer excludes
   `MaterialPropertyBlock`. Per-instance variation (gust phase, tint) is derived from the object origin in the
   object-to-world matrix (section B1.6).
4. **Passes for v1: ForwardLit, ShadowCaster, DepthOnly, DepthNormals, and a custom MotionVectors pass.** Meta and
   GBuffer are later (section B1.1). The MotionVectors pass cannot reuse URP's, because that one ignores vertex wind;
   it re-evaluates the wind with `_LastTimeParameters`.
5. **Forward+ keyword is `_CLUSTER_LIGHT_LOOP`** (`_FORWARD_PLUS` is deprecated since Unity 6.1). The shader must fill
   `inputData.positionWS` and `inputData.normalizedScreenSpaceUV`, or Forward+ lights break (section B1.3).
6. **Alpha: alpha test with coverage-preserving mips as the baseline; alpha-to-coverage as an opt-in keyword using
   URP's own `AlphaDiscard`/`OutputAlpha` path; hashed alpha later; no depth pre-pass** (sections A3, B1.9). A2C needs
   MSAA and is mutually exclusive with depth priming in URP.
7. **`LOD_FADE_CROSSFADE` in every pass of both shaders, and wind fades to zero before the impostor.** GPU Resident
   Drawer replaces animated cross-fade with distance-based fade; the shader code does not change (section B1.5).
8. **DOTS instancing variants are included from day one** (`DOTS.hlsl` via `#include_with_pragmas`) so GPU Resident
   Drawer can batch the trees; no `MaterialPropertyMetadata` block unless a per-instance override is wanted.
9. **The impostor reads its strip bounds from `<name>_Impostor_Strips.png`** (already produced by
   `treegen/impostor.py` `strips_image`): a point-sampled vertex-stage texture fetch (`#pragma target 3.5`), 8 texels
   wide, one line per frame. Projection and parallax stay per fragment. v1 receives shadows, casts them by a card
   facing the light only later, writes no depth, and has two distance quality tiers. The "strips" slider is
   not worth its complexity (section A7).
10. **Unity does not group `_LOD<n>` meshes from a GLB.** glTFast builds no `LODGroup`; the FBX importer does. The
    import helper must build the `LODGroup` and the materials from the sidecar `<name>_export.json`, and must keep
    mesh compression off for wind meshes because pivots live in UV channels (section B3).

## A. Answers to the eight question groups

### A1. Wind

**Layers worth having and what each costs.** Published systems agree on a hierarchy of three to four layers, with
frequency rising and amplitude falling down the hierarchy. Per-vertex GPU timings are not published anywhere I could
find ([U]); the ALU counts in the table are my own estimates (for an AAA-style vertex shader these are small next to
the vertex fetch and the lighting) and must be checked with a profiler.

| Layer | Published precedent | Per-vertex data it needs | Estimated cost [U] |
| --- | --- | --- | --- |
| Whole-plant sway | [GPU Gems 3 ch.16][gg3] "main bending": displace along the wind by a factor of normalised height, then rescale to the original distance from the centre; [Horizon][hzd] "bend" from object height | height (derived from object-space y) | about 15 ALU, one rigid rotation per vertex |
| Branch bend about a pivot | [Book of the Dead][botd] "hierarchy pivot" (pivots baked per vertex, a level in vertex colour, range and elasticity per level); [Horizon][hzd] "branch" from distance to trunk; [Pivot Painter 2][pp2] per-element pivots | pivot, level, weight (ours: `uv1.xy`, `uv2.xy`, `COLOR_0.b`) | about 35 ALU (pivot rotation) |
| Leaf flutter | [GPU Gems 3][gg3] "detail bending" (edge flutter along the normal xy, per-leaf vertical bend, phases); [Horizon][hzd] "leaf" driven by a 16x16x16 noise texture | weight and phase (ours: `COLOR_0.r`, `.g`) | about 25 ALU |
| Travelling gusts | [Horizon][hzd] global wind field sampled at the object centre; [Godot][godot-glob] "turbulence texture" of local wind direction; [Ghost of Tsushima wind talk][got-wind]: vector + noise + vorticles | object origin only | about 10 ALU (two sines), per instance |

Sources for the layer split: the hierarchy of global sway, branch and leaf, with frequencies falling in that order, is
the SpeedTree rule already cited in `realtime-rendering.md` section 1.2. The Horizon slides were read in full this pass
[V] (they upgrade the "unverified summary" of `realtime-rendering.md` 1.4): one global wind force field computed by a
compute shader in about 150 microseconds, local around the player; trees have three motion levels (bend from object
height, branch from distance to the trunk, leaf from distance to the branch) and sample the field at the object
centre; plants drop the bend layer and use a soft-clamp ramp; grass uses sinusoids of object-centre position plus time,
camera-based tilt, ground hugging and a distance scale that also pushes vertices down.

**How each engine exposes its own wind to a custom shader.**

- **Unity.** `UnityEngine.WindZone` ([API][u-wz-api]) is a component with `mode` (Directional or Spherical), `radius`
  (Spherical only), `windMain`, `windTurbulence`, `windPulseMagnitude` and `windPulseFrequency` [V]. There is no
  direction property; the direction is the zone's transform (forward) [U: not stated on the pages I read]. The class
  page says it "only works with trees created by the tree creator or imported from SpeedTree Modeler", and the manual
  says wind zones do not apply to terrain grass ([manual][u-wz-manual]) [V]. Semantics ([terrain wind
  reference][u-wz-ref]) [V]: Directional affects the whole scene, Spherical only its radius with falloff; Main is the
  speed and its sign the direction; Turbulence is noise on the speed; Pulse Magnitude multiplies Main and Pulse
  Frequency sets how often and how long the pulses last; one Directional zone plus any number of Spherical zones add
  up. No document states outright that custom shaders do not receive it, but the evidence agrees: the class remark, a
  [forum answer][u-wz-forum] for custom trees ("don't react to Windzones"), and a [Shader Graph recipe][u-wz-blog] that
  reads a `WindZone` in a script and feeds it to the graph. Whether the engine itself sets `_Wind*` globals that a
  custom shader could read is [U]. **Conclusion: a component must copy the zone into globals.**
- **Unreal.** Material functions `SimpleGrassWind(WindIntensity, WindWeight, WindSpeed, AdditionalWPO)` (non-directional,
  "should be the last WPO node") and `Wind(WindActor Vector4, WindSpeed)` returning a normalised vector and a strength
  ([WPO functions][ue-wpo]) [V]. The Wind Actor input is still labelled "in development"; the Pivot Painter 4.27 page
  says the old Wind Actor route can be replaced by Material Parameter Collections driven by a Blueprint ([PP 4.27
  excerpt][ue-pp427]) [V excerpt]. A community tutorial drives the Wind Directional Source for Megascans or SpeedTree
  materials ([tutorial][ue-wind-bp]); which built-in nodes read it is [U]. Plan: an MPC, fed by Blueprint or Python.
- **Godot.** No built-in wind. The engine's own examples of global shader uniforms are exactly this use: wind strength
  and direction, a player position that bends grass, and a world-aligned turbulence texture ([article][godot-glob]) [V].
  Details in B7.

**Artificial wind (no engine object).** Direction (xz unit vector), strength, gust scale (m), gust speed (m/s) and gust
amount as material or global values; the gust is two summed world-space sines of the object origin (cheapest), or a
scrolling tiled noise texture (needs a vertex-stage fetch), or procedural value noise (about 20 ALU) [D]. The formula
set is in B4. The component sets the same globals either way, so a material never knows the source.

**Interaction.** Concept precedents: Horizon's ground hugging and Godot's player-position global and moving
world-aligned texture ([article][godot-glob]) [V]. For Unity the options are a small global vector array of pushers
(sphere centre + radius, up to about 8) or a world-aligned global render texture; both are set with
`Shader.SetGlobal*` and fit the SRP Batcher. Array limits of global vectors in shaders are [U]. Verdict: later; the
data path (a global) is trivial once the wind path exists.

**Normals under bending.** GPU Gems 3 says nothing about normals under bending [V: the chapter text has no such
statement]. The only sourced statement is Epic's: updating normals in Pivot Painter's foliage shader "is fairly
expensive and can be done selectively" ([PP2 functions][ue-pp2mf]) [V]. Our reasoning [D]: sway and branch bend are
small rigid rotations of a few degrees, so rotating the normal with the same rotation is nearly free for the shared
axis (sway) and one extra rotation for the branch layer; flutter is a displacement, not a rotation, and its lighting
effect is sub-pixel noise, so leave it out. Make branch-normal rotation a keyword and skip it from LOD1 on.

**Fading wind with distance.** Horizon scales the whole animation by a distance percentage [V]. Ours [D]: smoothstep
per layer, flutter fading at half the distance of bend, all layers at zero by the impostor switch distance, so the
impostor (which cannot sway) never shows a pop. Unreal exposes `world_position_offset_disable_distance` on the static
mesh component for the same purpose ([API][ue-smc]) [V]; Nanite skinning wind stops under a screen-size threshold
([Nanite foliage][ue-nanite]) [V, already in `realtime-rendering.md`].

### A2. Leaf and bark shading

- **Two-sided leaves and which normal.** [D, reasoning] If the leaf normals are treegen's crown normals (soft
  proxy-style normals), they already describe the crown and both faces should shade identically: do not flip by face.
  If a normal map or real card normals are used, flip on back faces. URP exposes the face as `FRONT_FACE_TYPE`,
  `FRONT_FACE_SEMANTIC` and `IS_FRONT_VFACE(VAL, FRONT, BACK)`, defined per graphics API in the core `ShaderLibrary/API`
  files ([D3D11.hlsl][g-d3d11]) [V]. The roadmap's third option (flip the view-space z so the normal faces the camera)
  is cheap and equivalent for crown normals; keep it as the default for leaves and make the other two a keyword [D].
  Unreal's Two Sided flips the normal on back faces ([material properties][ue-matprops]) [V]; Godot gives
  `FRONT_FACING` in `fragment()` and leaves the flip to the shader ([spatial shader][godot-spatial]) [V].
- **Cheap translucency.** Three published models, cheapest first.
  1. *Crysis* [V, [GPU Gems 3][gg3]]: back diffuse `saturate(dot(-N,L)*0.6+0.4)` (the wrapped term), an `E.L` term to
     the fourth power, mixed and multiplied by an artist subsurface map (128x128 is enough) and a back colour.
  2. *Frostbite* [V, [Barre-Brisebois and Bouchard, GDC 2011][frostbite-sss]]: the light vector is bent by the normal
     (`L + N*distortion`), the view vector dotted against its negation, raised to a power and scaled, plus an ambient
     term, times thickness and attenuation, times albedo and light colour; 13 to 15 ALU, runs on SM 2.0. Inputs are
     power, distortion, scale, ambient and a thickness map or vertex colour.
  3. *Horizon / Ghost of Tsushima* [V]: translucency amount and diffusion go to the G-buffer, constant per material
     for grass ([Horizon][hzd], [GoT grass][got-grass]).
  Mapping [D]: treegen's `translucency` map is `thickness`, the albedo (or `tint`) is the colour; the light is the main
  light plus a constant ambient term. Defaults are not given on the Frostbite slides; start at power 4, distortion 0.2,
  scale 1, ambient 0.1 and tune visually [U]. Godot's `BACKLIGHT` and `SSS_*` built-ins and Unreal's Two Sided Foliage
  shading model cover the same need natively (B6, B7).
- **Colour variation.** `tex * (2*tint*mask + 1 - mask)` from `tint_mask` (already planned) plus a per-instance hash of
  the object origin for a small hue and value shift [D]. The same origin hash feeds the wind phase.
- **AO.** Multiply the baked `COLOR_0.a` into ambient only, with a strength control, never into direct light [D]
  (Crysis baked AO in vertex alpha and used hemispheric ambient, [GPU Gems 3][gg3] [V]; Horizon has no AO on grass
  [V]). Unreal note: Nanite voxels overwrite vertex alpha ([Nanite foliage][ue-nanite] [V]).
- **Specular on leaves.** Low default, gloss from the roughness map, a trim for waxy or wet leaves; geometric specular
  anti-aliasing from normal derivatives is a known technique and not needed in v1 [U].
- **Bark.** A normal-mapped lit surface is enough for v1. Triplanar and trunk-to-ground blending are not in the first
  cut [D].
- **Grass specifics.** See A6.

### A3. Alpha

| Option | What it is | Cost and caveats | Source |
| --- | --- | --- | --- |
| Alpha test (`clip`) | binary cut at a cutoff | loses early depth rejection on many GPUs (PowerVR advises avoiding `discard`); edges alias; thins out with distance unless mips preserve coverage | [PowerVR][powervr] [V], [Castano][castano] [V] |
| Alpha-to-coverage | the alpha becomes an MSAA coverage mask | needs MSAA; raw texture alpha bands and layers do not accumulate; fix by sharpening alpha with `fwidth`; must not be on in the shadow pass (alpha 0 breaks shadows); directional shadows render without MSAA | [Golus][golus] [V] |
| Hashed alpha | stable per-fragment threshold from a hash | no vanishing, stable, ALU only; about +0.1 to +0.3 ms on a GTX 1080 at 1080p in the paper's scenes (already in `industry-talks-second-pass.md` section 1) | [Wyman and McGuire][hashed] [V abstract] |
| Depth pre-pass | depth-only pass, then colour with depth EQUAL | Horizon used it for "zero percent overdraw"; costs a second draw and doubles vertex work | [Horizon][hzd] [V] |

- **Mip coverage preservation** (Castano): compute coverage `sum(a_i > Ar)/N` on mip 0; for each mip bisect a new
  reference value that keeps the same coverage and scale alpha by `Ar/ar` ([article][castano] [V]). Horizon built a
  histogram variant (upsample each mip, find the matching percentile, scale so it lands on 0.5) [V]. Unity does this in
  the texture importer: **Generate Mipmap**, then **Preserve Coverage** (script name
  `TextureImporterSettings.mipMapsPreserveCoverage`) and **Alpha Cutoff** (visible only when Preserve Coverage is on)
  ([texture import reference, 6000.0][u-tex]) [V]. Use the leaf `alpha_cutoff`. It also fixes grass.
- **Cost on desktop, mobile, WebGL.** Desktop: all three are cheap next to lighting. Tile-based mobile: PowerVR's
  guidance is to avoid `discard` ([PowerVR][powervr] [V]); Mali's forward-pixel-kill behaviour was not confirmed
  [U]. WebGL: alpha-to-coverage is in the WebGL enable list ([MDN][mdn-enable]) [V]; whether Unity's WebGL canvas has MSAA
  is [U]. Unity's own note for `AlphaToMask`: intended for MSAA, unpredictable without it ([doc][u-a2m]) [V].
- **URP interactions** (B1.9): A2C exists only for opaque draws with MSAA (`_AlphaToMaskAvailable`); depth priming is
  unsupported with MSAA, so A2C and depth priming exclude each other.
- **Recommendation [D].** Baseline alpha test with preserved-coverage mips; keyword `_ALPHA_TO_COVERAGE` using URP's
  `AlphaDiscard`/`OutputAlpha` (A2C when MSAA is on, plain clip otherwise); hashed alpha for the LOD cross-fade
  fallback and as a later keyword; no depth pre-pass in v1. Export-side hygiene (premultiplied edges, dilation,
  feathered edge) is already recommended in `industry-talks-second-pass.md`.

### A4. LOD and distance

- **Cross-fade between LODs and into the impostor.** URP dithers with `LOD_FADE_CROSSFADE` driven by `unity_LODFade`
  (B1.5). The LOD Group needs **Fade Mode = Cross Fade**; the URP asset needs **LOD Cross Fade** on; the last LOD
  fades out rather than cross-fading ([LOD Group transitions][u-lodgroup]) [V], so the impostor dithers out at its end
  distance and in from the last mesh LOD. Forum reports exist of cross-fade failing for GPU-instanced models and for
  runtime-loaded objects ([thread][u-xfade-inst]) [U: single thread]; test with Resident Drawer on.
- **Fading wind before the switch**: A1. **Distance tweaks that hide the change** [D]: soften leaf normals towards the
  crown normal at LOD1+ (the exported crown normals already do this), tint towards the impostor mean, scale leaves up
  where cards were merged (the exporter already keeps leaf area). Horizon also pushes grass down with distance [V].
- **GPU Resident Drawer limits** ([doc, 6000.6][u-grd]) [V]: animated cross-fade is unsupported and falls back to
  static distance-based fade; no `MaterialPropertyBlock`; compute-shader platforms only (no OpenGL ES); at most 128
  materials; not under Animation or Animator; requires the SRP Batcher and **BatchRendererGroup Variants = Keep All**;
  the pipeline asset must contain only Forward+ or Deferred+ renderers (the 6000.2 page lists only Forward+).

### A5. Shadows

- **Cutout leaves.** The ShadowCaster pass must run the same alpha test and the same `LODFadeCrossFade` as the colour
  pass, with the same texture and cutoff, or shadows and edges disagree ([URP `ShadowCasterPass.hlsl`][g-shadowcaster]
  [V]). Do not enable A2C in this pass ([Golus][golus] [V]). Vertex wind runs in the shadow pass too (Godot does this
  automatically in `vertex()`, [spatial shader][godot-spatial] [V]); in URP the caster vertex shader must call the
  same wind function, or the shadows do not move.
- **Cheaper proxies.** `<name>_LOD<n>_Shadow` meshes (already exported) set to *Shadows Only*; roadmap
  `rt-and-shadow-proxies`. Ghost of Tsushima shadows grass with a terrain-based impostor and a depth-dither offset
  ([GoT grass][got-grass] [V]).
- **Impostor.** Receive: reconstruct the surface position from the card hit and the baked depth (B5). Cast: a ShadowCaster
  pass that draws the card facing the light, using the light direction `_LightDirection` for directional lights
  (`_LightPosition` for punctual lights) declared in `ShadowCasterPass.hlsl` and applied with `ApplyShadowBias`
  ([source][g-shadowcaster] [V]); for the alpha read the frame nearest the light direction only. The concept of the
  cast depends on how well blended frames from the light's and the camera's views agree; Amplify documents imperfect
  impostor shadows for that reason ([manual][amplify]) [V]. Verdict: v1 receives, casting later.

### A6. Grass and ground plants

[D] unless cited. What differs from trees: no pivots (the cards have no stem), many more instances (so per-instance
cost and the CBUFFER matter more: SRP Batcher or GPU Resident Drawer, never property blocks); wind from the card height
(`v^2` or the exporter's bend weight if it writes one) plus a small flutter and a large-scale sine at the object centre,
the Horizon grass recipe in concept ([Horizon][hzd] [V]: large-scale sinusoids of centre position plus time, small
displacement along the object normal, camera tilt, distance scale); normals blended towards up or the terrain normal
(Ghost of Tsushima blends flat to rounded normals, [GoT grass][got-grass] [V]); ground colour blend at the base by a
height gradient on the card; constant translucency (Horizon and GoT use a constant per grass type [V]); no AO on grass
(Horizon [V]). Large-scale placement and terrain detail hand-off (Unity terrain details, GPU instancers) is outside
this study (roadmap open question; the shader has no terrain dependency).

### A7. Impostor display

**Maths against Brucks and our reference.** Confirmed [V] against [Brucks][brucks] and `web/src/impostor.ts`:

- hemi-octahedral grid, vertices are frames; the three frames of the triangle that holds the view with weights
  `1 - max(t)`, `|t.x - t.y|`, `min(t)` (Brucks' A, B, C with a diagonal flip mask; the weight B is zero on the diagonal
  and a view aligned with a grid vertex gives that frame weight 1: checked for both halves of the quad);
- virtual frame projection of each frame, then one bump-offset-like parallax step;
- Brucks' mobile version used the nearest frame plus parallax; Fortnite sizes 12x12 pines and 8x8 farm trees, 2048
  colour + 1024 normal/depth on PC, 1024 everywhere in ASTC on mobile (already in `realtime-rendering.md` R2).
- **Difference**: Brucks projects per vertex and draws a sprite with no UVs; we project **per fragment**, like the
  Kvyverse tutorial, because per-vertex values interpolated across strips of different widths show a step at the strip
  borders (`impostors-kvyverse.md`). The ray goes from each card point to the camera. Mip level from the unshifted
  coordinate. These are the points to port exactly (`gridDir`, `encodeDir`, `frameSample` in `web/src/impostor.ts`).

**Lighting from baked normals in URP.** Normals are object space, Y up, `n*0.5+0.5`; transform to world with
`TransformObjectToWorldNormal` (note: non-uniform scale on the tree object distorts it) and feed them to the URP
lighting function as `SurfaceData`/`InputData`. The wrapped sun term plus sky term fitted in the editor is the fallback
for a cheap tier [D]. Weighted by coverage as in the editor shader.

**Shadows**: A5. **Depth write.** Writing `SV_Depth` normally disables early-Z; `SV_DepthLessEqual` and
`SV_DepthGreaterEqual` keep it if the comparison matches the depth test ([HLSL semantics][msdn-sem],
[EarlyZTest][mjp]) [V]. Unity uses reversed-Z on most platforms, so the matching semantic would be the
greater-equal one [U]. Brucks warns that pixel depth offset is not reliable on all platforms and smears with TAA
([Brucks][brucks] [V]); Amplify offers depth writing for intersections, and Pixyz in URP has none and shows wrong
intersections ([Amplify][amplify], [Pixyz][pixyz]) [V]. **Verdict: no depth write in v1**; the card sits at the
capture-sphere centre plane.

**Strip bounds in a texture.** Already implemented in the exporter: `<name>_Impostor_Strips.png`, 8 texels wide
(strip rows from the top of the frame), one line per frame k (frame 0 at the top), R = left edge, G = right edge as
fractions of the frame width (exact multiples of 1/32), B = silhouette radius, A unused; linear, point filter, no mips,
no compression (`treegen/impostor.py` `strips_image`; layout also in the bake metadata `strip_texture`). Notes for the
shader [D]: edges decode as `round(v*32)/32` (8-bit PNG error is under one 1/32 step); the vertex stage needs
`SAMPLE_TEXTURE2D_LOD` (vertex texture fetch: `#pragma target 3.5`; works on GLES3/WebGL2 in principle, [U] on
mobile and WebGL); 3 frames x 2 rows (a strip's left and right come from the same texel) = 3 fetches per vertex; the
texture is the right home because Shader Graph and Unity materials have no array properties (B2). The static
union-of-frames card in the GLB needs no data and is the fallback.

**"Strip count" control (owner's question).** A material cannot remove triangles; collapsing neighbouring rows to
zero height removes only degenerate triangles, saving vertex work that is negligible for 16 triangles, and fewer, larger
strips means *more* empty pixels shaded ([impostors roadmap item][roadmap-imp]; reasoning [D]). **Verdict: do not
build the slider in v1.** If wanted later, it is one material float that selects the row grouping in the vertex stage.
For a truly cheaper far impostor, export a second 2-triangle card and put both in the LOD Group.

**Distance quality tiers [D].** Tier 0 near: 3 frames, parallax, normal lighting. Tier 1: no parallax. Tier 2 far:
nearest frame, albedo-only lighting (Brucks' mobile choice, [V]). Select by a material keyword for mobile and by
distance (a uniform branch, coherent across the card) for the rest.

**Translucency on the impostor.** The mask atlas B channel is the translucency; a wrapped term (not the Frostbite one,
because the object-space normal is a crown average) is enough. Later.

### A8. Engine plumbing

Short summary; the exact names are in section B.

- **Unity 6 URP**: SRP Batcher and DOTS (GPU Resident Drawer) compatible hand-written shader with seven possible passes
  (B1); Shader Graph covers the colour path and vertex displacement but not alpha-to-coverage, custom motion vectors
  for script-driven wind, or array properties (B2).
- **Unreal 5**: WPO wind with a Material Parameter Collection, Two Sided Foliage shading, materials shipped as a Python
  editor script (B6).
- **Godot 4**: a spatial shader with global uniforms, a `.gdshaderinc` for shared maths and an `EditorScenePostImport`
  script (B7).

## B. Implementation brief

### B1. Unity 6 URP hand-written lit shader

Source of truth: the URP package source on the `6000.6/staging` branch under `Packages/com.unity.render-pipelines.universal/`
(shortened `URP/` below) and the 6000.x docs. [V] unless marked.

#### B1.1 Passes and LightMode tags

SubShader tags in URP's Lit: `"RenderType"="Opaque"`, `"RenderPipeline"="UniversalPipeline"`,
`"UniversalMaterialType"="Lit"`, `"IgnoreProjector"="True"`. A shader without `RenderPipeline=UniversalPipeline` is
ignored by URP. End with `FallBack "Hidden/Universal Render Pipeline/FallbackError"`
([Lit.shader][g-lit], [pass tags][u-passtags]).

| Pass `Name` | `"LightMode"` | Needed? | Notes |
| --- | --- | --- | --- |
| ForwardLit | `UniversalForward` | yes | `Blend`, `ZWrite`, `Cull`, `AlphaToMask[_AlphaToMask]` set from properties in Lit |
| ShadowCaster | `ShadowCaster` | yes | `ZWrite On`, `ZTest LEqual`, `ColorMask 0` |
| DepthOnly | `DepthOnly` | yes if depth prepass, depth priming or the depth texture is used | `ColorMask R` |
| DepthNormals | `DepthNormals` | yes for SSAO, decals and normal-based effects | the docs also list `DepthNormalsOnly`, used with `UniversalForwardOnly` in deferred paths; Lit uses `DepthNormals` |
| MotionVectors | `MotionVectors` | only with TAA, motion blur or STP (STP not named on the docs page I read: [U]) | `ColorMask RG` |
| Meta | `Meta` | only for lightmapped or static-GI shaders; runs only when baking, stripped from player builds | `Cull Off` |
| GBuffer | `UniversalGBuffer` | only for Deferred and Deferred+ | `#pragma target 4.5`, `#pragma exclude_renderers gles3 glcore` |

- `UniversalForwardOnly` forces forward rendering inside a deferred renderer. A shader with `UniversalForward` and no
  `UniversalGBuffer` is simply not drawn by the Deferred path; for a vegetation shader that must appear in a deferred
  project before a GBuffer pass exists, the `UniversalForwardOnly` tag on the forward pass is the documented route
  (that it is also drawn by a Forward renderer is [U]; test).
- `SRPDefaultUnlit` is the default for passes with no `LightMode`; the built-in tags (`Always`, `ForwardAdd`, `Vertex`)
  are not supported by URP. `Universal2D` is not needed; `XRMotionVectors` is only for the XR space-warp feature.
- Verdict for v1: ForwardLit, ShadowCaster, DepthOnly, DepthNormals, MotionVectors (custom). Meta and GBuffer later.

#### B1.2 Include files (URP 17.6, source branch)

All under `URP/ShaderLibrary/` unless noted.
- `Core.hlsl`: the entry point; pulls in the core `Common.hlsl`, `Packing.hlsl`, `GlobalSamplers.hlsl`, `Input.hlsl`
  (which includes `UnityInput.hlsl` and `UniversalDOTSInstancing.hlsl`) and `ShaderVariablesFunctions.hlsl`.
- Lighting stack: `Lighting.hlsl`, `RealtimeLights.hlsl` (`LIGHT_LOOP_BEGIN`, `GetMainLight`), `Shadows.hlsl`,
  `GlobalIllumination.hlsl`, `BRDF.hlsl`, `SurfaceData.hlsl`, `SurfaceInput.hlsl`, `AmbientOcclusion.hlsl`.
- Textures: `DeclareDepthTexture.hlsl`, `DeclareNormalsTexture.hlsl`, `DeclareOpaqueTexture.hlsl`.
- Pragma-carrying includes, pulled with `#include_with_pragmas`: `DOTS.hlsl`, `Fog.hlsl`, `RenderingLayers.hlsl`,
  `ProbeVolumeVariants.hlsl`, and the core `FoveatedRenderingKeywords.hlsl`.
- `LODCrossFade.hlsl`, `MotionVectorsCommon.hlsl`, `ObjectMotionVectors.hlsl`, `MetaInput.hlsl`.
- Lit's own pass files as structure references (`URP/Shaders/`): `LitInput.hlsl`, `LitForwardPass.hlsl`,
  `ShadowCasterPass.hlsl`, `DepthOnlyPass.hlsl`, `LitDepthNormalsPass.hlsl`. The fully hand-written reference with
  vertex wind, `AlphaToMask On`, cross-fade and instancing is `URP/Shaders/Nature/SpeedTree8.shader` with
  `SpeedTree8Passes.hlsl` (read for structure only).
- Version trap: `ObjectMotionVectors.hlsl` lives in `ShaderLibrary/` in 17.6 and in `Shaders/Utils/` on master; the
  `*.deprecated.hlsl` files (`Shadows`, `ShaderVariablesFunctions`, `ForwardPlusKeyword`) exist, do not use their names.
- Sources: [Core.hlsl][g-core], [Lit.shader][g-lit], [SpeedTree8][g-st8], [DOTS][g-dots].

#### B1.3 Pragmas, keywords and Forward+

From the ForwardLit pass of Lit ([Lit.shader][g-lit]) and the URP keyword table ([features and keywords][u-keywords]):

- `#pragma target 2.0` in Lit (4.5 only in GBuffer); our shader needs 3.5 or 4.5 anyway for DOTS and the vertex fetch.
- Alpha test: `shader_feature_local_fragment _ALPHATEST_ON`. Shadow receive off: `shader_feature_local
  _RECEIVE_SHADOWS_OFF`.
- Main light shadows: `multi_compile _ _MAIN_LIGHT_SHADOWS _MAIN_LIGHT_SHADOWS_CASCADE _MAIN_LIGHT_SHADOWS_SCREEN`.
- Additional lights: `multi_compile _ _ADDITIONAL_LIGHTS_VERTEX _ADDITIONAL_LIGHTS`, and
  `multi_compile_fragment _ _ADDITIONAL_LIGHT_SHADOWS`.
- **Forward+ and Deferred+: `multi_compile _ _CLUSTER_LIGHT_LOOP`.** `_FORWARD_PLUS` was deprecated in Unity 6.1;
  `Core.hlsl` maps it to `_CLUSTER_LIGHT_LOOP` with a warning and defines `USE_CLUSTER_LIGHT_LOOP` as 1 or 0. When on it
  forces `_ADDITIONAL_LIGHTS` and undefines `_ADDITIONAL_LIGHTS_VERTEX`.
- Soft shadows: `multi_compile_fragment _ _SHADOWS_SOFT _SHADOWS_SOFT_LOW _SHADOWS_SOFT_MEDIUM _SHADOWS_SOFT_HIGH`.
- Others in Lit: `_LIGHT_COOKIES`, `_LIGHT_LAYERS`, `_SCREEN_SPACE_OCCLUSION`, `_SCREEN_SPACE_IRRADIANCE`,
  `_REFLECTION_PROBE_BLENDING`, `_REFLECTION_PROBE_BOX_PROJECTION`, `_REFLECTION_PROBE_ATLAS`, `_DBUFFER_MRT1/2/3`
  (decals), `EVALUATE_SH_MIXED`/`EVALUATE_SH_VERTEX`, `DEBUG_DISPLAY`. Lightmap keywords (`LIGHTMAP_ON`,
  `DYNAMICLIGHTMAP_ON`, `DIRLIGHTMAP_COMBINED`, `LIGHTMAP_SHADOW_MIXING`, `SHADOWS_SHADOWMASK`) can be dropped for
  trees that use light probes. Master-only keywords (`_SHADOW_RECEIVER_NORMAL_BIAS`, `_SHADOWS_PCSS`, `_VOLUMETRIC_FOG`,
  `_FOG_ANALYTIC`, `_EXPOSURE`) are not in 17.6; check before using.
- Fog: `#include_with_pragmas ".../Fog.hlsl"` expands to `multi_compile_fog` (or the dynamic-branch variant). Apply with
  `MixFog(color.rgb, inputData.fogCoord)`, filling the coordinate through `InitializeInputDataFog`.
- **Forward+ requirement**: `LIGHT_LOOP_BEGIN(count)`/`LIGHT_LOOP_END` in `RealtimeLights.hlsl` call `ClusterInit` and
  `ClusterNext` with `inputData.normalizedScreenSpaceUV` and `inputData.positionWS`. A custom lit shader must fill both
  (the first with `GetNormalizedScreenSpaceUV(positionCS)`). `UniversalFragmentPBR(inputData, surfaceData)` handles the
  loop inside; a hand-rolled loop must use `LIGHT_LOOP_BEGIN/END`, `GetAdditionalLight(lightIndex, inputData,
  shadowMask, aoFactor)` and `GetAdditionalLightsCount()` and, in cluster mode, loop the `URP_FP_DIRECTIONAL_LIGHTS_COUNT`
  directional lights first. Recommendation [D]: use `UniversalFragmentPBR` and add the translucency term on top, so
  Forward+, Deferred+ stripping and future URP changes stay URP's problem.
- Source: [RealtimeLights.hlsl][g-rtlights], [features and keywords][u-keywords].

#### B1.4 SRP Batcher

A shader is compatible when all built-in engine properties sit in one `CBUFFER` named `UnityPerDraw` (URP provides it
through `UnityInput.hlsl`) and all material properties in one `CBUFFER` named `UnityPerMaterial`; every entry of
`Properties` except textures and samplers must be in it, and the CBUFFER must be **identical in every pass** (Lit's
comment: do not `#ifdef` the properties). Batching breaks with a `MaterialPropertyBlock`, a particle renderer, or a
declared property missing from the CBUFFER ([SRP Batcher materials][u-srpb], [incompatible][u-srpb-inc]) [V]. Global
properties set with `Shader.SetGlobal*` (wind, interaction) are outside `UnityPerMaterial` and are fine.

#### B1.5 LOD cross-fade

- Keyword `#pragma multi_compile _ LOD_FADE_CROSSFADE` in ForwardLit, ShadowCaster, DepthOnly, DepthNormals and
  MotionVectors (and GBuffer if present); the URP asset's **LOD Cross Fade** controls whether variants are built.
- Include `URP/ShaderLibrary/LODCrossFade.hlsl`. Function `void LODFadeCrossFade(float4 positionCS)`: samples the
  global `_DitheringTexture` with a point-repeat sampler at `positionCS.xy * _DitheringTextureInvSize`, computes
  `d = unity_LODFade.x - CopySign(d, unity_LODFade.x)` and calls `clip(d)`. Call it in the fragment stage after surface
  data and before lighting, in **every** pass, so shadow and depth passes dither identically ([source][g-lodcf],
  [shadow pass][g-shadowcaster]).
- In the 17.6 source the function body is unconditional, so guard the call with `#ifdef LOD_FADE_CROSSFADE`; on master
  the body checks a constant inside.
- `unity_LODFade`: x is the fade in 0..1, y is x quantised to 16 levels ([shader variables][u-shadervars]). The LOD
  Group needs **Fade Mode = Cross Fade**; **Animate Cross-fading** (default) uses `LODGroup.crossFadeAnimationDuration`
  (one duration for all LODs); otherwise each LOD's **Fade Transition Width** ([doc][u-lodgroup]). SpeedTree8 also
  reads `LOD_FADE_PERCENTAGE` in the vertex stage (geometry fade); optional.
- With GPU Resident Drawer the fade falls back to static distance-based; for BRG draws the value is an 8-bit
  `LoadDOTSInstancedData_LODFade` ([2022.3 DOTS page][u-dots]); the shader code is unchanged.

#### B1.6 GPU instancing and DOTS instancing

- Classic instancing: `#pragma multi_compile_instancing` plus `#pragma instancing_options renderinglayer` (as Lit),
  `UNITY_VERTEX_INPUT_INSTANCE_ID` in the vertex input and the varyings, `UNITY_SETUP_INSTANCE_ID(input)` and
  `UNITY_TRANSFER_INSTANCE_ID(input, output)` in the vertex stage and `UNITY_SETUP_INSTANCE_ID` in the fragment stage.
- **DOTS instancing** (GPU Resident Drawer and BatchRendererGroup, [doc][u-dots]; 6000.6 version
  [here][u-dots-6]): `#pragma target 4.5` or higher, `#pragma multi_compile _ DOTS_INSTANCING_ON`, and at least one
  `UNITY_DOTS_INSTANCING_START(...)`/`END` block. URP's shortcut is `#include_with_pragmas
  "URP/ShaderLibrary/DOTS.hlsl"`, which emits the multi_compile and `#pragma target 4.5 DOTS_INSTANCING_ON` (3.5 on
  Android, WebGL non-WebGPU and UWP). `Core.hlsl` includes `UniversalDOTSInstancing.hlsl`, which declares the
  `BuiltinPropertyMetadata` block (object matrices, previous matrices, lightmap ST, SH...), so the "at least one block"
  rule is met with no extra code (inferred from source, no shader compiled: [U]).
- Material properties need `UNITY_DOTS_INSTANCING_START(MaterialPropertyMetadata)` (`UserPropertyMetadata` for custom
  user data) with `UNITY_DOTS_INSTANCED_PROP(type, name)` only if per-instance overrides are wanted; Lit declares all
  of its properties this way. Without overrides, properties fall back to the CBUFFER, so **declare none** and keep the
  CBUFFER unconditional (Lit's rule: do not `#ifdef` the CBUFFER, do `#ifdef UNITY_DOTS_INSTANCING_ENABLED` the usage).
- Per-instance wind phase and tint: from the object origin (translation of `UNITY_MATRIX_M`), not from a per-instance
  property, which would need the DOTS-override wiring and is excluded for property blocks.
- **GPU Resident Drawer requirements** ([6000.6 doc][u-grd]) [V]: Forward+ or Deferred+ only; compute-shader platforms,
  not OpenGL ES; Realtime Enlighten GI off; a MeshRenderer with no Proxy Volume or Anchor Override on its light probes
  and **no `MaterialPropertyBlock`**; default sorting layer and order; at most 128 materials; no `OnWillRenderObject`,
  `OnBecameVisible` or `OnBecameInvisible` callbacks; not under Animation or Animator; materials on a BRG-capable
  shader (DOTS instancing); **BatchRendererGroup Variants = Keep All**; SRP Batcher on.

#### B1.7 Motion vectors for vertex-animated geometry

([motion vectors][u-mv], [custom shader][u-mv-custom], [shader support][u-mv-support], [ObjectMotionVectors][g-motion])

- URP runs the pass only when TAA or motion blur asks for it; only opaque materials (alpha-clipped included).
- Since 2023.2 there is **no automatic fallback**: a shader without a `MotionVectors` pass gets camera-only motion
  vectors, so wind-moved trees ghost under TAA. `UsePass "Hidden/Universal Render Pipeline/ObjectMotionVectorFallback/
  MOTIONVECTORS"` only covers transform and skinned motion, not vertex animation.
- The pass draws an object when the active SubShader has a `MotionVectors` pass and the renderer's Motion Vectors mode
  is not "Camera Motion Only"; a stationary object is drawn only if the pass is **enabled on the material**
  (`material.SetShaderPassEnabled`; URP's `BaseShaderGUI` does it for its shaders; the default for a hand-written
  shader without a custom GUI is [U]; SpeedTree8 gates it on wind on/off).
- `ObjectMotionVectors.hlsl` takes the old position from `positionOld : TEXCOORD4` only when
  `unity_MotionVectorsParams.x == 1`, otherwise from the current position; the previous clip position is
  `_PrevViewProjMatrix * unity_MatrixPreviousM * prevPos`, the current one `_NonJitteredViewProjMatrix *
  unity_ObjectToWorld * position`; the output is `CalcNdcMotionVectorFromCsPositions` (in `MotionVectorsCommon.hlsl`).
  It ignores vertex wind.
- **Recipe for wind** (the way Shader Graph's own Time Based mode works: `Editor/ShaderGraph/Includes/
  MotionVectorPass.hlsl`, [source][g-sgmv]): re-run the same vertex deformation with the previous frame's time,
  `_LastTimeParameters.xyz` (previous t, sin t, cos t, declared in `UnityInput.hlsl`), and project with
  `_PrevViewProjMatrix * unity_MatrixPreviousM`. Write a custom MotionVectors pass that applies the wind function at
  the current and the previous time; use `LODFadeCrossFade` and the alpha clip in it too. Nothing gives previous-frame
  values of script-set globals; approximation: reuse the current gust parameters with the previous time [D].
- TAA on thin dithered, alpha-clipped leaves stays a quality risk even with correct vectors [D, judgement].

#### B1.8 Alpha clip and alpha-to-coverage in URP

- ShaderLab `AlphaToMask On` (or `AlphaToMask[_AlphaToMask]`); intended for MSAA, unpredictable without it, vegetation
  named as the use ([doc][u-a2m]). Lit has the property `_AlphaToMask` and the line `AlphaToMask[_AlphaToMask]`;
  `BaseShaderGUI` sets it to 1 when Surface = Opaque and Alpha Clipping is on; SpeedTree8 hard-codes `AlphaToMask On`
  ([Lit.shader][g-lit], [SpeedTree8][g-st8]).
- It is not "just `AlphaToMask On`". The global `_AlphaToMaskAvailable` is set by `DrawObjectsPass` to 1 only with
  MSAA samples above 1 and an opaque pass, read through `IsAlphaToMaskAvailable()`. `AlphaDiscard(alpha, cutoff,
  offset=0)` and `AlphaClip` (in `ShaderVariablesFunctions.hlsl`, [source][g-svf]) do the work under `_ALPHATEST_ON`:
  with A2C available they return a sharpened alpha (`SharpenAlphaStrict`, which uses `fwidth`) and clip only fully
  transparent pixels, otherwise `clip(alpha - cutoff)`; a zero cutoff forces alpha to 1. The forward pass then writes
  `color.a = OutputAlpha(color.a, IsSurfaceTypeTransparent())`.
- ShadowCaster, DepthOnly, DepthNormals and MotionVectors each call `Alpha(SampleAlbedoAlpha(...).a, _BaseColor,
  _Cutoff)` under `_ALPHATEST_ON`: use the same texture and cutoff in every pass.
- Mip coverage is a texture-importer setting (A3), not a shader matter.

#### B1.9 Depth priming and the depth prepass

([Universal Renderer asset][u-renderer]) **Depth Priming Mode**: Disabled, Auto (only if a depth prepass already
exists; not on Android, iOS, Apple TV) or Forced. With priming, a custom shader's opaque objects render invisible
unless it has `DepthOnly` and `DepthNormals` passes, and alpha-clipped shaders must clip in those passes too. Priming is
unsupported with deferred paths, MSAA, and TBDR mobile at runtime. A2C needs MSAA, so A2C and depth priming exclude
each other (derived from two docs: no single page says it).

#### B1.10 Meta pass

Needed only if vegetation should be lightmapped or contribute bounced light; trees on light probes skip it. The effect
of omitting it on a bake is [U]. Verdict: omit in v1.

### B2. Shader Graph in Unity 6

([Shader Graph 17.0 manual][u-sg-manual], package 17.0.4 for Unity 6; Lit reference for 6000.6 [V])

| Need | Shader Graph | Verdict |
| --- | --- | --- |
| Vertex position, normal, tangent override | Vertex context blocks Position, Normal, Tangent (object space) ([Custom Interpolators page][u-sg-ci]; Lit reference) | yes; the graph does not rotate the normal for you, we do it |
| Vertex colour | **Vertex Color** node, Vector4, usable in vertex and fragment ([node][u-sg-vc]) | yes |
| UV channels | **UV** node, channel UV0 to **UV7**, output Vector4: "four channels so you can use the remaining two ... to store custom mesh data" ([node][u-sg-uv]) | yes; glTF `TEXCOORD_n` is VEC2 only, so z and w arrive 0 |
| Custom Function node | type **File** (`.hlsl`) or String; the Name field omits the `_float`/`_half` suffix that the function in the file must carry; include guards and `//UNITY_SHADER_NO_UPGRADE`; textures arrive as `UnityTexture2D`/`UnitySamplerState`; globals declared in the file are not in `UnityPerMaterial` and are set only by `Shader.SetGlobal*`; guard URP calls with `UNIVERSAL_PIPELINE_CORE_INCLUDED` and `SHADERGRAPH_PREVIEW` ([node][u-sg-cf]) | yes; that is how the shared include is reused. In the Vertex context: likely, [U] |
| Custom interpolators | a **Custom Interpolator** block in Vertex, read by a node in Fragment; 32 channels (4 floats each) with a configurable warning and error threshold in Project Settings; hardware limits can be lower ([page][u-sg-ci]) | yes, for passing pivot, phase and wind to the fragment |
| Keywords | Boolean and Enum; default definition **Shader Feature**, **Multi Compile** optional; no dynamic branching; a stripped variant renders pink at runtime ([concepts][u-sg-kw]) | yes; scope Global or Local [U: parameter page not read] |
| Properties | Float, Vector2 to Vector4, Color, Boolean, Texture2D, **Texture2DArray**, Texture3D, Cubemap, Virtual Texture, Matrix2 to 4; **no array property**; scope **Global** (script only), **Per Material**, **Hybrid Per Instance** (same as Per Material unless DOTS instancing) ([types][u-sg-pt]) | strip bounds therefore need a texture; Global scope is the route to read wind |
| LOD cross-fade | Lit target has an explicit **Supports LOD Cross Fade** checkbox; the changelog says all URP shaders support mesh LOD cross-fade via `UniversalRenderPipelineAsset.lodCrossFadeDitheringType` ([Lit reference][u-sg-lit]) | yes |
| DOTS / Resident Drawer | "Shader Graphs and shaders that Unity provides in URP and HDRP support DOTS Instancing" ([DOTS doc][u-dots]); no graph checkbox; per-instance data through Hybrid Per Instance scope | yes |
| Alpha clip, two sided, shadows | Graph Settings: Surface Type, Blending, **Render Face** (Front, Back, Both), Depth Write/Test, **Alpha Clipping**, **Cast Shadows**, **Receive Shadows**, **Fragment Normal Space** (Tangent, Object, World) ([Lit reference][u-sg-lit]) | yes |
| Alpha-to-coverage | **not in the Lit target's settings list** | HLSL-only |
| Motion vectors | **Additional Motion Vectors**: None, Time Based, Custom. Time Based runs the vertex subgraph twice with current and previous Time and "works only for animation driven purely by Time plus parameters that do not change between frames", which a script-driven wind gust violates; Custom takes a per-vertex object-space offset from the previous frame ([shader support][u-mv-support]) | wind with global-driven gusts: use Custom, or leave motion vectors off in the graph; real motion vectors stay in the HLSL shader |
| Time | Time node, used in the Time Based mode | yes |
| Normal rotation in the vertex stage | by hand, in the include | yes |

**Realistic ways to ship a Shader Graph.** The `.shadergraph` file is multi-object JSON read by the MultiJson framework
into `GraphData`; `GraphData` is not part of the public `UnityEditor.ShaderGraph` namespace in 17.0 (only controls,
`GroupData`, `RedirectNode`, `TextUtil`, `NeededTransform`, `IControl`, `IMaySupportVFX`: [API][u-sg-api]); a
third-party MCP tool generates Lit and Unlit graphs from code ([glama listing][glama-sg]), so generation works through
internal API but breaks across versions.

| Option | Pros | Cons |
| --- | --- | --- |
| A. Ship the `.hlsl` include plus a written node recipe | stable across versions; diffs well; the HLSL is the real logic | the user builds the graph |
| B. Author the graph once in Unity and commit `.shadergraph` + `.meta` | a working, viewable asset | tied to the Shader Graph version; needs a Unity session; JSON churn |
| C. Generate it by an editor script | reproducible from the repo | internal API (`GraphData`, MultiJson); breaks across versions |
| D. Hand-write the JSON | none | fragile; unverified as workable |
| E. Pre-built Sub Graph wrapping the Custom Function nodes | one node to drag into a user's graph | same authoring cost as B |

Recommendation [D]: **A plus E, with B for the full graph** (authored in a Unity session by the owner or by Claude with
the Unity MCP). A hand-written ShaderLab `.shader` cannot be called from a graph; only `.hlsl` functions can, through
the Custom Function node. So the include must be written as plain functions (no pass structure) from the start.

### B3. Importing into Unity: LOD groups, glTFast, sidecar, channels

- **FBX importer LOD naming.** Mesh names ending `_LOD<n>` (n from 0; `_LOD0` is the most detailed; names must
  increment; a Billboard LOD takes the highest number) become an LOD Group ([LOD manual, 2019.1][u-lod-manual]: old
  page, no newer equivalent found). A missing `_LOD0` gives "Inconsistent LOD naming" ([forum][u-lod-forum]). Default
  screen-size thresholds are not documented there [U]; set them with `LODGroup.SetLODs(LOD[])`, which replaces all
  existing LODs ([API][u-setlods]). `ModelImporter.generateMeshLods` / `maximumMeshLod` are a separate automatic mesh
  LOD feature, not this convention.
- **glTFast 6.20** ([features][gltfast-features]): it does **not** build an LOD Group ([issue #343][gltfast-343]);
  `MSFT_lod` is under "Not investigated yet" (UnityGLTF supports `MSFT_lods`, [issue][unitygltf-851]). A multi-mesh scene
  imports as a node hierarchy, so LOD meshes arrive as children to be grouped by us.
  - UV sets: "up to eight UV sets can be imported, but Unity glTFast shaders only support two"; a custom shader can read
    UV1 and UV2 [V].
  - Accessor types: `TEXCOORD_n` is **VEC2**; `COLOR_n` is VEC3 or VEC4; viewers must support at least two UV sets and
    one colour set; `COLOR_n` is a "linear multiplier" clamped to 0..1 ([glTF 2.0 spec][gltf-spec]) [V].
  - Colour space of imported vertex colours (does glTFast convert to sRGB?) is **[U]**; our data lives in `COLOR_0`, so
    test with known values.
  - `extras`: via the add-on API (`ImportAddonRegistry.RegisterImportAddon`, subclass `ImportAddon<T>`), the Newtonsoft
    variant `GLTFast.Newtonsoft.GltfImport` (needs `com.unity.nuget.newtonsoft-json`), hook
    `GameObjectInstantiator.NodeCreated` and read `GetSourceRoot().Nodes[i]` as `GLTFast.Newtonsoft.Schema.Node` then
    `.extras`; the assembly definition references `glTFast` and `glTFast.Newtonsoft` ([custom extras][gltfast-extras]).
    Whether the add-on hooks into the editor ScriptedImporter path is [U] (the documented example is runtime).
  - Other hooks: `ImportSettings`, `IMaterialGenerator`, `IInstantiator`/`GameObjectInstantiator`
    ([runtime import][gltfast-runtime]). Editor import is a `ScriptedImporter` registered as default for `.gltf`/`.glb`;
    the define `GLTFAST_FORCE_DEFAULT_IMPORTER_OFF` demotes it ([editor import][gltfast-editor]).
- **AssetPostprocessor.** `OnPostprocessModel(GameObject)` runs before the final prefab is created; those objects exist
  only during the import, so references to imported meshes become invalid afterwards. Adding an `LODGroup` and
  assigning materials inside it is the intended use; reading `<name>_export.json` from disk is plain `System.IO`
  ([API][u-postprocess]). Override `GetVersion()` and bump it when behaviour changes. For GLB, the simplest robust
  route [D]: a `ScriptedImporter`-independent **editor menu/post-import step** that opens the imported prefab, reads the
  sidecar, builds the `LODGroup` from the children named `_LOD<n>`, assigns the materials and saves the prefab, instead
  of trying to hook glTFast's importer.
- **FBX importer channels** ([model tab][u-fbx-model], [`ModelImporter`][u-modelimporter]): `importVertexColors` on by
  default; `importUVs` imports TexCoord0 to TexCoord7 (up to eight channels); `weldVertices` (on) welds only if UVs,
  normals, tangents and colour all match; `keepQuads`; `meshCompression` lowers precision using the mesh bounds, a risk
  for pivot positions in a UV channel: **keep it Off for wind meshes**; `optimizeMeshPolygons/Vertices` are harmless;
  `indexFormat` Auto splits at 64k vertices. FBX UV component count (2, 3 or 4) and whether FBX vertex colours are
  treated as sRGB or linear are [U]. `engine-data.md` records that the FBX path was checked on 6000.6 with the pivot in
  `uv2` and `uv3`.
- Material side: the sidecar lists texture sets and the leaf `alpha_cutoff`; the helper creates materials of the
  AskrGarden shaders, sets the textures, and turns on **Preserve Coverage** with that cutoff on the leaf texture
  (A3).

### B4. Wind formula set for treegen's data [D]

Everything in this section is **our design**, assembled from the published concepts in A1 (GPU Gems 3 waves and
bending, Horizon's hierarchy and distance fade, Book of the Dead's pivot hierarchy). The numbers are starting values to
tune visually, not published constants, except where a source is named.

Inputs per vertex: `f = COLOR_0.r`, `p = COLOR_0.g`, `b = COLOR_0.b`, `ao = COLOR_0.a`; pivot `P = (uv1.x, uv1.y,
uv2.x)` object space metres; level `L = uv2.y` (0 trunk, 1 deepest). Y up. Do the rotations in world space after
`TransformObjectToWorld` so that instance rotation and scale are respected, then transform back where needed.

**Globals** (set by `AskrWind`, or defaults in the material): `_WindDir` (unit vector in xz), `_WindStrength s` 0..1,
`_GustScale` (m, 40), `_GustSpeed` (m/s, 6), `_GustAmount` 0..1 (0.5), `_FadeStart`/`_FadeEnd` (m, `_FadeEnd` = the
impostor switch distance). Per material: `_SwayAmp`, `_SwayFreq`, `_BranchAmp`, `_BranchFreq`, `_FlutterAmp`,
`_FlutterFreq`, `_TreeHeight` (from `height_m` in the sidecar), per-layer on/off keywords.

**Per instance** (identical for every vertex of an instance, from the world position `o` of the object origin):

```
ph0 = frac(dot(o.xz, (0.371, 0.613)))                    // instance phase, also the colour-variation hash
k   = 2*pi / _GustScale
g   = 0.5 + 0.5*(0.6*sin(dot(o.xz, Wd)*k - t*_GustSpeed*k)
                 + 0.4*sin(dot(o.xz, perp(Wd))*k*1.7 - t*_GustSpeed*k*0.7 + 1.3))
wl  = s * lerp(1, 2*g, _GustAmount)                      // local wind, 0..about 2
Fd  = 1 - smoothstep(_FadeStart, _FadeEnd, dist)         // bend and sway fade
Ff  = 1 - smoothstep(0.5*_FadeStart, 0.5*_FadeEnd, dist) // flutter fades earlier
```

`SmoothTriangle(x) = SmoothCurve(abs(frac(x+0.5)*2-1))`, `SmoothCurve(x) = x*x*(3-2x)` are the GPU Gems 3 waves
(Listing 16-1) [V].

**Layer 1, flutter** (high frequency, per leaf; GPU Gems 3 "detail bending" with its frequencies 1.975 and 0.793 [V]):
```
a = SmoothTriangle(t*_FlutterFreq*1.975 + p + ph0)
c = SmoothTriangle(t*_FlutterFreq*0.793 + p*1.7 + ph0)
pos += f * _FlutterAmp * wl * Ff * (a*N_obj + 0.5*c*Y)   // along the vertex normal, plus a small vertical term
```
Defaults: `_FlutterAmp` 0.03 m (range 0 to 0.1), `_FlutterFreq` 2.5 Hz (1 to 5).

**Layer 2, branch bend** (rigid rotation about the stem pivot, Horizon "branch" and Book of the Dead "hierarchy pivot"):
```
Wb  = normalize(lerp(Wd3, perp3(Wd3), 0.35*sin(2*pi*p)))      // per-stem direction jitter
w2  = 0.6 + 0.4*SmoothTriangle(t*_BranchFreq*(1 + 0.8*L) + p + ph0)
thb = _BranchAmp * wl * Fd * b*b * w2                          // radians
pos = P + Rodrigues(normalize(cross(Y, Wb)), thb) * (pos - P)
```
Defaults: `_BranchAmp` about 12 degrees at `wl` = 1 (range 0 to 25), `_BranchFreq` 0.6 Hz (0.3 to 1.2). The `b*b`
response is our choice (GPU Gems uses `(x+1)^2` on height, Horizon a soft-clamp ramp: the same family). Frequency
rising with level follows the SpeedTree rule global < branch < leaf (`realtime-rendering.md` 1.2).

**Layer 3, main sway** (rigid rotation about the base, applied last so it carries the whole chain):
```
h   = saturate(pos.y / _TreeHeight)
thm = _SwayAmp * wl * Fd * h * (0.75 + 0.25*sin(2*pi*(_SwayFreq*t + ph0)))
pos = Rodrigues(normalize(cross(Y, Wd3)), thm) * pos
```
Defaults: `_SwayAmp` about 3 degrees at the crown top (0 to 8), `_SwayFreq` 0.25 Hz. The angle grows with height, so the
bend curves, and a rotation keeps lengths, which is the Crysis rescale done by construction.

**Normals**: `n = R_main(R_branch(n))`, no flutter term (rationale in A1). **Previous-frame pass**: evaluate with
`t_prev = _LastTimeParameters.x` (B1.7).

**Parent-inheritance gap [U, needs a visual check].** A child stem's vertices know only their own pivot, and `b` is 0 at
the child's base, so the child rotates about its own base and does not follow its parent's bend: the join can separate.
Mitigations in order: keep angles small; scale `_BranchAmp` down with `L`; or add a cheap *attachment term* that
translates the whole child stem by the parent-level motion evaluated at the pivot, weighted by the pivot's horizontal
distance from the trunk axis over the crown radius (Horizon's "distance to trunk", [V]): `pos += Wb * wl * Fd * _BranchAmp
* w2 * smoothstep(0,1, |P.xz|/R_crown)^2 * length_scale`. Use the debug views to judge it. If it is not enough, the
exporter would have to write the parent's weight per vertex (owner question 5).

**Grass and cards without pivots** [D]: only layer 1 and a large-scale sine at the object centre (Horizon's grass
recipe in concept), bend from card height `v^2`, no hierarchy, plus camera tilt and ground hugging later.

**`AskrWind` component** [D]: a `MonoBehaviour` with a mode (Artificial, or From WindZone), a reference to an optional
`WindZone`, and the values of the globals above; each frame it calls `Shader.SetGlobalVector/Float` with fixed property
IDs. From WindZone: direction = the zone's transform forward [U: not documented]; `windMain` to strength (scaled by a
tunable), `windTurbulence` to gust amount, `windPulseMagnitude` and `windPulseFrequency` to a slow gust modulation;
Spherical zones weight by distance to the camera or the object (done on the CPU, one zone only in v1). Globals are
`SetGlobal*` values outside `UnityPerMaterial`, which keeps the SRP Batcher and GPU Resident Drawer working; in Shader
Graph use Properties with scope **Global** (B2).

### B5. Impostor shader brief

Port, with these names, from `web/src/impostor.ts` into one `AskrImpostor.hlsl` (functions only):
`GridDir(ij)`, `EncodeDir(d)`, `ViewBlend(g)` (three frames and weights), `FrameBasis(d)`, `FrameSample(cell, ro, rd)`
(virtual projection with the 0.05 divisor clamp, then one parallax step), `StripEdges(frame, row)` (reads the strips
texture).

- **Card**: the exported card (8 strips, 16 triangles) with UV1 as card-local (0..1, v from the top) and the strip
  row/side in the vertex stage; the vertex shader moves the edge of each strip to the union of the three frames' bounds
  widened by 1/32, with the roll handling and the silhouette-circle intersection described in `impostors-kvyverse.md`,
  and billboards the card to face the camera around the centre (`centre`, `radius` from the sidecar; the editor uses
  1.25 R so a perspective sphere fits [V in `impostor.ts`]).
- **Fragment**: ray from the card point to the camera; `encodeDir(-rd)`; per frame: virtual projection, parallax (shifts
  by `off*(0.5 - depth)`, mip from the unshifted uv), coverage-weighted blend of colour and normal, alpha test 0.5.
  No mipmaps on the atlases in the editor ("mips would bleed neighbouring frames"): in Unity either disable mips or
  keep padding and use a clamped LOD; decide with a test.
- **Lighting** as A7; **shadows** receive in v1; **LOD fade** via `LODFadeCrossFade` in every pass; **ShadowCaster /
  DepthOnly / DepthNormals** passes: the card with the nearest frame only (no blend, no parallax).
- **Quality tiers** as A7. **SRP Batcher**: the atlases and the strips texture are textures (outside the CBUFFER);
  centre, radius, grid, frame size, layout and tier are in `UnityPerMaterial`. No arrays.
- **Impostor handling in the LOD Group** by the import helper: the card as the last LOD at the suggested screen size.

### B6. Unreal 5 (docs 5.9; Python API checked on 5.8)

- **Wind in materials**: A1. For distance fade use `world_position_offset_disable_distance` and
  `evaluate_world_position_offset` on `StaticMeshComponent`; `world_position_offset_writes_velocity` controls whether
  WPO writes velocity (off when the WPO is static) ([API][ue-smc]) [V]. The Material property **Max World Position
  Offset Displacement** pads bounds and culling (0 = no clamp, no padding) ([material properties][ue-matprops]) [V].
  How the previous-frame WPO is computed is [U]. Helper functions: `RotateAboutWorldAxis_cheap`, `PivotAxis`,
  `ObjectPivotPoint` ([WPO functions][ue-wpo] [V]).
- **Pivot Painter 2.0** bakes pivots and hierarchy into textures on one UV channel (4 levels, 30,000 elements), needs
  3ds Max, and `PivotPainter2FoliageShader` can animate normals ([PP2][pp2], [functions][ue-pp2mf]); the exact 2.0
  function names are [U]. We store the pivot per vertex instead.
- **Leaves**: shading model **Two Sided Foliage** (transmission through leaves), Subsurface and Subsurface Profile exist;
  Blend Mode Masked with `Opacity Mask Clip Value`; `Dithered LOD Transition` per material; `Dither Opacity Mask`
  works with TAA ([material properties][ue-matprops] [V]).
- **Nanite foliage** (5.9, still Experimental, [doc][ue-nanite] [V]): assemblies, voxels, skinning wind; Epic calls
  alpha masking and WPO wind the old way for this pipeline; voxels write their normal statistics into vertex-colour
  alpha, overriding AO, so a future Unreal profile must also carry AO outside `COLOR_0.a` (already noted in
  `engine-data.md`). If Nanite foliage matures, the mesh LOD chain becomes optional (export one high LOD + the impostor):
  open question.
- **Impostors**: Ryan Brucks' ImpostorBaker ([repo][ue-impbaker], [80.lv][80lv-imp]) is UE4-era; its material function
  names were not read [U]. We would bake with our own baker and ship `M_AskrImpostor`.
- **Shipping materials as text**: Python editor scripting with `unreal.MaterialEditingLibrary`
  (`create_material_expression`, `create_material_expression_in_function`, `connect_material_expressions`,
  `connect_material_property`, `layout_material_expressions`, `recompile_material`, the `set_material_instance_*`
  setters; argument lists not read) ([API][ue-mel]) [V names]. A `.uasset` is binary and engine-version-bound
  [background]. The clipboard T3D text of the material editor (`Begin Object Class=...`) is only forum/community
  evidence ([forum][ue-t3d]) and is **not an official, documented shipping format**: avoid. Recommendation: the Python
  route, as the `unreal-materials` item already suggests.
- **FBX import** ([options][ue-fbx-opts]): `Vertex Color Import Option` (Replace, Ignore, Override), `Vertex Override
  Color`, `Import Mesh LODs`, `Normal Import Method` (Compute, Import Normals, Import Normals and Tangents), `Normal
  Generation Method`, `Remove Degenerates`, `Build Adjacency Buffer`; multiple UV sets are supported ([FBX static mesh
  pipeline][ue-fbx-pipe]; "up to 8" is [U]); LOD import needs the "Import LODs" option, and the `Name_LOD1` naming is
  confirmed only by tutorials and forums, not the docs ([forum][ue-lod-forum]) [U]. Pivots in metres in UV1/UV2 lose
  precision in half-float UVs: the Interchange build options **Use Full Precision UVs** and **Use Backwards Compatible
  F16Trunc UVs** exist ([Interchange reference][ue-interchange]) [V names]; enable full-precision UVs for these
  meshes. Whether the Interchange glTF importer keeps `COLOR_0` and UV channels beyond the first is [U]; Epic's glTF
  exporter note confirms vertex colours multiply the base colour in glTF ([doc][ue-gltf-exp] [V]), the same viewer
  tint noted in `engine-data.md`. `Build Nanite` default: [U].

### B7. Godot 4 (docs `stable` is 4.7)

- **What the glTF importer keeps** ([`gltf_document.cpp`][godot-gltf] on master [V]): `TEXCOORD_0` to `UV`;
  `TEXCOORD_1` to `UV2`; `COLOR_0` to `COLOR` with no colour-space conversion in the vertex path (a forum claim that
  Godot converts vertex colours to sRGB, [thread][godot-forum-attr], I could not see in the code: [U], test in the
  editor); **`TEXCOORD_2` survives**: the importer loops `custom_i` 0 to 3, first looking for a `_CUSTOM<i>` attribute,
  else reading `TEXCOORD_(2+2i)` and `TEXCOORD_(3+2i)`. Our `TEXCOORD_2` (pivot z, level) therefore arrives as
  `CUSTOM0.xy` stored as `ARRAY_CUSTOM_RG_FLOAT` (full float); `.zw` are absent without a `TEXCOORD_3`. Custom
  attributes named `_FOO` are not imported except `_CUSTOM0..3`. Shader mapping: `CUSTOM0.xy` = UV3, `.zw` = UV4,
  `CUSTOM1` = UV5/6, `CUSTOM2` = UV7/8, `CUSTOM3` raw; `COLOR` is "limited to 0..1, 8 bits per channel" ([spatial
  shader][godot-spatial] [V]), which is fine for flutter, phase, bend and AO. Open proposal for custom attributes:
  [#10892][godot-prop]; a forum thread confirms the UV-to-CUSTOM trick ([thread][godot-forum-custom]).
- **Importer tint** (corrects `godot-shaders`): the importer sets `FLAG_ALBEDO_FROM_VERTEX_COLOR` on the
  `StandardMaterial3D` it creates when `COLOR_0` exists, but a `ShaderMaterial` replaces those materials, so the tint
  disappears when the post-import script assigns our shaders.
- **Extras**: `node`, `mesh` and `material` extras are stored with `set_meta("extras", dict)`, so
  `extras.treegen` on a node or mesh is readable in an `EditorScenePostImport` as `get_meta("extras")` ([source][godot-gltf]
  [V]); scene-level or asset-level extras not seen: [U]. `GLTFDocumentExtension` (`_import_node`,
  `_parse_node_extensions`) is the documented alternative ([import configuration][godot-import-conf]). The post-import
  contract: `_post_import(scene)` returns the scene. Name suffixes (`-noimp`, `-col`, `-colonly`, `-vcol`, `-alpha`)
  exist, but **no LOD suffix** ([node types][godot-node-types]), so `_LOD<n>` is handled by our script.
- **Spatial shader capabilities** ([spatial shader][godot-spatial] [V]): render modes `alpha_to_coverage`,
  `alpha_to_coverage_and_one`, `depth_prepass_alpha`, `depth_draw_opaque/always/never`, `cull_disabled`,
  `diffuse_burley`, `diffuse_lambert_wrap`, `specular_schlick_ggx`, `specular_disabled`, `vertex_lighting`,
  `skip_vertex_transform`, `world_vertex_coords`, `shadows_disabled`, `ambient_light_disabled`, `fog_disabled`.
  Fragment outputs `ALPHA_SCISSOR_THRESHOLD`, `ALPHA_HASH_SCALE`, `ALPHA_ANTIALIASING_EDGE` and
  `ALPHA_TEXTURE_COORDINATE` (both need `alpha_to_coverage`), `BACKLIGHT` (a cheaper approximation of subsurface),
  `SSS_STRENGTH`, `SSS_TRANSMITTANCE_COLOR/DEPTH/BOOST`, `AO`, `AO_LIGHT_AFFECT`, `ROUGHNESS`, `SPECULAR`, `RIM`, `DEPTH`
  (if written on any branch, write it on all). `FRONT_FACING` is a bool in `fragment()`; flip `NORMAL` when false under
  `cull_disabled`. `IN_SHADOW_PASS` lets leaves use a different alpha rule in shadow maps. Vertex built-ins: `VERTEX`,
  `NORMAL`, `TANGENT`, `UV`, `UV2`, `COLOR`, `CUSTOM0..3`, `MODEL_MATRIX`, `MODEL_NORMAL_MATRIX`, `NODE_POSITION_WORLD`,
  `CAMERA_POSITION_WORLD`, `INSTANCE_CUSTOM`, `INSTANCE_ID`, `TIME`. Gotchas: `fragment()` sees only `UV`, `UV2`,
  `COLOR`, so copy `CUSTOM0` into a `varying` in `vertex()`; `TIME` rolls over every 3600 s by default; vertex changes
  apply in the shadow pass, so wind shows in shadows.
- **Globals and instance uniforms** ([shading language][godot-lang] [V]): `global uniform vec4 x;` must already exist
  in **Project Settings > Shader Globals** or compilation fails (names are case-sensitive; defaults in the shader are
  ignored); set with `RenderingServer.global_shader_parameter_set`; do not read back with `_get` (stalls the render
  thread); add or remove at runtime with `_add`/`_remove` (slower). So the wind uniforms need a Shader Globals entry per
  name, created by an `EditorPlugin` or a documented manual step. `instance uniform` per `GeometryInstance3D` via
  `set_instance_shader_parameter`: no textures or arrays, about 16 per shader maximum; inside a MultiMesh use
  `INSTANCE_CUSTOM` ([U] beyond the built-in table).
- **`.gdshaderinc`** ([preprocessor][godot-pre] [V]): only `.gdshaderinc` can be included (not `.gdshader`); relative
  paths only in file-based shaders; includes nest (depth limit 25, no cycles); redefining functions or macros is an
  error, so prefix names; the editor may flag false errors in includes used inside function bodies. The preprocessor
  has `#define #undef #if #elif #ifdef #ifndef #else #endif #error #include #pragma`, and since 4.4 the defines
  `CURRENT_RENDERER`, `RENDERER_COMPATIBILITY`, `RENDERER_MOBILE`, `RENDERER_FORWARD_PLUS`, so one include can carry the
  Unity maths with the same names and branch per renderer. Whether `CUSTOM0` works in the Compatibility renderer: [U].
- **LOD**: `visibility_range_begin/end` with margins and `visibility_range_fade_mode` (Disabled = hysteresis, no blend,
  cheapest; Self; Dependencies); distance is to the AABB centre; Self and Dependencies use alpha blending and force
  the transparent path during the fade; `visibility_parent` supports HLOD ([visibility ranges][godot-vis]) [V]. **Godot
  has no dithered LOD cross-fade**; the docs show two materials with `BaseMaterial3D` Distance Fade "Object Dither", and
  a custom shader can do its own distance-hash `discard`. Automatic mesh LOD (meshoptimizer, "Generate LODs" on import,
  screen-space `Threshold Pixels`, `lod_bias`; all instances of a MultiMesh share one LOD; warns about skinned meshes)
  ([mesh LOD][godot-meshlod]) [V]: leaf cards are what decimation damages, so keep our own chain and turn the auto
  LODs off per mesh in the import script [U].

## C. Feature table

Value: how much it improves the picture. Cost: runtime cost, authoring and maintenance. U = Unity URP, R = Unreal 5,
G = Godot 4. Verdict: **1** = first version, **L** = later, **N** = no.

| Feature | Visual value | Cost | Engines | Verdict |
| --- | --- | --- | --- | --- |
| Wind: whole-plant sway | high | low (about 15 ALU) | U R G | 1 |
| Wind: branch bend about the exported pivot | high | medium (about 35 ALU) | U R G | 1 |
| Wind: leaf flutter with phase | high | low | U R G | 1 |
| Wind: travelling gusts, two sines of the object origin | medium | very low | U R G | 1 |
| Wind: gust from a scrolling noise texture | medium | vertex fetch, a texture | U R G | L |
| Wind: distance fade, zero before the impostor | high (hides the pop) | very low | U R G | 1 |
| Wind: normal rotation for sway and branch (keyword) | low to medium | low | U R G | 1 (keyword, off at LOD1+) |
| Wind: parent-attachment term (child follows parent) | medium, risk of separation without it | low | U R G | 1 if the visual check fails, else L |
| `AskrWind` component, artificial wind | needed | trivial | U (R: MPC; G: Shader Globals) | 1 |
| Bridge from `WindZone` | convenience | trivial | U | 1 |
| Wind interaction (pushers or global texture) | medium on grass | low to medium | U R G | L |
| Two-sided leaves, flipped view-space normal | high | trivial | U R G | 1 |
| Translucency, Frostbite-style (power, distortion, thickness) | high | about 15 ALU | U (R, G native) | 1 |
| Wrapped diffuse / light wrap fallback | medium | trivial | U R G | 1 |
| Colour variation: `tint_mask` plus per-instance hash | high | trivial | U R G | 1 |
| AO from `COLOR_0.a` into ambient, strength control | medium | trivial | U G (R: not in alpha for Nanite) | 1 |
| Specular and roughness trims, normal strength | medium | trivial | U R G | 1 |
| Season tint hook | medium | trivial | U R G | L (`seasons`) |
| Specular anti-aliasing from derivatives | low | low | U R G | N |
| Bark triplanar / trunk-to-ground blend | low to medium | medium | U R G | L |
| Alpha test + coverage-preserving mips (importer setting) | high | very low | U R G | 1 |
| Alpha-to-coverage keyword with URP `AlphaDiscard` | high with MSAA | MSAA cost | U G (R: TAA instead) | 1 as keyword, off by default |
| Hashed alpha | medium | about +0.1 to +0.3 ms desktop (paper) | U R G | L |
| Depth pre-pass | low for us | double vertex work | U R G | N |
| LOD cross-fade (dither) in all passes | high | low | U R (G: none, custom) | 1 |
| Cutout shadow caster with wind and cross-fade | high | low | U R G | 1 |
| Shadow proxy meshes (`_Shadow`) | medium | export work | U R G | L (`rt-and-shadow-proxies`) |
| Grass mode: card-height wind, up normals, ground blend | high | low | U R G | 1 (basic), L (camera tilt, ground hugging) |
| Motion vectors pass with wind (re-evaluated at previous time) | medium (TAA) | medium | U (R: automatic) | 1 for HLSL, none in Shader Graph |
| SRP Batcher / DOTS instancing variants (GPU Resident Drawer) | high at scale | trivial if planned early | U | 1 |
| Forward+ and Deferred+ (`_CLUSTER_LIGHT_LOOP`) | needed | trivial via `UniversalFragmentPBR` | U | 1 |
| GBuffer pass (full Deferred) | medium | medium | U | L |
| Meta pass (lightmapped vegetation) | low | low | U | L |
| Debug views (pivot, level, wind weights) | high for tuning | low | U (editor already does) | 1 |
| Impostor: 3-frame blend, virtual projection, parallax step | high | medium | U R G | 1 |
| Impostor: per-view strips from the strips texture | medium (overdraw) | vertex fetch | U R G | 1 |
| Impostor: lighting from baked normals | high | low | U R G | 1 |
| Impostor: receive shadows (position from depth) | medium | low | U R G | 1 |
| Impostor: cast shadow (card facing the light) | medium | medium | U R G | L |
| Impostor: depth write for intersections | low to medium | early-Z loss, TAA smear | U R G | N |
| Impostor: distance quality tiers | medium | low | U R G | 1 |
| Impostor: "strips" count slider | none for performance | complexity | U | N (second 2-triangle card instead) |
| Impostor: translucency from the mask atlas | low | low | U R G | L |
| Shader Graph version (Custom Function nodes on the include) | high for users | authoring session | U | 1, without A2C and without wind motion vectors |
| Import helper: LODGroup + materials from the sidecar | essential | editor script | U (R: Python; G: post-import) | 1 |
| Nanite foliage profile, Pivot Painter data | medium on Unreal | export work | R | N for now |
| Built-in pipeline and HDRP | audience | large | U | N (URP only) |

### Recommended first version per engine

- **Unity 6 URP (do first).** One hand-written shader `AskrGarden/Vegetation` (trees, bushes, a grass mode keyword) and
  one `AskrGarden/Impostor`, both on shared `.hlsl` includes. Passes: ForwardLit, ShadowCaster, DepthOnly,
  DepthNormals, MotionVectors. SRP Batcher and DOTS-instancing clean, no property blocks, wind through globals set by
  `AskrWind`, `LOD_FADE_CROSSFADE` everywhere, A2C as an optional keyword, Forward+ through `UniversalFragmentPBR`. A
  Shader Graph with the same look built from the Custom Function nodes, without A2C and without motion vectors. An
  import helper that builds the `LODGroup`, the materials and the coverage-preserving mips from the sidecar.
- **Unreal 5.** After Unity: a Python script that builds `MF_AskrWind` (WPO from the vertex layout with an MPC),
  `M_AskrBark`, `M_AskrLeaves` (Two Sided Foliage, masked, dithered LOD transition), `M_AskrImpostor`; import guide with
  full-precision UVs and AO outside vertex alpha for Nanite.
- **Godot 4.** After Unity: `askr_wind.gdshaderinc` shared by `askr_bark`, `askr_leaves` (`alpha_scissor`, `FRONT_FACING`
  flip, `BACKLIGHT`) and `askr_impostor`; wind uniforms as Shader Globals (an `EditorPlugin` adds them); data read from
  `COLOR`, `UV2` and `CUSTOM0.xy`; an `EditorScenePostImport` script building `visibility_range` LODs and the impostor
  node from `extras.treegen`; own dither if a cross-fade is wanted.

### Corrections this study makes to earlier documents

- `knowledge/research/realtime-rendering.md` 1.4: Horizon's vegetation talk is now readable and verified (slides at
  [GDC Vault][hzd]); the "unverified summary" label no longer applies.
- `knowledge/roadmap/pending/godot-shaders`: the importer does not break the wind data; `TEXCOORD_2` arrives as
  `CUSTOM0.xy`; the vertex-colour albedo multiplication applies only to importer-made `StandardMaterial3D`; wind
  uniforms need Project Settings > Shader Globals entries.
- `knowledge/roadmap/pending/unreal-materials`: the Wind Actor route is stale; plan an MPC fed by Blueprint or Python.
- `knowledge/roadmap/in-validation/unity-impostor-shader`: the strip-bounds texture is already produced
  (`<name>_Impostor_Strips.png`); the strips slider is not worth building; GPU Resident Drawer lists Deferred+ as well
  as Forward+ in 6000.6.

### Open questions for the owner

1. **Pipelines and hardware**: URP only for v1 is the proposal; is mobile or WebGL needed in the first release? It
   decides the keyword set, whether A2C and the vertex-stage strip fetch are allowed, and the tier defaults.
2. **Resident Drawer in the target project**: is GPU Resident Drawer (and therefore Forward+ or Deferred+) used in
   Driver2Driving? It forces the DOTS-instancing variants and the no-property-block rule; if it is not, the DOTS
   support still costs almost nothing, but it could be dropped from the validation checklist.
3. **Temporal anti-aliasing and MSAA**: which does the project use? TAA makes the MotionVectors pass matter; MSAA makes
   A2C possible and rules out depth priming.
4. **One shader with modes or two**: the study proposes one `Vegetation` shader with a grass-mode keyword; grass in
   large numbers may justify a separate lean shader later.
5. **More exported data?** The branch pivot layout has a parent-inheritance gap (B4). Options: a parent weight per
   vertex, the tree height in `<name>_export.json` (already there as `height_m`), a per-card bend weight for grass,
   leaf thickness. Any change is a format and `engine-data.md` change.
6. **Package form**: a folder to copy into `Assets/` or a UPM package; and for the Shader Graph, is a graph authored in
   a Unity session (option B) acceptable as a committed binary-like asset?
7. **Wind in the sidecar**: should `<name>_export.json` carry default wind parameters per species (sway, branch and
   flutter amplitudes) so the import helper can set them, or are they user choices?
8. **Impostor shadow casting and depth write**: confirm "receive only, no depth write" for the first version.
9. **Interaction (pushers) and terrain/detail hand-off for grass**: later, or part of the first version?
10. **Unreal and Godot installs**: the research is from documentation only; checking the materials and shaders needs an
    Unreal editor (large) and a Godot editor (small) and the owner's yes.

### What stayed unverified (summary)

WindZone direction via the transform; whether Unity sets `_Wind*` globals for custom shaders; default `_LOD<n>` screen
sizes; vertex-colour colour space in glTFast and in the FBX importer; FBX UV component count; Custom Function nodes in
the Vertex context; vertex-texture fetch on mobile and WebGL; Shader Graph keyword scope; add-on hooks for the glTFast
editor importer; default enabled state of the `MotionVectors` pass for a shader without custom GUI; STP and motion
vectors; whether `UniversalForwardOnly` is drawn by a Forward renderer; `SV_DepthGreaterEqual` under reversed-Z;
mobile and WebGL alpha costs (Mali forward pixel kill, WebGL MSAA in Unity); all per-vertex ALU costs and every
amplitude, frequency and gust default (starting values only); the parent-inheritance gap fix; Unreal: Pivot Painter 2
function names, which nodes read the Wind Directional Source, `_LOD<n>` as official behaviour, "up to 8 UV channels",
Nanite default on import, Interchange glTF handling of `COLOR_0` and extra UVs, WPO previous-frame velocity internals;
Godot: sRGB claim for `COLOR`, scene-level extras, `CUSTOM0` in the Compatibility renderer, MultiMesh per-instance data.

## Sources

[gg3]: https://developer.nvidia.com/gpugems/gpugems3/part-iii-rendering/chapter-16-vegetation-procedural-animation-and-shading-crysis "GPU Gems 3, ch. 16, Vegetation procedural animation and shading in Crysis"
[hzd]: https://media.gdcvault.com/gdc2018/presentations/gilbert_sanders_between_tech_and.pdf "GDC 2018, Between Tech and Art: The Vegetation of Horizon Zero Dawn (slides)"
[got-wind]: https://media.gdcvault.com/GDC+2021/Rockenbeck-Bill-Blowing+from+the+West.pdf "GDC 2021, Blowing from the West: simulating wind in Ghost of Tsushima (slides)"
[got-grass]: https://archive.thedatadungeon.com/ghost_of_tsushima_2020/documents/gdc_2021/gdc_2021_procedural_grass_in_got.pdf "GDC 2021, Procedural grass in Ghost of Tsushima (slides)"
[botd]: https://unity.com/blog/industry/book-of-the-dead-quixel-wind-scene-building-and-content-optimization-tricks "Unity blog, Book of the Dead: Quixel, wind, scene building and optimization tricks"
[pp2]: https://dev.epicgames.com/documentation/unreal-engine/pivot-painter-tool-2.0-in-unreal-engine "Unreal Engine docs, Pivot Painter Tool 2.0"
[ue-pp2mf]: https://dev.epicgames.com/documentation/unreal-engine/painter-tool-2.0-material-functions-in-unreal-engine?lang=en-US "Unreal Engine docs, Pivot Painter 2.0 material functions"
[ue-pp427]: https://dev.epicgames.com/documentation/unreal-engine/pivot-painter-tool-2.0?application_version=4.27 "Unreal Engine docs, Pivot Painter Tool 2.0 (4.27)"
[ue-wpo]: https://dev.epicgames.com/documentation/unreal-engine/world-position-offset-material-functions-in-unreal-engine "Unreal Engine docs, World Position Offset material functions"
[ue-wind-bp]: https://dev.epicgames.com/community/learning/tutorials/5VaZ/unreal-engine-controlling-wind-in-ue5-using-bps "Unreal Engine community tutorial, Controlling wind in UE5 using Blueprints"
[ue-matprops]: https://dev.epicgames.com/documentation/unreal-engine/unreal-engine-material-properties "Unreal Engine docs, Material properties"
[ue-smc]: https://dev.epicgames.com/documentation/en-us/unreal-engine/python-api/class/StaticMeshComponent "Unreal Engine Python API, StaticMeshComponent"
[ue-mel]: https://dev.epicgames.com/documentation/en-us/unreal-engine/python-api/class/MaterialEditingLibrary "Unreal Engine Python API, MaterialEditingLibrary"
[ue-nanite]: https://dev.epicgames.com/documentation/unreal-engine/nanite-foliage "Unreal Engine docs, Nanite foliage"
[ue-fbx-opts]: https://dev.epicgames.com/documentation/unreal-engine/fbx-import-options-reference-in-unreal-engine "Unreal Engine docs, FBX import options reference"
[ue-fbx-pipe]: https://dev.epicgames.com/documentation/unreal-engine/fbx-static-mesh-pipeline-in-unreal-engine "Unreal Engine docs, FBX static mesh pipeline"
[ue-interchange]: https://dev.epicgames.com/documentation/unreal-engine/interchange-import-reference-in-unreal-engine?lang=en-US "Unreal Engine docs, Interchange import reference"
[ue-gltf-exp]: https://dev.epicgames.com/documentation/unreal-engine/how-the-gltf-exporter-handles-unreal-engine-content?lang=en-US "Unreal Engine docs, How the glTF exporter handles Unreal Engine content"
[ue-impbaker]: https://github.com/ictusbrucks/ImpostorBaker "ImpostorBaker (Ryan Brucks), GitHub"
[80lv-imp]: https://80.lv/articles/impostor-baker-for-ue4 "80.lv, Impostor Baker for UE4"
[ue-t3d]: https://forums.unrealengine.com/t/how-do-i-use-this-for-a-material/315759 "Unreal Engine forums, pasting material node text"
[ue-lod-forum]: https://forums.unrealengine.com/t/automatically-import-lod-and-collision-meshes-from-seprate-files-based-on-name/10723 "Unreal Engine forums, importing LODs by name"
[brucks]: https://shaderbits.com/blog/octahedral-impostors "Ryan Brucks, Octahedral impostors (shaderbits)"
[godot-glob]: https://godotengine.org/article/godot-40-gets-global-and-instance-shader-uniforms/ "Godot, Global and instance shader uniforms"
[godot-gltf]: https://raw.githubusercontent.com/godotengine/godot/master/modules/gltf/gltf_document.cpp "Godot source, modules/gltf/gltf_document.cpp"
[godot-spatial]: https://docs.godotengine.org/en/stable/tutorials/shaders/shader_reference/spatial_shader.html "Godot docs, Spatial shaders"
[godot-lang]: https://docs.godotengine.org/en/stable/tutorials/shaders/shader_reference/shading_language.html "Godot docs, Shading language"
[godot-pre]: https://docs.godotengine.org/en/stable/tutorials/shaders/shader_reference/shader_preprocessor.html "Godot docs, Shader preprocessor"
[godot-vis]: https://docs.godotengine.org/en/stable/tutorials/3d/visibility_ranges.html "Godot docs, Visibility ranges"
[godot-meshlod]: https://docs.godotengine.org/en/stable/tutorials/3d/mesh_lod.html "Godot docs, Mesh level of detail"
[godot-import-conf]: https://docs.godotengine.org/en/stable/tutorials/assets_pipeline/importing_3d_scenes/import_configuration.html "Godot docs, Import configuration (3D scenes)"
[godot-node-types]: https://docs.godotengine.org/en/stable/tutorials/assets_pipeline/importing_3d_scenes/node_type_customization.html "Godot docs, Node type customization"
[godot-prop]: https://github.com/godotengine/godot-proposals/issues/10892 "Godot proposals #10892, custom glTF attributes"
[godot-forum-custom]: https://forum.godotengine.org/t/getting-around-the-single-vertex-color-channel-limitation-when-importing-gltf-files/130737 "Godot forum, getting around the single vertex colour channel limitation"
[godot-forum-attr]: https://forum.godotengine.org/t/accessing-a-custom-vertex-attribute-in-a-shader/45487 "Godot forum, accessing a custom vertex attribute in a shader"
[frostbite-sss]: https://colinbarrebrisebois.com/wp-content/uploads/2022/06/gdc2011-approximatingtranslucency-1.pdf "GDC 2011, Approximating translucency for a fast, cheap and convincing subsurface scattering look"
[castano]: https://www.ludicon.com/castano/blog/articles/computing-alpha-mipmaps/ "Ignacio Castano, Computing alpha mipmaps"
[golus]: https://bgolus.medium.com/anti-aliased-alpha-test-the-esoteric-alpha-to-coverage-8b177335ae4f "Ben Golus, Anti-aliased alpha test: the esoteric alpha to coverage"
[hashed]: https://research.nvidia.com/publication/2017-02_hashed-alpha-testing "Wyman and McGuire, Hashed alpha testing (NVIDIA Research)"
[powervr]: https://docs.imgtec.com/starter-guides/powervr-architecture/html/topics/rules/do-not-use-discard.html "Imagination, PowerVR architecture guide: do not use discard"
[mdn-enable]: https://developer.mozilla.org/en-US/docs/Web/API/WebGLRenderingContext/enable "MDN, WebGLRenderingContext.enable()"
[msdn-sem]: https://learn.microsoft.com/en-us/windows/win32/direct3dhlsl/dx-graphics-hlsl-semantics "Microsoft Learn, HLSL semantics"
[mjp]: https://github.com/TheRealMJP/EarlyZTest/blob/main/README.md "TheRealMJP, EarlyZTest"
[amplify]: https://wiki.amplify.pt/index.php?title=Unity_Products:Amplify_Impostors/Manual "Amplify Impostors manual"
[pixyz]: https://docs.unity3d.com/Packages/com.unity.pixyz.unity-sdk@8.0/manual/features/impostors.html "Unity Pixyz SDK, Impostors"
[u-xfade-inst]: https://discussions.unity.com/t/crossfading-lods-for-instanced-models-not-working/1496826 "Unity discussions, crossfading LODs for instanced models not working"
[roadmap-imp]: knowledge/roadmap/in-validation/unity-impostor-shader/README.md "Roadmap item unity-impostor-shader (repository file)"
[u-wz-api]: https://docs.unity3d.com/ScriptReference/WindZone.html "Unity scripting API, WindZone"
[u-wz-manual]: https://docs.unity3d.com/6000.0/Documentation/Manual/class-WindZone.html "Unity manual, Wind Zone"
[u-wz-ref]: https://docs.unity3d.com/6000.0/Documentation/Manual/terrain-wind-reference.html "Unity manual, Wind Zone reference (terrain)"
[u-wz-forum]: https://discussions.unity.com/t/how-to-add-wind-to-custom-trees-grass-in-unity-using-tree-creator-shaders/786351 "Unity discussions, wind for custom trees and grass with Tree Creator shaders"
[u-wz-blog]: https://ordinaryanimator.com/blog/hdrp-shader-graph-and-wind-zones "Ordinary Animator, HDRP Shader Graph and Wind Zones"
[u-passtags]: https://docs.unity.com/en-us/engine/6000.6/manual/materials-and-shaders/shaders/writing-custom-shaders-urp/use-built-in-shader-methods/urp-shaderlab-pass-tags "Unity docs 6000.6, URP ShaderLab pass tags"
[u-keywords]: https://docs.unity.com/en-us/engine/6000.3/manual/materials-and-shaders/built-in/shaders-in-universalrp/shader-stripping/features-and-keywords "Unity docs 6000.3, URP shader stripping: features and keywords"
[u-srpb]: https://docs.unity3d.com/6000.2/Documentation/Manual/SRPBatcher-Materials.html "Unity manual 6000.2, SRP Batcher: material compatibility"
[u-srpb-inc]: https://docs.unity3d.com/6000.2/Documentation/Manual/SRPBatcher-Incompatible.html "Unity manual 6000.2, SRP Batcher: incompatible shaders"
[u-shadervars]: https://docs.unity3d.com/6000.2/Documentation/Manual/lod/SL-UnityShaderVariables.html "Unity manual 6000.2, built-in shader variables (unity_LODFade)"
[u-lodgroup]: https://docs.unity3d.com/6000.2/Documentation/Manual/lod/lod-transitions-lod-group.html "Unity manual 6000.2, LOD transitions in an LOD Group"
[u-dots]: https://docs.unity3d.com/2022.3/Documentation/Manual/dots-instancing-shaders.html "Unity manual 2022.3, DOTS Instancing shaders"
[u-dots-6]: https://docs.unity3d.com/Manual/dots-instancing-shaders.html "Unity manual (current), DOTS Instancing shaders"
[u-grd]: https://docs.unity.com/en-us/engine/6000.6/manual/analysis/graphics-performance-profiling/in-urp/reduce-draw-calls-urp/reduce-rendering-work-on-cpu/gpu-resident-drawer "Unity docs 6000.6, GPU Resident Drawer in URP"
[u-mv]: https://docs.unity.com/en-us/engine/6000.3/manual/cameras/urp/motion-vectors/motion-vectors "Unity docs 6000.3, URP motion vectors"
[u-mv-custom]: https://docs.unity.com/en-us/engine/6000.6/manual/cameras/urp/motion-vectors/custom-shader "Unity docs 6000.6, URP motion vectors in a custom shader"
[u-mv-support]: https://docs.unity.com/en-us/engine/6000.6/manual/cameras/urp/motion-vectors/shader-support "Unity docs 6000.6, URP motion vectors: shader support"
[u-a2m]: https://docs.unity3d.com/6000.2/Documentation/Manual/writing-shader-alpha-to-mask.html "Unity manual 6000.2, ShaderLab AlphaToMask"
[u-renderer]: https://docs.unity3d.com/6000.1/Documentation/Manual/urp/urp-universal-renderer.html "Unity manual 6000.1, Universal Renderer asset reference"
[u-tex]: https://docs.unity3d.com/6000.0/Documentation/Manual/texture-type-default.html "Unity manual 6000.0, Default texture import settings reference"
[u-sg-manual]: https://docs.unity3d.com/Packages/com.unity.shadergraph@17.0/manual/ "Shader Graph 17.0 manual"
[u-sg-vc]: https://docs.unity3d.com/Packages/com.unity.shadergraph@17.0/manual/Vertex-Color-Node.html "Shader Graph 17.0, Vertex Color node"
[u-sg-uv]: https://docs.unity3d.com/Packages/com.unity.shadergraph@17.0/manual/UV-Node.html "Shader Graph 17.0, UV node"
[u-sg-cf]: https://docs.unity3d.com/Packages/com.unity.shadergraph@17.0/manual/Custom-Function-Node.html "Shader Graph 17.0, Custom Function node"
[u-sg-ci]: https://docs.unity3d.com/Packages/com.unity.shadergraph@17.0/manual/Custom-Interpolators.html "Shader Graph 17.0, Custom Interpolators"
[u-sg-kw]: https://docs.unity3d.com/Packages/com.unity.shadergraph@17.0/manual/Keywords-concepts.html "Shader Graph 17.0, Keywords concepts"
[u-sg-pt]: https://docs.unity3d.com/Packages/com.unity.shadergraph@17.0/manual/Property-Types.html "Shader Graph 17.0, Property types"
[u-sg-api]: https://docs.unity3d.com/Packages/com.unity.shadergraph@17.0/api/UnityEditor.ShaderGraph.html "Shader Graph 17.0 scripting API, UnityEditor.ShaderGraph"
[u-sg-lit]: https://docs.unity.com/en-us/engine/6000.6/manual/materials-and-shaders/built-in/shaders-in-universalrp/prebuilt-shader-graphs-urp/lit "Unity docs 6000.6, URP prebuilt Shader Graph: Lit"
[glama-sg]: https://glama.ai/mcp/servers/BOBWORKS-XR/CREATOR-WORKS-UNITY-MCP/tools/create_shader_graph "Glama listing, Unity MCP create_shader_graph tool"
[u-lod-manual]: https://docs.unity3d.com/2019.1/Documentation/Manual/LevelOfDetail.html "Unity manual 2019.1, Level of Detail"
[u-lod-forum]: https://discussions.unity.com/t/inconsistent-lod-naming-error/647206 "Unity discussions, Inconsistent LOD naming error"
[u-setlods]: https://docs.unity3d.com/ScriptReference/LODGroup.SetLODs.html "Unity scripting API, LODGroup.SetLODs"
[u-postprocess]: https://docs.unity3d.com/ScriptReference/AssetPostprocessor.OnPostprocessModel.html "Unity scripting API, AssetPostprocessor.OnPostprocessModel"
[u-fbx-model]: https://docs.unity3d.com/6000.0/Documentation/Manual/FBXImporter-Model.html "Unity manual 6000.0, FBX Importer Model tab"
[u-modelimporter]: https://docs.unity.com/en-us/engine/6000.6/script-reference/unityeditor/modelimporter "Unity scripting API 6000.6, ModelImporter"
[gltfast-features]: https://docs.unity3d.com/Packages/com.unity.cloud.gltfast@6.5/manual/features.html "glTFast manual, supported glTF features"
[gltfast-343]: https://github.com/atteneder/glTFast/issues/343 "glTFast issue 343, LOD import"
[unitygltf-851]: https://github.com/KhronosGroup/UnityGLTF/issues/851 "UnityGLTF issue 851, MSFT_lods"
[gltfast-extras]: https://docs.unity3d.com/Packages/com.unity.cloud.gltfast@6.20/manual/UseCaseCustomExtras.html "glTFast 6.20 manual, custom extras use case"
[gltfast-runtime]: https://docs.unity3d.com/Packages/com.unity.cloud.gltfast@6.20/manual/ImportRuntime.html "glTFast 6.20 manual, runtime import"
[gltfast-editor]: https://docs.unity3d.com/Packages/com.unity.cloud.gltfast@6.20/manual/ImportEditor.html "glTFast 6.20 manual, editor import"
[gltf-spec]: https://registry.khronos.org/glTF/specs/2.0/glTF-2.0.html "glTF 2.0 specification"
[g-lit]: https://github.com/Unity-Technologies/Graphics/blob/6000.6/staging/Packages/com.unity.render-pipelines.universal/Shaders/Lit.shader "Unity Graphics, URP Lit.shader (6000.6/staging)"
[g-core]: https://github.com/Unity-Technologies/Graphics/blob/6000.6/staging/Packages/com.unity.render-pipelines.universal/ShaderLibrary/Core.hlsl "Unity Graphics, URP Core.hlsl (6000.6/staging)"
[g-shadowcaster]: https://github.com/Unity-Technologies/Graphics/blob/6000.6/staging/Packages/com.unity.render-pipelines.universal/Shaders/ShadowCasterPass.hlsl "Unity Graphics, URP ShadowCasterPass.hlsl (6000.6/staging)"
[g-lodcf]: https://github.com/Unity-Technologies/Graphics/blob/6000.6/staging/Packages/com.unity.render-pipelines.universal/ShaderLibrary/LODCrossFade.hlsl "Unity Graphics, URP LODCrossFade.hlsl (6000.6/staging)"
[g-rtlights]: https://github.com/Unity-Technologies/Graphics/blob/6000.6/staging/Packages/com.unity.render-pipelines.universal/ShaderLibrary/RealtimeLights.hlsl "Unity Graphics, URP RealtimeLights.hlsl (6000.6/staging)"
[g-svf]: https://github.com/Unity-Technologies/Graphics/blob/6000.6/staging/Packages/com.unity.render-pipelines.universal/ShaderLibrary/ShaderVariablesFunctions.hlsl "Unity Graphics, URP ShaderVariablesFunctions.hlsl (6000.6/staging)"
[g-dots]: https://github.com/Unity-Technologies/Graphics/blob/6000.6/staging/Packages/com.unity.render-pipelines.universal/ShaderLibrary/UniversalDOTSInstancing.hlsl "Unity Graphics, URP UniversalDOTSInstancing.hlsl (6000.6/staging)"
[g-motion]: https://github.com/Unity-Technologies/Graphics/blob/6000.6/staging/Packages/com.unity.render-pipelines.universal/ShaderLibrary/ObjectMotionVectors.hlsl "Unity Graphics, URP ObjectMotionVectors.hlsl (6000.6/staging)"
[g-sgmv]: https://github.com/Unity-Technologies/Graphics/blob/6000.6/staging/Packages/com.unity.render-pipelines.universal/Editor/ShaderGraph/Includes/MotionVectorPass.hlsl "Unity Graphics, URP Shader Graph MotionVectorPass.hlsl (6000.6/staging)"
[g-st8]: https://github.com/Unity-Technologies/Graphics/blob/6000.6/staging/Packages/com.unity.render-pipelines.universal/Shaders/Nature/SpeedTree8.shader "Unity Graphics, URP SpeedTree8.shader (6000.6/staging)"
[g-d3d11]: https://github.com/Unity-Technologies/Graphics/blob/master/Packages/com.unity.render-pipelines.core/ShaderLibrary/API/D3D11.hlsl "Unity Graphics, core ShaderLibrary/API/D3D11.hlsl (master)"
