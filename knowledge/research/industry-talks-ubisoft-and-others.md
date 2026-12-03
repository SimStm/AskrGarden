---
type: Reference
title: Industry vegetation talks - Ubisoft (Far Cry 5, Snowdrop/Avatar, AC Shadows) and others
description: Concept-level notes from GDC/SIGGRAPH talks and studio posts on placement, LOD/impostors, alpha-test handling, wind and GPU animation of trees and foliage, with implications for TreeGenerator.
tags: [research, industry, vegetation]
---

# Industry vegetation talks: Ubisoft and others

Scope: concepts only, written in my own words. Nothing here is copied code or assets. Confidence is marked per section.
Fetch limits: the Firecrawl backend went down repeatedly during the session, and several PDFs were blocked (see "Not reachable"). Where I only have a third-party summary or an abstract, the section says so (lower confidence).

## 1. Far Cry 5 - "Procedural World Generation of Far Cry 5" (Etienne Carrier, GDC 2018, Ubisoft Montreal, Dunia)

Confidence: MEDIUM. The slides PDF was blocked, so details come from a detailed third-party note-taking write-up of the talk plus the official abstract.

- Abstract: the pitch was filling about 100 sq km of wilderness with terrain that changes daily, using procedural tools for biomes, terrain texturing, water, cliffs. https://www.gdcvault.com/play/1025557/Procedural-World-Generation-of-Far
- Pipeline: Houdini plus Houdini Engine inside the Dunia editor; nightly build machines regenerate world sections so content is fresh each morning; output must be deterministic so section borders and nav-mesh match. https://christianjmills.com/posts/procedural-tools-far-cry-5-notes/index.html
- Smallest generation unit is a 64x64 m terrain "sector". Outputs are an entity point cloud (vegetation, rocks, decals, etc.), terrain textures, height maps, masks and logic-zone IDs, stored as compact buffers for fast editor loading. https://christianjmills.com/posts/procedural-tools-far-cry-5-notes/index.html
- Abiotic inputs for vegetation: occlusion, flow map, slope, curvature, illumination, altitude, and a wind vector map. https://christianjmills.com/posts/procedural-tools-far-cry-5-notes/index.html
- Species competition: every species has a "viability" derived from terrain attributes; the highest accumulated viability wins at a location; viability radius and priority/priority-radius resolve overlaps (trees can have a small priority radius so bushes grow close under them). https://christianjmills.com/posts/procedural-tools-far-cry-5-notes/index.html
- Size classes tied to viability (for example conifers authored at several heights) give tapering at forest edges; a smooth scale percentage between classes avoids visible stair-stepping; random scale and weighted variants (such as a dead-tree variant) add variety. https://christianjmills.com/posts/procedural-tools-far-cry-5-notes/index.html
- An "age" field (signed distance from viability) shapes size distribution to imitate canopy and succession; a density ramp driven by size/age/viability limits instance counts for performance. https://christianjmills.com/posts/procedural-tools-far-cry-5-notes/index.html
- Per-instance tint from gradient ramps driven by viability, age or terrain data (for example water distance); rotation aligned to slope, flat, or the wind vector map, plus jitter. https://christianjmills.com/posts/procedural-tools-far-cry-5-notes/index.html
- Scattered assets write back into terrain: height deformation, ground textures under trunks, masks reused by other species (rocks near a given tree type) and a terrain tint for humidity. https://christianjmills.com/posts/procedural-tools-far-cry-5-notes/index.html
- Lessons: procedural tools carry responsibility for performance and gameplay (dense forest vs AI navigation); keep designs simple; balance automation against manual control. https://christianjmills.com/posts/procedural-tools-far-cry-5-notes/index.html
- Not covered in what I could read: tree mesh construction, LOD counts, leaf shading, wind per vertex. No Far Cry 4/6 vegetation talk was located.

## 2. Avatar: Frontiers of Pandora (Massive, Snowdrop) - GDC 2024

Confidence: HIGH for numbers quoted (from slide PDFs), but no dedicated vegetation-asset talk was found; this is engine/scattering/RT material.

Scatter system and data (Joshua Simmons, "Upgrading the Snowdrop Engine"):
- Over 70 million procedurally placed instances across 2,000+ object types, versus about 4 million hand-placed objects. https://media.gdcvault.com/gdc2024/Slides/GDC+slide+presentations/Simmons_Joshua_Upgrading_the_Snowdrop.pdf
- Scattering is graph-driven and artist-controlled, baked many times a day (about 30 min with 15 machines for the whole map), with a real-time mode for iteration. Works on 128 m sectors; objects may not leave their sector except for a checkerboard of sectors that run first and are allowed to protrude. https://media.gdcvault.com/gdc2024/Slides/GDC+slide+presentations/Simmons_Joshua_Upgrading_the_Snowdrop.pdf
- Placement uses random position, orientation and scale, a downward (or upward, for ceilings) raycast, and explicit 3D colliders instead of 2D footprints so jungle layers do not interpenetrate. Placement is hierarchical: a successfully placed object seeds the next placement nearby, with conditions such as "near water". https://media.gdcvault.com/gdc2024/Slides/GDC+slide+presentations/Simmons_Joshua_Upgrading_the_Snowdrop.pdf
- Bake format per instance in structure-of-arrays form: 1 byte type index, 2 bytes half-float uniform scale, 6 bytes fixed-point position relative to the sector box, 8 bytes packed quaternion = 17 bytes/instance; per sector a type list and bounding box. 70 M instances cost about 1.17 GiB before compression. https://media.gdcvault.com/gdc2024/Slides/GDC+slide+presentations/Simmons_Joshua_Upgrading_the_Snowdrop.pdf
- "Fillers" (no gameplay or physics, culled first when a sector budget is reached) and "micro-detail" (artist-defined spawn points on objects) scale density smoothly per quality setting. https://media.gdcvault.com/gdc2024/Slides/GDC+slide+presentations/Simmons_Joshua_Upgrading_the_Snowdrop.pdf
- Graph objects are packed into a static-mesh system with GPU-driven culling at stream time; impostor data is about 3.4 GiB of the PC package. https://media.gdcvault.com/gdc2024/Slides/GDC+slide+presentations/Simmons_Joshua_Upgrading_the_Snowdrop.pdf
- Lesson: hard per-asset budgets enforced in the editor, and always-on profiling.

LOD and ray-tracing representation (Oleksandr Koshlo, "Ray Tracing in Snowdrop"):
- Distant objects use a last-LOD/proxy mesh system; trees at distance use impostors with baked depth information. https://media.gdcvault.com/gdc2024/Slides/GDC+slide+presentations/Koshlo_Oleksandr_Snowdrop_Custom_BVH.pdf
- Impostors are managed in 256x256 m sectors and are included in the ray-traced world as procedural primitives (traced against impostor depth) so distant tree shadows exist beyond the cascaded shadow range. https://media.gdcvault.com/gdc2024/Slides/GDC+slide+presentations/Koshlo_Oleksandr_Snowdrop_Custom_BVH.pdf
- Ray-traced world uses fixed lower-detail geometry, per-mesh average materials and per-face normals; meshes are randomly pruned in procedural sectors to limit instance count. https://media.gdcvault.com/gdc2024/Slides/GDC+slide+presentations/Koshlo_Oleksandr_Snowdrop_Custom_BVH.pdf
- Alpha-tested vegetation is not alpha-evaluated during ray traversal; each instance gets one constant alpha and hits are rejected stochastically with blue-noise dithering, giving the right expected occlusion for diffuse GI. https://media.gdcvault.com/gdc2024/Slides/GDC+slide+presentations/Koshlo_Oleksandr_Snowdrop_Custom_BVH.pdf
- Meshes with vertex animation need per-instance acceleration structures; most are updated or rebuilt once rather than per frame. https://media.gdcvault.com/gdc2024/Slides/GDC+slide+presentations/Koshlo_Oleksandr_Snowdrop_Custom_BVH.pdf
- A Digital Foundry interview and a Massive artist post on vegetation assets surfaced in search but were not read. https://www.digitalfoundry.net/articles/digitalfoundry-2023-avatar-frontiers-of-pandora-and-snowdrop-the-big-developer-tech-interview

## 3. Assassin's Creed Shadows (Anvil/Snowdrop render domain) - SIGGRAPH 2025 Advances, ray-tracing talk

Confidence: HIGH (slide PDF read). The separate GDC 2025 talk "Rendering Assassin's Creed Shadows" (Nicolas Lopez) was only reachable as an abstract. https://gdcvault.com/play/1035526/Rendering-Assassin-s-Creed-Shadows

- Four seasons (no transitions) with dynamic time of day and 14 weather states; seasons multiply baked GI variants, which motivated a ray-traced probe-based GI. https://advances.realtimerendering.com/s2025/content/Advances%202025%20-%20Raytracing%20the%20world%20of%20Assassin's%20Creed%20Shadows.pdf
- Ray-traced scene is a coarse copy of the raster scene: low LODs, small vegetation and clutter culled, no vertex animation (so no moving vegetation in the RT world), instances culled by solid angle beyond a fixed distance. https://advances.realtimerendering.com/s2025/content/Advances%202025%20-%20Raytracing%20the%20world%20of%20Assassin's%20Creed%20Shadows.pdf
- Vegetation materials support a season colour LUT and a two-channel alpha texture: one channel with leaves fallen (winter), one with leaves present, selected by season index (8 season boundary values). https://advances.realtimerendering.com/s2025/content/Advances%202025%20-%20Raytracing%20the%20world%20of%20Assassin's%20Creed%20Shadows.pdf
- Material baking for RT: average each PBR parameter, alpha-weighted for alpha-tested materials; compute a per-mesh opacity by reprojecting triangles into the alpha texture and averaging covered texels. https://advances.realtimerendering.com/s2025/content/Advances%202025%20-%20Raytracing%20the%20world%20of%20Assassin's%20Creed%20Shadows.pdf
- Alpha-test cost comparison against a full alpha-test reference (Nvidia): forcing opaque after 2 any-hit calls ~85% cost, after 4 ~90%; blue-noise dithering gave no gain; the shipped "opaque approximation" scales triangles by average opacity and treats them as opaque at ~60% cost and near-reference look. Reflections on mirror-like surfaces expose the approximation, so specular falls back to alpha-test with at most 4 any-hits. https://advances.realtimerendering.com/s2025/content/Advances%202025%20-%20Raytracing%20the%20world%20of%20Assassin's%20Creed%20Shadows.pdf
- Dense leaf clusters cause divergent ray times in compute groups (cost of alpha-test in forests). https://advances.realtimerendering.com/s2025/content/Advances%202025%20-%20Raytracing%20the%20world%20of%20Assassin's%20Creed%20Shadows.pdf
- Translucency is thin-only: back-face normal is the inverted front normal; irradiance evaluated on both faces; secondary ray picks the back side with probability t/(1+t), where t is translucency. Foliage translucency is a "more complex" formula (not detailed in the slides read). https://advances.realtimerendering.com/s2025/content/Advances%202025%20-%20Raytracing%20the%20world%20of%20Assassin's%20Creed%20Shadows.pdf
- An ArtStation post by an AC Shadows artist describes the atlas workflow: grayscale-baked areas coloured by a LUT per season, then detail overlays (search snippet only; page blocked, LOW confidence). https://www.artstation.com/artwork/EzwAq8

## 4. Alan Wake 2 (Remedy, Northlight)

Confidence: MEDIUM. Official Remedy blog read in full; the vegetation skinning talk (GDC 2024, Kiya Kandar) was found but the slides could not be fetched.

- Forests are driven by a shader-based vegetation system built on a GPU-only skinning system; full character-style bone rigs are used on all foliage, with "art-driven" bone shaders (artists write shader code hooked into the skinning API). https://www.remedygames.com/article/how-northlight-makes-alan-wake-2-shine
- Scale: almost 300,000 bones processed per frame in the Cauldron Lake area. https://www.remedygames.com/article/how-northlight-makes-alan-wake-2-shine
- Skinned foliage also suits ray tracing, since all foliage motion is skinning rather than arbitrary vertex shaders. https://www.remedygames.com/article/how-northlight-makes-alan-wake-2-shine
- Wind: a global strength field built from signed-distance "wind boxes" (primitives) with smooth stateless transitions, used e.g. for indoor/outdoor areas and a moving box in a car; affects physics, particles and cloth. https://www.remedygames.com/article/how-northlight-makes-alan-wake-2-shine
- Mass vegetation placement uses an ECS-based "Scattering tool". https://www.remedygames.com/article/how-northlight-makes-alan-wake-2-shine
- GPU-driven pipeline with mesh shaders culls meshlets down to single-pixel precision; transparency via moment-based OIT in three resolutions (fog and effects, not specifically leaves). https://www.remedygames.com/article/how-northlight-makes-alan-wake-2-shine
- Talk abstract: skinning pipeline built for dense environments made mostly of animated vegetation geometry. https://gdcvault.com/play/1034310/Large-Scale-GPU-Based-Skinning
- Related arXiv paper on large-scale GPU skeletal animation cites the Remedy talk and an optimization of Gateau's scheme (not read). https://arxiv.org/pdf/2505.06703

## 5. God of War (Sony Santa Monica) - SIGGRAPH 2019 Advances (outside the listed studios, abstract only)

Confidence: LOW (abstract; PPTX is 349 MB and was not fetched).

- Spatially varying 3D wind simulation, boneless tree and leaf sway, ground-vegetation interaction with secondary motion, and card clusters (billboard clouds) used both as LODs and as shadow proxies; also texture flood-filling via mip chains for UV seams, sparse 3D flow and scale-stable fractal noise; also a review of failed approaches. https://www.advances.realtimerendering.com/s2019/index.htm
- Slides: https://www.advances.realtimerendering.com/s2019/Feeley-Advances_in_RTR-Interactive_Wind_in_God_of_War-web.pptx

## 6. CD Projekt (REDengine 3 / Witcher 3)

Confidence: LOW (abstracts and search snippets only).

- GDC 2014 "Landscape Creation and Rendering in REDengine 3" (Marcin Gollent) described automating terrain and vegetation editing; vegetation coverage generated procedurally offline and in real time, LOD management. https://gdcvault.com/play/1020197/Landscape-Creation-and-Rendering-in
- A community copy of the slides exists on Scribd but was not fetched. https://www.scribd.com/document/369764097/Gollent-Marcin-Landscape-Creation-And
- A press snippet says Witcher 3 used SpeedTree for forests (art producer quote); not read in detail.

## 7. Other items found but not read

- Microsoft Flight Simulator: only community forum threads on tree impostors/billboards surfaced; no developer talk found. https://forums.flightsimulator.com/t/lod-problems-trees-fix-revisited/296923
- Destiny/Bungie renderer talk mentions leaf render features and tree instancing special cases (snippet only). https://advances.realtimerendering.com/destiny/gdc_2015/Tatarchuk_GDC_2015__Destiny_Renderer_web.pdf
- SDF dynamic occlusion talk notes it suits foliage but ray-march cost is high (snippet). https://advances.realtimerendering.com/s2015/DynamicOcclusionWithSignedDistanceFields.pdf

## Implications for TreeGenerator

Data to export (per tree asset)
1. Per-vertex hierarchy data for wind: branch level/depth, normalized position along branch, branch-local pivot or phase (these map to the bone-style hierarchy used by Remedy, but baked into vertex channels for Unity). Offer an alternative "bone export" mode (trunk plus branch chain plus leaf-cluster bones) since Alan Wake 2 and God of War show skinned/boneless-hybrid sway scale well and works with ray tracing.
2. Per-leaf-card data: pivot, plane normal, a per-leaf random phase, and a stable per-tree seed.
3. Season-ready leaf data: a two-state alpha convention (leaves-present / leaves-fallen channel in one atlas texture) plus a grayscale-tintable atlas so a colour LUT can recolour per season (AC Shadows).
4. Tint channel and variation seed per instance, for scatter-time colour variation (Far Cry 5 instance tinting).
5. A compact "placement metadata" block: species tag, size class, height in metres, collision capsule(s) (3D collider, not only footprint), viability preferences (slope/altitude/occlusion/water-distance ranges), and optional write-back masks (trunk-base radius for ground texture/deformation).

Node parameters worth adding
- Size-class generator: emit N size variants of one species (for example 50/40/30 m) plus a dead/damaged variant with weights, so a scatter tool can taper forest edges.
- Collider output node (capsules for trunk, optional crown proxy) for non-overlapping scatter.
- Wind-weight bake node: choose levels (trunk, primary branch, secondary, twig, leaf) and falloff, write to vertex channels.
- Opacity/average-material bake node: compute average alpha coverage per mesh and per LOD, to allow an "opaque approximation" LOD for ray tracing (scale cards by coverage, no alpha test).

LOD / impostor plan
- LOD0-2: full mesh with leaf cards; LOD3: simplified branches plus merged card clusters ("billboard clouds"); last LOD: impostor. Use card clusters as both LOD and shadow proxy (God of War, abstract).
- Impostor: octahedral or multi-view with baked depth (Snowdrop uses baked-depth impostors for trees); export depth so distant shadows/parallax work, and keep impostor atlas data small (Avatar impostors were a notable share of package size).
- Provide an RT/shadow proxy LOD: low-poly, coverage-scaled opaque geometry with no vertex animation (matches AC Shadows and Avatar RT worlds).

Unity reference shader notes
- Support alpha-to-coverage or alpha-test with hashed/blue-noise dithering variants as options; keep leaf cards opaque-alpha-tested for deferred/RT, and use an average-opacity constant for any ray-tracing path.
- Translucency: thin-surface model using inverted back-face normal and a translucency scalar; light transmitted through leaf = translucency x albedo; expose it as a single mask plus a thickness constant.
- Season support in the shader: LUT sampling driven by a grayscale mask, and an alpha channel switch between leaves-present and leaves-fallen.
- Wind: sample a global wind field texture (and optionally SDF-box strengths with indoor/outdoor zones), combined with per-vertex hierarchy weights and per-leaf phase; keep an optional bone-driven path.
- Per-instance tint via instance data (MaterialPropertyBlock/GPU instancing), matching scatter-time tints.

Scatter/pipeline lessons to mirror
- Deterministic generation with a fixed seed, sector-based processing, and budgeted filler/micro-detail classes.
- Packed instance format as a benchmark: about 17 bytes per instance (type, scale, position, quaternion); TreeGenerator's own scatter export should aim for a similarly compact layout.

## Not reachable

- Far Cry 5 slides PDF (https://ubm-twvideo01.s3.amazonaws.com/o1/vault/gdc2018/presentations/ProceduralWorldGeneration.pdf) - tool error "document_antibot" (site restriction/antibot). Also guessed media.gdcvault.com PDF path - same antibot error.
- ArtStation AC Shadows foliage page (https://www.artstation.com/artwork/EzwAq8) - tool error "document_antibot".
- Remedy slides (https://presentations.remedy.fi/large-scale-gpu-based-skinning-for-vegetation-in-alan.ppsx) - tool error (socket hang up / connection refused); backend outage, not a site restriction. Same for the GDC Vault abstract page of the talk after the first search, and arXiv 2505.06703 full text.
- God of War SIGGRAPH 2019 slides PPTX (349 MB) and Santa Monica Studio GDC 2019 page (https://sms.playstation.com/stories/our-gdc-2019-presentations-engagement) - tool errors (backend outage), not attempted for the PPTX because of its size.
- Not found at all: Far Cry 4/6 vegetation talks, Assassin's Creed Unity/Origins/Odyssey/Valhalla vegetation talks, The Division vegetation, a dedicated Avatar vegetation GDC talk, Frostbite/Battlefield vegetation talks, Forza Horizon foliage, Microsoft Flight Simulator developer talk, Witcher 4 UE5 foliage, Call of Duty foliage papers, Kingdom Come Deliverance CryEngine vegetation. Search engine returned irrelevant results for those queries and the tool backend failed before further attempts.
