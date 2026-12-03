---
type: Reference
title: Real-time rendering of trees: LOD, impostors, wind, normals, translucency
description: Industry techniques for game trees (Crysis, SpeedTree, Pivot Painter, Fortnite impostors, Ghost of Tsushima, Horizon, UE5 Nanite foliage) with concrete data layouts.
tags: [research, rendering, lod, impostors, wind, foliage, unity]
---

# Real-time tree rendering

Written 2026-12-03. Source URL after each claim. **(background)** marks widely known practice I did not verify on a fetched page this session.

## 1. Wind animation

### 1.1 Crysis (GPU Gems 3, ch. 16)
- Two layers: **main bending** (whole plant bends along wind direction, displacement scaled by normalized height, then position rescaled to the original distance from the mesh center so the plant does not stretch) and **detail bending** (leaf edges and per-leaf motion) (https://developer.nvidia.com/gpugems/gpugems3/part-iii-rendering/chapter-16-vegetation-procedural-animation-and-shading-crysis).
- **Vertex data layout (vertex color):** R = edge stiffness (leaf-edge flutter along vertex normal xy), G = per-leaf phase, B = per-leaf/branch stiffness for up-down bending; alpha holds precomputed ambient occlusion (same source). A community re-implementation notes blue 255 means "no motion", so you invert it in the shader (https://mtnphil.wordpress.com/2011/10/18/wind-animations-for-vegetation/).
- **Cheap waves.** Four triangle waves, smoothed with `x*x*(3-2x)`, instead of sines; good frequencies listed as 1.975, 0.793, 0.375, 0.193 (same GPU Gems page). Wind variation is computed on the CPU.
- Lesson: this is the minimum viable scheme: 3 channels + AO in vertex color, one wind vector, per-instance phase from world position.

### 1.2 SpeedTree (legacy UE4/Unity wind)
- Hierarchy: global sway (whole model, lowest frequency), branch motion (only **one** branch level gets independent motion, chosen via a per-generator `Wind:Apply` flag; typically big limbs off the trunk, almost never the trunk), then leaf motion (ripple = vertices oscillate along normals; tumbling = whole leaf rotates around anchor, more costly). Frequencies should decrease global < branch < leaf as a rule. Quality presets from "No wind" through Fastest/Fast/Better/Best/Palm progressively enable more layers (https://docs.unity.com/en-us/speedtree-modeler/10/wind-legacy).
- Wind is a continuous simulation, not a loop; gusting is a strength/gust-range model (same source).
- Another SpeedTree-style layout (Lumberyard export): vertex-color blue = branch motion amount with 1.0 = no motion (https://docs.unity3d.com/speedtree-modeler/manual/wind-lumberyard.html).

### 1.3 Pivot Painter 2.0 (Unreal)
- Bakes per-element pivot and hierarchy data into textures read in the vertex shader; each leaf/branch is animated around its own pivot with inherited parent motion. Costs one extra UV channel; hierarchy up to 4 levels deep and 30,000 elements in the sample function (https://dev.epicgames.com/documentation/unreal-engine/pivot-painter-tool-2.0-in-unreal-engine?lang=en-US).
- **Texture layout options:** 16-bit RGB: pivot point, origin position, origin extents; 8-bit RGB: object basis vector (one at a time); 16-bit alpha: parent index (int packed as float), steps from root, random 0-1 per element, bounding box diameter, normalized hierarchy position, bound lengths; 8-bit alpha: normalized hierarchy position, random 0-1, bound lengths (same source). Output naming records choices, e.g. `Mesh_rgb_PivotPos_a_ParentIndex_UV_2` (same source).
- Lesson for us: **per-vertex we can store the branch pivot and hierarchy level directly** (we know the skeleton), no texture lookup needed for Unity if we put pivot in UV channels (see section 7).

### 1.4 Horizon Zero Dawn (Guerrilla)
- GDC 2018 "Between Tech and Art: The Vegetation of Horizon Zero Dawn" (members' content). From an unofficial transcript summary: a global wind force field drives foliage with large-scale bending, medium-scale branch motion and small-scale leaf motion (https://videohighlight.com/v/wavnKZNSYqU). Treat details as unverified; the talk page is https://www.youtube.com/watch?v=wavnKZNSYqU. Vegetation placement is procedural, GDC 2017 (https://www.guerrilla-games.com/media/News/Files/GDC2017_VanMuijden_GPUBasedProceduralPlacementInHorizonZeroDawn.pdf).

### 1.5 Ghost of Tsushima grass (Sucker Punch, GDC 2021)
- Grass blades generated on GPU: compute shader culls (distance, frustum, occlusion), derives per-blade parameters (height, width, tilt, bend, side curve, clump color, wind strength, hash) and writes an instance buffer with indirect draw args; vertex shader evaluates a cubic Bezier per blade (15 verts high LOD, 7 low LOD), derives normals from the Bezier derivative and can blend flat to rounded normals; pixel shader writes to G-buffer with constant translucency/AO (https://archive.thedatadungeon.com/ghost_of_tsushima_2020/documents/gdc_2021/gdc_2021_procedural_grass_in_got.pdf). Wind talk: https://gdcvault.com/play/1027350/Blowing-from-the-West-Simulating. Relevance: Bezier-parameterized primitives with analytic normals as an alternative to textured cards for fine foliage.

### 1.6 UE 5.7 Nanite skinning wind
- In Nanite Foliage, wind is moved from world-position-offset to a **bone hierarchy** (tighter bounds, fixed-function raster); 100,000 updating bones cost about 0.1 ms GPU in Epic's example; animation stops under a screen-size threshold (default 0.1) (https://dev.epicgames.com/documentation/unreal-engine/nanite-foliage?lang=en-US). Dynamic Wind plugin: bones sorted into simulation groups with per-group wind influence, imported from JSON or USD; global wind direction only (same source).
- Lesson: for glTF/FBX export, a **bone hierarchy per branch level** is a future-proof secondary export of the same skeleton we already have.

## 2. LOD strategy

- **Mesh LOD chain (background):** LOD0 full tubes + cards; LOD1 fewer ring sides, thin twigs removed, more leaf cards merged/enlarged; LOD2 trunk + main limbs, big leaf clusters; then impostor. Generating LODs from the skeleton (prune by radius/order, lower ring counts) avoids mesh-simplifier artifacts on cards.
- **Leaf-card reduction (background):** when you drop leaves, scale the remaining cards up and keep total alpha coverage roughly constant to avoid the tree thinning out.
- **Billboards:** the traditional 9-frame billboard set (8 sides + top) shows visible card artifacts and needs ever more cards for quality; SpeedTree billboards hide non-facing cards in the vertex shader (https://shaderbits.com/blog/octahedral-impostors).
- **Nanite assemblies (UE 5.7):** repeated parts (branches, fronds) instanced inside one mesh (up to 65k part instances); memory example in the Witcher 4 demo: a large tree asset from 3.5 GB to ~29 MB (https://dev.epicgames.com/documentation/unreal-engine/nanite-foliage?lang=en-US). Experimental. The same page advises avoiding alpha masking and WPO wind. Not relevant to Unity first but argues for **modeling leaf clusters as real geometry** later.
- **Nanite voxels:** distance clusters switched to 4x4x4 brick voxels when lower error; each voxel carries a normal distribution (same source). Epic's release notes: https://dev.epicgames.com/documentation/unreal-engine/unreal-engine-5-7-release-notes.

## 3. Octahedral impostors (Ryan Brucks, Epic)

All from https://shaderbits.com/blog/octahedral-impostors unless stated.
- Capture the object from many view directions mapped onto a **(hemi-)octahedron** grid; each grid vertex is a frame in an atlas. Hemi-octahedron suits trees (never seen from below, extra density near the horizon); full octahedron for objects seen from all sides. Old "equal columns per pitch ring" layout wasted resolution at the poles.
- Runtime: find the quad in the 2D grid, blend the **3 nearest frames** (two triangles per quad, weights from the position in the quad), using a camera-facing sprite whose projection is re-derived per frame ("virtual frame projection"), plus a single depth/parallax offset to reduce popping. Works well for dense canopies; sparse trees show noise.
- Frame counts: Fortnite used 12x12 for main pines and 8x8 for small farm trees; textures 2048 base color/alpha plus 1024 normal/depth per tree on PC (~6.8 MB), 1024 across the board on mobile in ASTC (~341 KB each).
- Impostors are also built into Fortnite's HLOD proxies: saved ~270k verts of always-loaded memory at a cost of ~600 draw calls viewing the whole island, and ~500k triangles when standing in a forest.
- Tool: ImpostorBaker https://github.com/ictusbrucks/ImpostorBaker (UE); implementation notes and a hemi-octahedral write-up: https://yummers.dev/hemi-octahedral-impostors.html. References cited: Bruneton & Neyret "Real-time realistic rendering and lighting of forests" (https://hal.inria.fr/hal-00650120/file/article.pdf).
- **Design for us (v1.5):** bake impostor atlas (albedo+alpha, normal+depth) from our own renderer, hemi-octahedral 8x8 or 12x12 grids, Unity shader via the standard octahedron encode/decode.

## 4. Foliage normals and lighting

- **Problem:** flat leaf cards shade as separate planes. **Fix:** overwrite card vertex normals from a proxy (sphere/dome/hull around the crown, or cone so underside does not point down), optionally blending with the original normals; automated by Normal Thief (3ds Max) and Blender add-ons; backfaces need two-sided handling in the shader (https://polycount.com/discussion/comment/2717544, https://forums.unrealengine.com/t/spherical-normals-for-trees-blender/98732, https://superhivemarket.com/products/foliage-prep). These are practitioner reports, not benchmarks.
- **Ambient:** Crysis used hemisphere lighting and per-vertex AO in vertex alpha (GPU Gems link above). **For us:** compute AO analytically from the skeleton/cards (e.g. height-in-crown, distance to crown center) and bake into vertex data.
- Voxel foliage stores a normal distribution per voxel, an analogous "soft normal" idea at distance (Nanite page above).

## 5. Translucency, two-sided, alpha

- **Crysis:** foliage rendered double-sided; leaves alpha-tested, grass alpha-blended; cheap per-vertex subsurface approximation using `-N.L` and `E.L` multiplied by an artist-painted thickness map (can be as low as 128x128). Edge smoothing originally done in post since no alpha-to-coverage existed then; now supported (GPU Gems link above).
- **Ghost of Tsushima:** constant translucency value per grass type (GoT PDF above).
- **Alpha cost.** Alpha-test leaves cause overdraw and prevent early-Z; Epic explicitly recommends avoiding masking for Nanite foliage (Nanite page). **Alpha-to-coverage (background):** needs MSAA; softens cutout edges; pair with mip alpha-coverage preservation (scale alpha so the covered fraction stays constant per mip) to stop leaves fading at distance.
- **Unity note (background):** URP supports Alpha To Mask on materials; SRP Batcher compatible shaders should keep per-instance wind data in vertex streams, not material properties.

## 6. Leaf atlas authoring (background, common practice)

- One atlas of leaf clusters with alpha, albedo, normal (+ thickness/translucency + AO maps packed in a second texture). Cards hold several leaves per quad to cut vertex/overdraw cost; trim cards to the alpha silhouette (cutout mesh) rather than using full quads. Impostor baker also auto-generates a cutout mesh from combined alpha (Brucks blog above).
- Bake per-card UV islands with padding sized to the lowest mip used.

## 7. Recommended per-vertex data (synthesis, not a single industry standard)

| Channel | Content | Source of idea |
|---|---|---|
| COLOR.r | edge/leaf flutter stiffness (0 inner/stiff .. 1 free edge) | Crysis R |
| COLOR.g | per-leaf/per-branch random phase 0..1 | Crysis G |
| COLOR.b | branch/limb flexibility (0 = trunk/stiff, 1 = tip) | Crysis B, SpeedTree blue |
| COLOR.a | baked AO | Crysis alpha |
| UV2.xy | branch pivot in object space, xz (or packed) | Pivot Painter pivot idea |
| UV3.x | hierarchy level (0 trunk .. 3), UV3.y normalized height of branch base | SpeedTree levels, Pivot Painter hierarchy |
| NORMAL | proxy-transferred soft normals on leaves | foliage normals |
| TANGENT | standard (bark normal map) | - |

Unity vertex layout is flexible (up to 8 UV sets, float4 each), so pivot (3 floats) + level + phase can all live in UV channels.

## Sources not fully read (gaps)
- GDC Horizon talk slides not retrieved (video/summary only).
- Witcher 4 / Nanite Assemblies talks: covered only through Epic docs and a news summary (https://gamingbolt.com/the-witcher-4-tech-showcase-highlights-nanite-foliage-metahuman-and-more-running-on-ps5).
- Far Cry, Assassin's Creed, RDR2, The Last of Us foliage talks: not found within the available tool budget.


## Addendum 2026-12-03 — verified with Firecrawl MCP

### R1. Crysis vegetation (GPU Gems 3 ch. 16) — full text re-read, claims confirmed, details added
Source: https://developer.nvidia.com/gpugems/gpugems3/part-iii-rendering/chapter-16-vegetation-procedural-animation-and-shading-crysis
- **Vertex color layout confirmed:** R = stiffness of the leaf edges, G = per-leaf phase variation, B = overall leaf stiffness (drives the per-leaf up/down bending), A = precomputed ambient occlusion. Artists paint it in a standard 3D package.
- **Axis convention (new, matters for Unity):** the listings are Z-up. Main bending displaces xy by the wind xy scaled by height along z; per-leaf bending moves along z; edge flutter moves along the world-space vertex normal xy. In Unity (Y-up) swap z for y.
- **Main bending (confirmed):** displace xy along wind direction by a factor of normalized height, then rescale the new position to the original distance from the mesh center, giving a spherically limited motion. The listing builds the factor from `height*bendScale`, adds 1, squares it, then subtracts itself in a commented variant; the authors stress limiting the amount or it looks wrong.
- **Wind input (new):** wind is accumulated per instance on the CPU from wind areas (directional or omnidirectional), treated like light sources with attenuation; each instance has its own stiffness and damps over time when no wind affects it. Per-vertex GPU cost stays constant regardless of the number of sources.
- **Detail waves (confirmed + completed):** four vectorized triangle waves (two for edges, two for bending), smoothed by `x*x*(3-2x)`; frequencies 1.975, 0.793, 0.375, 0.193 are "good" values; phases combine an object phase `dot(worldPos, 1)`, a vertex phase and a branch phase. Variables the artist may override: leaf wind speed (frequency), edge amplitude, per-leaf amplitude.
- **Meshes:** palms modelled as whole leaves; large trees use several planes per leaf cluster with texture, same shader for both.
- **Shading (confirmed):** foliage double-sided; leaves alpha-tested, grass alpha-blended; grass shaded per vertex because of fill rate; cheap subsurface from an artist texture (128x128 is enough) times `-N.L` and `E.L` terms; back-face shading with a wrapped diffuse term (scale 0.6, bias 0.4); hemisphere ambient `lerp(0.5*ambient, ambient, N.z*0.5+0.5)`; AO from vertex alpha; post-process edge smoothing from the depth buffer because no alpha-to-coverage existed then. An SH-based ambient for big trees was dropped to cut shader permutations.
- Nothing in the earlier section 1.1 had to be corrected.

### R2. Octahedral impostors (Brucks, 2018) — verified, details added
Source: https://shaderbits.com/blog/octahedral-impostors ; secondary: https://yummers.dev/hemi-octahedral-impostors.html
- **Modes of the baker:** full sphere, upper hemisphere, traditional billboards (3x3 = 8 side + 1 top view). Hemi-octahedral is the one recommended for trees. Full octahedron is more evenly spaced; hemi gains resolution above the horizon.
- **Grid sizes (confirmed):** 12x12 for the main Fortnite pines, 8x8 for the small farm trees ("smallest frame count used").
- **Baked maps (confirmed):** base color + alpha at 2048, and normal + depth at 1024 per tree; the post says each tree is about 5.4 + 1.4 = 6.8 MB, 12 trees about 81 MB on PC; on mobile all impostor textures are 1024 in ASTC at about 341 KB each, about 8.1 MB total. A separate higher-quality light-field style material with per-pixel parallax exists but was not described in this post.
- **Runtime (confirmed, with the exact structure):** pick the quad containing the 2D view coordinate; the 4 corner frames give 3 candidates per triangle via a diagonal flip mask; weights come from the position inside the quad (the third weight is zero along the diagonal, so a vertex view gives exactly one frame). All three frames are re-projected ("virtual frame projection") in the vertex shader, then a sprite quad is drawn; no mesh UVs are used. Quality note from the author: it blurs slightly, which is acceptable at about 0.1 screen size; at close range minor edge clipping can appear.
- **Parallax (new):** one depth-based offset (bump-offset-like) is applied; it works best for dense shell-like canopies and looks noisy for sparse trees. The PC/console version blends 3 frames with a single parallax offset; the mobile version used the single nearest frame plus parallax (3-frame blend was dropped there because impostors are composited into HLODs and there are many of them).
- **Cutout mesh (new):** the baker generates a tight cutout polygon from the combined alpha of all frames (manual editing available; weak for very thin objects).
- **HLOD numbers (confirmed):** impostors saved about 270k always-loaded vertices (about 10 MB) at a cost of about 600 draw calls for the whole island; in a dense forest about 500k triangles saved; a point of interest dropped from about 13k tris to about half.
- **Implementation maths (from the secondary article, simple and trig-free):** octahedral encode by L1-normalizing the direction and folding the lower half; hemi version rotates the plane 45 degrees and scales to fit the diamond first. Pitfalls found by that author: clip pixels outside the impostor bounding sphere or rotated sprites show stray atlas content; keep padding; use a per-pixel ray to the bounding sphere for lattice selection. This post is a half-finished personal experiment; treat it as hints, not a reference implementation.
- **Impact for us:** the existing plan (8x8 default, 12x12 hero, albedo+alpha and normal+depth atlases) is confirmed. Add a cheaper mode: nearest-frame plus single parallax, for mobile/WebGL.

### R3. Ghost of Tsushima grass (GDC 2021 slides) — verified against the slide deck
Source: https://archive.thedatadungeon.com/ghost_of_tsushima_2020/documents/gdc_2021/gdc_2021_procedural_grass_in_got.pdf (12 slides of mostly bullet text; many images are placeholders in this copy)
- **Compute stage per blade:** lane id to tile position with jitter; distance and frustum culling; grass type and height from a texture at that position; drop lanes with no grass; occlusion culling. Generated per-blade data: position (3 floats), facing (2), wind strength at the position, per-blade hash, grass type, clump facing (2), clump color, height, width, tilt, bend, side curve. Clumps come from a procedural Voronoi algorithm.
- **Pipeline:** two compute passes writing an instance-data buffer and indirect draw args (the second pass counts blades), then vertex and pixel shaders.
- **Vertex stage:** cubic Bezier per blade, 15 vertices high LOD and 7 low LOD with a smooth LOD transition; tilt controls the end control point, bend the middle one; normal from the Bezier derivative orthogonal to the facing direction; flat vs rounded normals; a glancing-angle adjustment; specular anti-aliasing using the clump normal.
- **Pixel stage:** writes G-buffer; gloss from a 1D texture; diffuse from two textures (a 1D one for the vein and a 2D one for color and alternate colors); translucency and AO are constants. No velocity pass.
- **Misc:** far-LOD texture on terrain, physics mesh for grass, shadows via a terrain-based impostor with depth-dither offset plus screen-space shadows. Future work: arbitrary surfaces and artist-authored vertices. The deck cites an Outerra 2012 blog for the basic idea.
- All earlier claims in section 1.5 are confirmed. The wind talk (gdcvault 1027350) was not re-read.

### R4. UE Nanite Foliage docs (current page is UE 5.9) — verified, additions
Source: https://dev.epicgames.com/documentation/en-us/unreal-engine/nanite-foliage (feature still flagged experimental)
- Three systems: assemblies, voxels, skinning. Epic's complete example tree: 41 million triangles, 12 unique assembly parts, 2,160 part instances, 850 skeletal bones. Assemblies hold up to 65k part instances.
- Witcher 4 demo numbers: biggest tree asset about 3.5 GB to about 29 MB on disk; streaming memory for one tree in one view about 36 MB to 2.7 MB; 500k instances of dozens of tree variants at 1 to 10 million polygons each.
- **Voxels:** clusters become at most 128 bricks of 4x4x4 voxels, chosen when the voxel error is below the triangle error; each voxel stores a normal distribution, sampled stochastically per pixel into the G-buffer. **The statistics are stored in the vertex color alpha channel, overriding what was there (may move later).** Enabled via Static Mesh, Nanite Settings, Shape Preservation = Voxelize.
- **Skinning wind:** 100,000 bones updating cost about 0.1 ms on GPU; default animation min screen size is 0.1 (console variable `r.Skinning.DefaultAnimationMinScreenSize`); Dynamic Wind plugin (experimental) groups bones into simulation groups; global wind direction only, no collision.
- Epic advises against alpha masking, fully triangulated leaves, and WPO wind for this pipeline.
- **Consequence for our vertex layout:** for a future Unreal export, do not put baked AO in COLOR.a (overwritten by Nanite voxel data); keep AO also in a UV channel. Unity is unaffected.

### R5. Not verifiable in this pass (what was tried)
- **Horizon Zero Dawn vegetation (GDC 2018 "Between Tech and Art"):** no slides found. Guerrilla's newsfeed pages (https://www.guerrilla-games.com/read?page=3 and =4) and `/publications` returned nothing on vegetation; the GDC 2017 placement PDF is too large for Firecrawl ("file exceeds size limit"). Section 1.4 stays "unverified summary".
- **Far Cry 5 (GDC 2018 "Procedural World Generation of Far Cry 5", E. Carrier, Ubisoft):** only the abstract was readable (https://gdcvault.com/play/1025557/Procedural-World-Generation-of-Far); it covers biomes, terrain texturing, freshwater networks and cliff rocks for about 100 square km. No foliage rendering details available.
- **Assassin's Creed, Red Dead Redemption 2, The Last of Us Part II, Fortnite tree rendering beyond Brucks' post:** no primary sources reachable. Bing discovery results were irrelevant spam and gdcvault search is script-driven. Do not cite these studios for foliage specifics.
