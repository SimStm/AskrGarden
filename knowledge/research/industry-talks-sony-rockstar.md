---
type: Reference
title: Industry vegetation techniques - Sony first-party, Rockstar, Decima
description: Findings from public talks on trees/foliage/wind/LOD/placement in Horizon (Guerrilla), God of War, Ghost of Tsushima, Uncharted 4 / TLOU2, Death Stranding (Decima) and RDR2, with sources and implications for TreeGenerator.
tags: [research, industry, vegetation]
---

# Industry vegetation techniques: Sony first-party, Rockstar, Decima

Scope: concepts only, paraphrased. Nothing here is asset or code to copy. Confidence tags: **[slides]** = read from the talk's own slide deck/notes; **[desc]** = abstract, video description or press summary only (lower confidence).

## 1. Horizon Zero Dawn - "Between Tech and Art: The Vegetation of Horizon Zero Dawn" (Gilbert Sanders, GDC 2018) [slides]

Source deck (87 pages, read in full): https://media.gdcvault.com/gdc2018/presentations/gilbert_sanders_between_tech_and.pdf

**Authoring pipeline**
- Assets are built from a "speed model" in Maya/SpeedTree/Photoshop, then a high-detail version, then baked into UV space; LOD chains of components are built in Maya; whole assets are assembled from components in SpeedTree, exported to Maya, with Houdini used for asset setup/export. Everything runtime is in-house (Decima). https://media.gdcvault.com/gdc2018/presentations/gilbert_sanders_between_tech_and.pdf
- Artists edit node-based shaders with the engine running inside Maya, so they see the game renderer while authoring. Same source.
- Targets 30 fps at 1080p / 4K (PS4 / Pro); deferred shading. Same source.

**Mesh / LOD strategy**
- Trees: 5 LODs. About 10000, 2600, 1200 tris for LOD1-3 (LOD3 already on the cheaper shader); LOD4 is roughly 200 tris plus a 12-tri billboard that fades in; LOD5 is the 12-tri billboard alone. Same source.
- Plants: 4 LODs (about 2000, 800, 140 tris, then an 8-tri billboard). Grass: 3 LODs of 20-36 and 10-18 tris. Same source.
- Lesson stated by the team: "LOD up, not down" - i.e. design the low LOD first as the base and add detail upward. Same source.
- Grass fades animation amplitude and pushes vertices down with distance so LOD transitions hide. Same source.

**Shading / alpha / AA**
- Depth-prime pass with a very cheap alpha-test shader, then the geometry pass with depth-equal: zero overdraw in the expensive pass. Same source.
- Initial alpha was a signed-distance texture with artist-tuned thresholds; replaced by a "custom coverage" mip chain: measure coverage of the alpha-tested top mip, then per mip rescale so the same coverage survives the 0.5 threshold (histogram of the upsampled mip, find the matching percentile, scale by 0.5/P). Result: no per-shader alpha fiddling and stable canopy density with distance. Same source.
- Small assets/grass use 256x128 alpha so it stays in cache; they lean on strong temporal AA (2-sample-per-frame TAA, at most ~1 ms at 1080p on PS4, from the Decima SIGGRAPH 2017 talk). Same source; AA details at https://www.guerrilla-games.com/read/decima-engine-advances-in-lighting-and-aa
- G-buffer outputs: normal, albedo, roughness, reflectance, translucency amount, translucency diffusion, depth, motion vectors (the latter only for placement-system instances). Same source.
- Texture set: alpha, tangent-space normal, albedo, translucency, a mask, AO (not on grass). Packed as BC7 (normal/mask/AO), BC7 (color/translucency), BC4 (alpha). Same source.
- Double-sided normals: some assets flip correctly in tangent space (pines, plants, small trees); for canopies and grass the vertex normals are authored "custom" (rounded/spherical) and the shader takes the absolute value of the view-space normal Z so both faces light alike. Same source.
- Colorization: albedo is tinted by a lookup from a texture array - U by asset type, V by ecotope / location, plus a 512x512 world-data texture (erosion, flow, closeness to water) - blended with a mask so only the masked parts take color: result = tex * (2*tint*mask + 1 - mask). Same source.
- Reflectance fixed at 4% dielectric; roughness artist-set and modulated by baked AO/translucency textures. Same source.
- Translucency is a product of: light behind the surface, view/light angle, max luminance of albedo, thickness, precomputed AO, and an artistic boost. Same source.

**Wind**
- One global wind force field, a compute pass of about 150 microseconds, local around player/camera, with up to 4 spring categories (trees, plants, grasses, "special" for banners/tarps). Same source.
- Tree vertex program has three motion levels driven by baked vertex data: whole-tree bend (by height), branch motion (by distance to trunk: bend/sway/lift), leaf motion (by distance to branch); extra data: index/offset and baked AO. Wind is sampled once at the object centre. Same source.
- The sampled force magnitude drives a tiny 16x16x16 3D simplex noise texture used for leaf flutter. Plants drop the bend and use a soft clamp ramp. Same source.
- Grass adds ambient sine motion (large and small scale), camera-based tilt and ground hugging via a heightmap. Same source.

**Shadows / placement**
- Separate visual meshes and shadow-casting meshes; cascade 0/1 use a LOD3-based alpha-tested, animated depth-only mesh (S1) and an even cheaper non-alpha-tested, non-animated mesh (S2). Same source.
- Summary of what worked: depth prime, custom mip chain, LOD up, separate shadow casters, a placement system, all in-house. Same source.

## 2. Horizon Zero Dawn - "GPU-Based Run-Time Procedural Placement" (Jaap van Muijden, GDC 2017) [desc only]

- Slides PDF/PPT exist at https://www.guerrilla-games.com/media/News/Files/GDC2017_VanMuijden_GPUBasedProceduralPlacementInHorizonZeroDawn.pdf but the Firecrawl tool refused it as too large (see "Not reachable"). Page and abstract: https://www.guerrilla-games.com/read/gpu-based-procedural-placement-in-horizon-zero-dawn and https://www.gdcvault.com/play/1024700/GPU-Based-Run-Time-Procedural
- From the abstract: artists define placement rules in a graph editor; GPU algorithms create the dense world around the player at run time (trees, rocks, but also sounds, FX, wildlife); changing a road or painting a tree line just re-runs the rules. Same page.
- Sanders' deck adds the requirements the placement system had to meet: quick iteration, big variety with a believable look, art-directable, data-driven, deterministic, locally stable. https://media.gdcvault.com/gdc2018/presentations/gilbert_sanders_between_tech_and.pdf

## 3. Horizon Forbidden West - "Adventures with Deferred Texturing" (James McLaren, GDC 2022) [slides + notes]

Source: https://media.gdcvault.com/GDC+2022/Speaker+Slides/AdventuresWithDeferred_McLaren_James.pdf (read; the section on VRS and bonus slides only skimmed)

- Problem: lush jungle, lots of animated alpha-tested foliage, huge overdraw, and motion vectors required for TAA/motion blur; art wanted even more density than Zero Dawn on PS4. Same source.
- Old HZD scheme (depth pre-pass with alpha test + depth-equal geometry pass) still transforms all geometry twice and suffers quad overdraw on tiny triangles. Same source.
- New scheme: a thin 32-bit visibility buffer (primitive IDs), then compute shading of foliage into the G-buffer, run asynchronously and overlapped with cascaded shadow rendering. Same source.
- Details worth knowing: "loose tiling" with 128x128 tiles that sort pixels into full waves of the same batch; vertices transformed on a separate compute pipe into a ring buffer (12 MB PS4, 24 MB PS5); batches split into micro-batches of at most 64k triangles with 16-bit indices because the placement system can make batches of hundreds of instances; variable-rate shading on top. Same source.
- Results: forest scene about 1.4 ms saved on PS5 at 4K and about 2.5 ms on base PS4; pixel-shading waves reduced to 40% (forest) and 25% (tall grass) of the old depth-equal approach; vertices after culling 32% / 55% of scene vertices. Same source.
- Lesson: foliage assets are a pipeline-level cost, not just a mesh problem; keep geometry in small index ranges, few materials, and instances batched by shader. Same source.

## 4. Ghost of Tsushima (Sucker Punch)

- **Procedural grass (Eric Wohllaib, GDC 2021)** [slides, sparse notes]: compute shader places blades per lane with distance/frustum/occlusion culling, grass type and height from textures, Voronoi "clumps"; per-blade data includes position, facing, wind strength, hash, clump colour, height/width/tilt/bend/side-curve; vertex shader evaluates a cubic Bezier per blade (15-vertex high LOD, 7-vertex low LOD) and rounds the normals; pixel stage writes material data to G-buffers; shadows use a terrain-based impostor and screen-space shadows. https://archive.thedatadungeon.com/ghost_of_tsushima_2020/documents/gdc_2021/gdc_2021_procedural_grass_in_got.pdf (a mirrored copy of the GDC slides)
- **Blowing from the West: Simulating Wind in Ghost of Tsushima (Bill Rockenbeck, GDC 2021)** [desc only]: wind is a core mechanic ("Guiding Wind"); many separate systems (cloth, particles, foliage, grass) react to the same wind; cheap approximate simulations tuned for PS4 GPU. https://gdcvault.com/play/1027124/Blowing-from-the-West-Simulating and a summary at https://podwise.ai/episodes/1458666 (page blocked, only the search snippet was seen). The slides were not found.
- **Samurai Landscapes (Matthew Pohlmann, GDC 2021)** [desc only]: millions of vegetation instances authored through a GPU-interpreted functional language that artists use for texture and placement rules; runtime systems for managing the data within PS4 budgets. https://gdcvault.com/play/1027352/Samurai-Landscapes-Building-and-Rendering
- No public Sucker Punch slides on tree meshes/LOD were found.

## 5. God of War (Santa Monica Studio)

- **Wind Simulation in God of War (Rupert Renard, GDC 2019)** [slides + notes]: https://media.gdcvault.com/gdc2019/presentations/Renard_Rupert_Wind_Simulation.pdf
  - Wind has three tiers: a global "static" vector (can be fed by a scrolling noise texture), a "dynamic" 3D fluid volume that follows the player, and a "counter wind" equal to minus the object's own velocity (so a moving object does not appear windblown). Sampling = static + volume at position - object velocity. Same source.
  - Volume is 32x16x32 texels at about 1 m per texel, uniform grid, double buffered, about 384 KB total; 5 diffusion iterations; forward and reverse advection; pressure was dropped; one volume texture per velocity axis for GPU occupancy. Total sim cost about 0.1 ms, run first in the frame and asynchronously. Same source.
  - Motor types inject velocity: directional, omni, vortex, moving (cone from motion), cylinder; combat attacks and axe throws push foliage. Small motors alias against the 1 m texels. Same source.
  - Float atomics are unavailable, so scatter writes use 16.16 fixed point with integer atomics (a measured 40-130 microsecond saving). Same source.
  - Customers read the volume in the same frame (hair, leaves, fur, particles) or a frame late (audio, cloth); a 16-bit-per-channel packed export exists for both. Same source.
  - Debug tools they would repeat: a global override vector (to check all assets react consistently), slice visualisation of the 3D volume, and the Beaufort scale as an authoring reference (leaves rustle at around 2 m/s, small trees sway at around 9 m/s). Same source.
- **Interactive Wind and Vegetation in God of War (Sean Feeley, SIGGRAPH 2019 Advances; GDC 2019)** [desc only; slides PPTX of 349 MB could not be fetched]: abstract lists dynamic, spatially varying 3D wind, interactive boneless tree and leaf sway, ground vegetation with character interaction and secondary motion, and "card clusters" (billboard clouds) for LODs and shadow proxies; also fast texture flood-fill via mip chains (for UV seams/matting), sparse 3D procedural flow with spatially varying rate, a fractal noise that does not shift when scaled, an authoring workflow designed to limit cross-department impact, and a list of failed approaches. Press summary adds goals: player can see their effect on wind, see the wind direction, see spatial variation; "believable not realistic"; consistent grouped look rather than isolated wiggle. https://www.advances.realtimerendering.com/s2019/index.htm , https://80.lv/articles/santa-monica-studio-showed-how-interactive-wind-and-vegetation-were-made-for-god-of-war , https://gdcvault.com/play/1026036/Interactive-Wind-and-Vegetation-in
- Renard's deck states that Feeley's talk covers "logarithmically binned flow maps", dual-height-field grass interaction, card clustering and an O(log n) flood fill (same Renard PDF above).

## 6. Uncharted 4 / The Last of Us Part II (Naughty Dog)

- **The Technical Art of Uncharted 4 (Brinck and Maximov, SIGGRAPH 2016)** [slides + notes]: https://www.advances.realtimerendering.com/other/2016/naughty_dog/NaughtyDog_TechArt_Final.pdf (page: https://www.advances.realtimerendering.com/other/2016/naughty_dog/index.html)
  - Foliage animation uses pivot-based rotation: pivot positions baked into vertex colours (often via UV-shell based authoring), giving hierarchical motion without storing a hierarchy, because the order of rotations in the vertex shader encodes it. Same source.
  - Parameters kept minimal: bend intensity (max angle) and bend speed, plus per-sub-object variation; a time offset modulated by distance to pivot gives organic sway. Vertex normals are rotated with the same axis/angle about the origin (they plan to always enable it). A classic normal-based flutter is still added at leaf and frond tips for high frequency. Same source.
  - Global wind: all foliage is tested side by side in a neutral wind scene to keep amplitudes consistent; a global 2D gust texture projected top-down is sampled by every wind type. Same source.
  - Player interaction: rotate/push sub-objects away from characters by pivot proximity; a particle-written "influence" render target gives unlimited characters and vehicles at the constant cost of one 2D sample per vertex; morph-target blending ("StepMorph") and a wind-gust morph target for extreme gusts. Same source.
  - "Pivot billboards/impostors": cards rotate around a baked pivot rather than the object pivot, which let many camera-facing cards be merged into one object and saved hundreds of draw calls for mid/far foliage. Same source.
  - Fuzz/moss shading (light wrap with tint, fuzz layer, AO fading at glancing angles, micro-shadowing of the sun from AO) is described as also applicable to distant foliage. Same source.
  - Philosophy: build on physical phenomena (joint rotation instead of stacked sines), few parameters, own your frame rate. Same source.
- **TLOU2 SIGGRAPH 2020** [desc only]: the abstract states that most of the world is alpha geometry which has poor rendering pipeline performance and that the talk shows case studies of the most expensive frame parts; no foliage-specific slides were retrieved. https://www.naughtydog.com/blog/naughty_dog_at_siggraph_2020

## 7. Marvel's Spider-Man (Insomniac) and Death Stranding (Decima)

- Spider-Man: only a GDC postmortem abstract was found (asset-count growth, procedural markup of Manhattan); nothing on trees. https://gdcvault.com/play/1026496/-Marvel-s-Spider-Man
- Death Stranding: no dedicated vegetation talk found. It uses Decima, so Guerrilla's Decima material (AA, placement, vegetation) is the closest public reference; Decima SIGGRAPH 2017 states Decima powers Horizon Zero Dawn and Death Stranding. https://www.guerrilla-games.com/read/decima-engine-advances-in-lighting-and-aa

## 8. Red Dead Redemption 2 (Rockstar)

- SIGGRAPH 2019 Advances, Fabian Bauer: abstract covers sky, clouds, fog, volumetrics and ambient lighting only; no vegetation content. https://www.advances.realtimerendering.com/s2019/index.htm
- No public Rockstar talk on trees, foliage, wind or LOD was found. Only community threads about tree LOD pop-in and TAA artifacts turned up (low value, not cited as technique).

## Implications for TreeGenerator

Design notes derived from the sources above (ideas, not copied code).

**Data to export per vertex (GLB/FBX, plus Unity-side decode)**
1. Branch hierarchy level and pivot: bake a pivot position per sub-object (branch/twig/leaf card) into a vertex colour/UV set and a per-vertex hierarchy level (trunk, branch order, leaf). This follows Uncharted 4's pivot-in-vertex-colour approach and Horizon's three-level model. (Sections 1, 6)
2. Normalised scalars: height along the tree (bend), distance from trunk or branch base (branch motion), distance from the branch (leaf flutter), a phase/index offset per branch and per leaf, and baked AO. (Section 1)
3. A per-vertex custom normal set (rounded/spherical canopy normals) plus an optional separate "generalised direction" channel (like Uncharted 4's extra normal set) for wind masks. (Sections 1, 6)
4. Per-leaf-card data: card centre/pivot (so shaders can billboard or flutter around it), leaf thickness (translucency) and tint mask. (Sections 1, 6)

**Node parameters worth exposing**
- Wind-authoring: bend intensity, bend speed, per-level stiffness (trunk/branch/leaf), phase variation, leaf flutter amount. Keep the set small (Uncharted 4 lesson). Also a "wind reference" preview that renders every tree in the same neutral wind to compare amplitudes (Sections 1, 5, 6).
- LOD: counts and triangle budgets per level; a "build LOD up from a lean base" mode (Horizon: LOD1 about 10k, LOD2 about 2.6k, LOD3 about 1.2k, LOD4 about 200 + billboard, LOD5 billboard; Section 1).
- Leaf cards: a separate shadow-caster mesh (cheaper, non-animated, possibly non-alpha-tested) as a second export per LOD (Horizon S2; God of War shadow proxy cards) (Sections 1, 5).
- Card clustering: merge many small leaf cards into larger "card clusters" (billboard clouds) for far LODs and shadow proxies (Section 5 [desc]).

**LOD / impostor plan**
- Near LODs: real geometry with the full wind data. Mid LOD: reduced branches, cards carrying pivots, wind reduced to bend only. Far LOD: a handful of card clusters, then a single billboard or octahedral impostor; fade animation amplitude with distance before switching (Horizon grass practice; Section 1).
- Export LOD0..N plus a billboard in one file, ordered by triangle count, with a pre-computed switch distance or screen-size hint metadata.
- Keep each mesh under 64k triangles / 16-bit indices and few materials per tree; scatter systems can produce hundreds of instances per batch (Section 3).

**Reference shader notes for Unity**
- Alpha: use a coverage-preserving mip chain for the leaf atlas (compute coverage after alpha test, rescale each mip so the 0.5 cut-off keeps that coverage) or alpha-to-coverage with a sharpened alpha; avoids leaves thinning with distance (Section 1).
- Overdraw: offer a depth-prepass variant with equal-depth main pass; note it is a measured win on consoles but must be validated in URP (Sections 1, 3).
- Double-sided leaves: use authored rounded normals and abs-flip the view-space normal Z, instead of relying on geometric normals (Section 1).
- Translucency: product of back-lighting, view-light angle, albedo luminance, thickness and AO, with an artist boost; light wrap with a tint as a cheap alternative (Sections 1, 6).
- Colour variation: tint by a mask texture and per-instance/world value, formula tex*(2*tint*mask + 1 - mask), so palettes can vary by region (Section 1).
- Packing: pack normal/mask/AO into one texture, colour/translucency into another, alpha alone (BC7/BC7/BC4 equivalents on Unity: BC7/DXT5, BC4) (Section 1).
- Wind in shader: global wind sampled once at the object centre for bend, per-vertex pivot rotation for branches, tiny 3D noise driven by wind magnitude for leaves; rotate normals with vertices; "counter wind" by subtracting object velocity for moving objects (Sections 1, 5, 6).
- Interaction hook: expose a global 2D influence texture and a global wind volume sampler so a Unity game can feed character push and gust data without changing the tree asset (Sections 5, 6).

**Process lessons**
- Provide a debug visualiser for pivots/hierarchy and wind amplitude (Uncharted 4 and God of War both stressed this; Sections 5, 6).
- Test every generated tree in a neutral wind side by side with a calibrated library (Section 6).
- Treat temporal AA and motion vectors as part of the foliage contract: animated vertices need prior-frame positions (Section 3).

## Not reachable

| URL | What | Why |
|---|---|---|
| https://www.guerrilla-games.com/media/News/Files/GDC2017_VanMuijden_GPUBasedProceduralPlacementInHorizonZeroDawn.pdf | HZD placement slides | Tool error: file exceeds Firecrawl size limit (also with maxPages) |
| https://www.advances.realtimerendering.com/s2019/Feeley-Advances_in_RTR-Interactive_Wind_in_God_of_War-web.pptx | God of War wind/vegetation slides (349 MB) | Tool error: socket hang up / too large |
| https://www.youtube.com/watch?v=MKX45_riWQA | GoW talk video | Site returned an "update your browser" page; no description |
| https://gdcvault.com/play/1027124/Blowing-from-the-West-Simulating | GoT wind talk | Only the abstract is public (members-only content); no slides in the results |
| https://podwise.ai/episodes/1458666 | GoT wind summary | Tool error: anti-bot (document_antibot) |
| https://www.advances.realtimerendering.com/s2019/slides_public_release.pptx | RDR2 atmosphere slides | Not fetched; abstract shows no vegetation, 232 MB |
| https://imgeself.github.io/ (RDR2 graphics study) | Community frame analysis | Tool errors (connection refused) before it could be read; unverified |
| https://sms.playstation.com/stories/our-gdc-2019-presentations-engagement | Santa Monica GDC 2019 index | Tool error (connection refused); not retried successfully |
| Naughty Dog TLOU2 SIGGRAPH 2020 slides (foliage/alpha) | TLOU2 alpha-geometry optimisation | Page lists abstracts only; slide links not exposed to the scraper |
| Death Stranding / Spider-Man vegetation talks | n/a | No public talk found by search |
| Horizon Forbidden West foliage art talk (beyond McLaren's) | n/a | None found by search |
