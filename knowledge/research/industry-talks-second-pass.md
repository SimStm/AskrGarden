---
type: Reference
title: Industry vegetation techniques - second pass (Nanite Foliage, hashed alpha, RT foliage, MSFS, others)
description: Gap-filling research on game tree/foliage techniques - hashed alpha and alpha-to-coverage, Nanite Foliage and the Witcher 4 tech demo, Alan Wake 2 GPU skinning (abstract only), NVIDIA and AMD ray-traced foliage papers (2026), Microsoft Flight Simulator tree pipeline, Activision geometry pipeline. Concepts only, with sources and confidence.
tags: [research, industry, vegetation]
---

# Industry vegetation techniques - second pass

Scope: gaps left by `industry-talks-sony-rockstar.md` and `industry-talks-ubisoft-and-others.md`. All text is paraphrased (concepts only). Confidence per section: HIGH = primary source read in full; MEDIUM = primary source read but partial or secondary summary of a primary source; LOW = abstract or secondary summary only.
Tooling note: the Firecrawl backend was flaky late in the session (ECONNREFUSED); items that failed for that reason are marked "tool error", items that failed with "document_antibot" are marked "site restriction".

## 1. Hashed Alpha Testing (Wyman and McGuire, I3D 2017) - HIGH

Problem: an alpha-tested leaf card loses coverage with distance for three reasons. Mipmapping box-filters the alpha channel, so average alpha in coarse mips drops far below the 0.5 cutoff (worse when artists pad the texture). The test is binary, so thin shapes erode pixel by pixel until they vanish. And sub-pixel billboards miss the raster grid. Source: https://cwyman.org/papers/i3d17_hashedAlpha.pdf

Method:
- Replace the fixed cutoff with a threshold taken from a hash of object-space position (3D, to decorrelate overlapping layers), so expected coverage equals the alpha value. Plain per-pixel random thresholds give the right coverage but shimmer.
- Make the noise stable: hash coordinates anchored to the whole object (the entire tree, not each leaf, because per-leaf frames become sub-pixel), quantised at roughly pixel scale using screen-space derivatives, with a log-scale blend between two noise scales so it does not pop under camera zoom. The interpolated hash must be remapped through a CDF to stay uniformly distributed, otherwise noise variance strobes. Source: same paper.
- Fade the noise in with texture LOD (hash contribution scaled by a quadratic ramp that reaches full strength around mip 6; scale the ramp input by anisotropy), so nearby leaves keep the crisp edges of a normal alpha test. Source: same paper.
- Use premultiplied alpha in the leaf texture; otherwise colours bleed from transparent texels when the threshold is below 0.5 and produce halos. Source: same paper.
- Alpha-to-coverage is the same idea with n regular thresholds; the fix for its layer correlation (leaves look single-layered and too transparent) is a hashed per-fragment offset and odd stride over the sample thresholds. Source: same paper.
- Cost measured on a GTX 1080 at 1080p: about +0.1 to +0.3 ms for typical foliage scenes, all ALU, no extra fetches (examples: 386k-triangle beech 0.39 ms classic vs 0.50 ms hashed; 3M-triangle UE3 foliage map 2.52 vs 2.86 ms). Pure stochastic was 2-4x slower in their prototype. Source: same paper.
- Test assets were XFrog trees with 50-75 percent transparent texels, which disappear quickly under normal alpha testing. Source: same paper.

Related practice: the alpha-mip-recalibration trick (rescale the alpha cutoff per mip level so coverage is preserved) is cited there from Castano 2010 (The Witness blog) and a later alpha-distribution paper; both are cheap and bake-time, so they suit an exporter. Source (secondary, citing both): https://app.cinevva.com/blog/2026-05-11-foliage-overdraw (LOW confidence blog; the paper above independently confirms Castano).

## 2. Alpha-to-coverage in practice (Ben Golus article, via an interactive explainer) - MEDIUM

The Golus Medium article itself was not reachable (site restriction, document_antibot). The kai.graphics emulator is a third-party interactive reimplementation of it, read in full. Source: https://kai.graphics/alpha-to-coverage-emulator/
- A2C turns fragment alpha into an MSAA sample mask, i.e. an antialiased alpha test that still uses depth sorting instead of blending.
- Hardware differs: some GPUs give only (MSAA count + 1) coverage levels (banded); some use 2x2 dither patterns; some move bits around so overlapping leaves of different alpha mix more like real blending; some mobile GPUs use 4x4 patterns. On some architectures, a pixel covered at higher alpha always fully hides a lower-alpha layer, which makes dense foliage look wrong.
- Overlapping leaf layers on architectures that preserve coverage of one leaf before drawing the next look brighter in the dense interior of a bush, so appearance can change by GPU.
- A 1 px feathered alpha edge in the leaf texture gives antialiased but sharp silhouettes under A2C; a wide blurry edge works only at full resolution.
- Practical consequence: A2C needs MSAA; deferred or TAA-only pipelines should use hashed alpha plus TAA instead (the cinevva blog states the same; LOW).
Golus original: https://medium.com/@bgolus/anti-aliased-alpha-test-the-esoteric-alpha-to-coverage-8b177335ae4f (not read).

## 3. Nanite Foliage and the Witcher 4 UE5 tech demo (Epic docs, CD Projekt blog) - HIGH for Epic docs, LOW for the demo itself

Primary source: Epic documentation for Nanite Foliage and Nanite Assemblies (UE 5.9, feature labelled experimental).
- Authoring stance: the "old way" is rejected - alpha-masked cards (overdraw plus mask cost, flat look), 100 percent triangle trees (poor cluster culling and simplification, huge disk size) and WPO wind (per-vertex cost, material-binned raster dispatches, and conservative cluster bounds because bounds must be padded by a worst-case max displacement). Source: https://dev.epicgames.com/documentation/unreal-engine/nanite-foliage?lang=en-US
- Three systems: Assemblies (micro-instanced "parts" such as twigs/fronds placed on a base mesh, up to 65k parts per assembly, single layer of instancing only), Voxels (distant aggregate geometry becomes near-pixel voxels instead of billboards or hand LODs) and Skinning (wind through a bone hierarchy instead of WPO, so cluster bounds come from skinning matrices). Source: same page.
- Reported numbers: demo tree of 41 million triangles from 12 unique part meshes, 2160 part instances, 850 bones; biggest demo tree asset went from about 3.5 GB to about 29 MB on disk using assemblies; streaming memory for one tree in one view fell from about 36 MB to about 2.7 MB; this enables about 500k instances of dozens of tree variants, each 1-10 million triangles; 100k bones animate in about 0.1 ms GPU. Sources: https://dev.epicgames.com/documentation/unreal-engine/nanite-foliage?lang=en-US and https://dev.epicgames.com/documentation/unreal-engine/nanite-assemblies?lang=en-US
- Assembly LOD: parts render as individual instances up close; at distance their root clusters are merged into the base mesh's hierarchy down to a single cluster, so parts lose identity and per-instance material data is not available. Skeletal assembly parts are rigid (bind pose only) at present; parts are bound to one or more bones with weights. Source: assemblies page.
- Voxel LOD: when simplifying clusters of voxel-enabled meshes, the builder voxelises into clusters of at most 128 bricks of 4x4x4 voxels and switches from triangles to voxels when the voxel representation has lower error. Voxel clusters are binned separately, bucketed by depth and rasterised front to back. Instead of one normal per voxel, a normal distribution is stored (in vertex-colour alpha) and a normal is picked stochastically per pixel when writing to the G-buffer. Source: nanite-foliage page.
- Wind: Dynamic Wind plugin classifies bones into simulation groups (data imported from JSON/USD) and drives an instanced skinned mesh component; only a global wind direction, no collision. Animation stops below a screen-size threshold (default one tenth of object screen size; wind can still affect far trees where cheap); disabled instances fall back to an unskinned fixed-function bin in bind pose; shadow-map caching wants animation disabled in the distance. Source: same page.
- Authoring tools: assemblies can come from USD with dedicated schemas (assembly root, external ref, skeleton binding), from editor utilities, from a PCG graph, or from the Procedural Vegetation Editor, a graph editor that simulates growth from hormone distribution and adaptive response. Source: assemblies page.
- CD Projekt blog (marketing summary): Nanite Foliage is one of five technologies shown in the tech demo (with FastGeo streaming, Mass, ML Deformer, Unreal Animation Framework), used for the dense forests around Valdrest in the Kovir region; says the technique abandons earlier industry standards. No technical numbers beyond Epic's. Source: https://www.cdprojektred.com/en/blog/149/working-with-epic-to-debut-the-witcher-4-unreal-engine-5-tech-demo-at-unreal-fest . The CDPR talk "Road to 60FPS in The Witcher 4 Unreal Engine 5 Tech Demo" (Unreal Fest 2025) exists on video, not read: https://www.youtube.com/live/0X6amtHcrUE?feature=shared&t=1191
- Caveat on a secondary blog claim: Cinevva says UE masked-material foliage is cheaper via Nanite programmable raster and that Nanite favours opaque high-poly trees over masked cards. This agrees with Epic's own "avoid alpha masking" stance (LOW source: https://app.cinevva.com/blog/2026-05-11-foliage-overdraw).

## 4. Alan Wake 2 - "Large Scale GPU-Based Skinning for Vegetation" (Remedy, GDC 2024, Kiyavash Kandar) - LOW (abstract plus citing paper)

Slides not read (tool error on presentations.remedy.fi; GDC Vault page shows the abstract only). Abstract: new GPU skinning pipeline for dense forests, plus a compute-shader skeleton animation system evaluating rigs at runtime; aims at performance targets, artist-friendly features, and full representation in the Northlight ray-tracing path. Source: https://gdcvault.com/play/1034310/Large-Scale-GPU-Based-Skinning
A 2026 ACM paper and a trade write-up state Alan Wake 2 fully skins its foliage for ray tracing and shares a handful of animated variants per plant model, so plants repeat their motion (secondhand, LOW). Sources: https://www.jonpeddie.com/news/amd-nvidia-rework-foliage-rendering/ and https://dl.acm.org/doi/10.1145/3820021 (search snippet only; the ACM page itself returned document_antibot).

## 5. NVIDIA - "Real-time Path Tracing of Massive Dynamic Foliage" (HPG 2026) - HIGH (slides read) 

Source: https://highperformancegraphics.org/2026/_assets/slides/Dietger_slides.pdf (slides); summary at https://www.jonpeddie.com/news/amd-nvidia-rework-foliage-rendering/
- Test set: 230 production plant models of 10k-20M triangles, 60M instances over 5x5 km; every plant is a skeleton of dozens to thousands of bones with rigid parts attached, driven by a simulated wind field. Result: about 60 fps on one RTX 4090 at 1440p upscaled to 4K, 1 sample per pixel with a denoiser. (JPR summary.)
- Ray tracing cannot deform in a vertex shader, so each unique deformed plant needs its own acceleration structure; this does not scale. The design instead animates rigid parts by instancing at medium and far range and keeps only the near field as true skinned geometry.
- Skeleton LOD: merge bones and their parts to cut instance count, with a first-order, linear-in-wind-strength error bound used to decide merges greedily. Key idea: a foliage LOD does not need to match an exact pose, it needs to match the distribution of motion, so rigidity coefficients of the merged bones are refit to equal the variance of the displacement (reported as an order of magnitude lower error than pose matching); coefficients are lerped to cross-fade between LODs.
- Mesh LOD: ordinary edge-collapse thins out leaves and needles, so they filter collapses against an estimated local feature size (a collapse is allowed only well below the size at which the feature would degenerate). Remaining dense twig geometry is chunked with oriented bounding boxes and, where memory-cheaper, replaced by three perpendicular proxy planes carrying opacity micromaps; projected area is renormalised using dithered partial opacity; shading data (material, compact normal in the proxy frame, quantised UV) is baked per micro-triangle at 16x supersampling; view-dependent normal bias corrects the distorted normal distribution of plane projections. Final LOD is three planes per plant.
- Reuse: all LODs share cluster acceleration structures in a common plant space; twigs are flattened after simplification (flattening unsimplified twigs would grow asset memory about tenfold).
- LOD selection: an offline dynamic-programming pass picks a small LOD set per asset minimising memory (about 70 s CPU for all 230 models per JPR); transition distances come from screen-space error limits (1 px for edge contraction, 4 px for impostors and instance merging per JPR); runtime picks LOD by realised resolution, FOV, density and local wind strength, with looser limits for occluded plants. The temporal denoiser is relied on to hide LOD shading transitions.
- Beyond an animation cutoff distance (derived from the merge error bound) plants become rigid single instances; far small plants are stamped into terrain, far large ones are baked into aggregate meshes per group (JPR). Partitioned top-level structure updates were about 6x faster. Code release was announced for autumn 2026 (not verified).
- Known gaps stated in the summary: close-range hero trees still need real skinning and per-leaf motion; translucent foliage and distant baked appearance are future work.

## 6. AMD - "Ray Tracing Massive Amounts of Animated Geometry" (tetrahedral cages, HPG 2026) - HIGH (blog read; paper not read)

Source: https://gpuopen.com/learn/ray-tracing-massive-amounts-animated-geometry/ ; paper page https://dl.acm.org/doi/10.1145/3820014 (snippet only)
- Idea: build a coarse tetrahedral cage around each static mesh, split the mesh into small pieces keyed to tetrahedra with static mini-BLASes built once and shared. At runtime only the cage deforms and rays are transformed into the rest-pose space of the tetrahedron they enter. Animation cost scales with cage size, not triangle count; the deformation is a piecewise-linear approximation.
- Demo: 25k independently animated plants, 2.8 billion triangles at top LOD, about 500 million per frame after LOD, over 60 fps at 1080p on an RX 9070 XT; classic BLAS updates would need about 80 GB and over 300 ms; with cages 1.7 GB and 3.3 ms (the last two per the JPR summary of the same demo).
- Suited to connectivity-preserving motion (vegetation, grass, crowds); unsuited to topology change, fine-scale motion or sharp deformation. Cages can be created for skinned, keyframed and static objects; an AMD header-only library was announced.
- Relevance to us is the idea, not the ray-tracing pipeline: a coarse deformation cage as an animation LOD that is independent of mesh density.

## 7. Microsoft Flight Simulator terrain and trees (Asobo, GDC 2022 Advisory Board talk, Lionel Fuentes) - HIGH

Source: https://www.asobostudio.com/files/inline-images/Designing_Terrain_System_Fuentes_Lionel.pdf
- Scale: 23 million generated trees, 6.3 million in the frustum at once. Per-tile vegetation data at two quadtree LODs (13 and 15), computed in the cloud: a tree mask from machine learning, then points drawn by Halton sampling so the set is uniformly distributed at any density and density can be chosen at draw time.
- Species chosen by rules from biome data; heights sampled from the terrain model on the CPU; tree colour sampled from the aerial imagery so distant trees fade into the ground colour. "No trees in water" and "trees do not float" were handled as constraints in the marker graph.
- Rendering: 3D octahedral impostors; one draw call per species per tile; the vertex buffer holds one vertex per tree (instance data expanded on the GPU); impostors are drawn on top of photogrammetry meshes because baked-in trees there are not good enough.
- Terrain data is organised as small "marker" state machines with dependencies and a reload mechanism so third-party add-ons and data updates do not break existing content; vegetation masks are just one marker type. Useful as a model for versioned, data-driven placement.
- Large-world handling: double-precision CPU positions, inverted depth, and a camera-anchored local space on the GPU.

## 8. Activision Research (Call of Duty) - LOW

- "Geometry Rendering Pipeline Architecture" (Drobot, 2021): the geometry pre-processing pipeline merges inputs including simple but overdraw-heavy foliage models into optimised intermediate formats; mixes Forward+ with visibility-buffer style shading; includes comparative performance in alpha-test overdraw scenes. Only the abstract was read; slide deck is a PPTX that was not fetched. https://research.activision.com/publications/2021/09/geometry-rendering-pipeline-architecture (deck: https://www.activision.com/cdn/research/reac2021_geometry_pipeline_rendering_architecture_final.pptx)
- "Adaptive Voxel-Based Order-Independent Transparency" (Drobot, 2026): OIT adoption in the CoD engine; abstract only, not foliage-specific. https://research.activision.com/publications/2026/adaptive-voxel-based-order-independent-transparency
- The publications index otherwise has no foliage or LOD paper. https://research.activision.com/publications

## 9. SIGGRAPH Advances in Real-Time Rendering 2026 - checked, no vegetation talk

The 2026 syllabus (Activision, EA SEED, Sony, IO Interactive, Roblox, Meta) lists path tracing radiance cache, PSSR upscaling, variable-rate ray tracing in CoD, volumetric effects, Roblox SLIM (cloud-generated device-adaptive lightweight representations of user content), and adaptive tessellation; none is about vegetation. SLIM is the only loosely relevant idea (automatically generated LODs for arbitrary content). Source: https://advances.realtimerendering.com/s2026/index.html . Earlier years (2015-2025) were not re-swept in this pass beyond what the first two files already cover.

## Implications for TreeGenerator (new versus the two existing files)

1. Export-side alpha hygiene. Bake leaf textures as premultiplied alpha with colour dilation, give them a 1 px feathered edge, and offer an optional per-mip alpha-cutoff/coverage rescale at atlas build time. These are bake-time and engine-agnostic, and address distant-leaf disappearance regardless of whether Unity uses alpha test, A2C or hashed alpha. (Sections 1, 2.)
2. Provide a hashed-alpha shader recipe for Unity (not just alpha clip): hash on object-space (tree-root) position, quantised by derivatives, faded in by mip level. Because it needs a stable per-tree object-space coordinate, the exporter should keep the tree root as the mesh origin and avoid baking per-leaf pivots into positions that the shader would then use as the hash input. (Section 1.)
3. Wind data should be motion-distribution-aware at LOD level. Instead of the usual strategy of attenuating vertex-colour wind weights per LOD, store per-LOD amplitude and frequency such that the variance of displacement matches the full tree, and lerp it across LOD boundaries; allow a cutoff distance where animation stops entirely. Compute an animation-error bound from the bone/branch hierarchy to set that distance automatically. (Sections 3, 5.)
4. Feature-size-aware simplification. For the LOD node, constrain edge collapses by the local feature size so leaves and twigs are not thinned; for dense twig clusters prefer replacing them by a few proxy planes with baked (dithered) opacity over triangle reduction. Our own node graph can emit this directly because it knows the twig/leaf cluster structure. (Section 5.)
5. Assembly-style output as an optional mode: export a trunk and main branches as a base mesh plus a library of twig "part" meshes with a per-part transform and bone binding list (USD-like), alongside the flat GLB. Epic's numbers (3.5 GB to 29 MB on disk) show why a procedural generator that already has instanced twigs should keep them as instances instead of flattening. Plan a flatten step for engines without instancing. (Section 3.)
6. Aggregate voxel/normal-distribution idea for far LOD: store a compact distribution of normals (not a single normal) for far clusters or impostors. Cheap to bake from our known geometry. (Sections 3, 5.)
7. Placement: Halton (low-discrepancy) point sets give density that can be changed at runtime without reshuffling; combine with species rules from a biome map. (Section 7.)
8. Versioned, dependency-tracked data nodes (Asobo markers) match our node-graph idea: nodes should be re-evaluable when upstream data changes without invalidating published exports. (Section 7.)
9. Animation LOD via a coarse deformation cage is a possible future alternative to bone merging for ray-traced or very dense contexts; low priority for Unity first. (Section 6.)

## Not reachable

| URL | What | Why |
|---|---|---|
| https://media.gdcvault.com/gdc2018/presentations/Procedural_World_Generation_of_Far_Cry_5.pdf | Far Cry 5 slides | Site restriction: tool error document_antibot (retried per brief) |
| https://dl.acm.org/doi/10.1145/3820021 | NVIDIA foliage paper full text | Site restriction: document_antibot (HPG slides were read instead) |
| https://medium.com/@bgolus/anti-aliased-alpha-test-the-esoteric-alpha-to-coverage-8b177335ae4f | Golus A2C article | Site restriction: document_antibot on Medium; second attempt at bgolus.medium.com failed with tool error (ECONNREFUSED) |
| https://www.digitalfoundry.net/articles/digitalfoundry-2025-witcher-4-unreal-engine-5-deep-dive-tech-interview | Witcher 4 tech interview | Site restriction: document_antibot |
| https://presentations.remedy.fi/large-scale-gpu-based-skinning-for-vegetation-in-alan.ppsx | Alan Wake 2 GPU skinning slides | Tool error: socket hang up (retried once, not a confirmed site block); GDC Vault page itself is abstract-only |
| https://media.gdcvault.com/GDC2014/Presentations/Gollent_Marcin_Landscape_Creation_and.pdf | Witcher 3 REDengine 3 landscape/vegetation slides | Tool error: ECONNREFUSED twice (backend down, not a site block); worth one more retry |
| https://www.activision.com/cdn/research/reac2021_geometry_pipeline_rendering_architecture_final.pptx | CoD geometry pipeline deck | Not fetched (PPTX, size) |
| https://www.slideshare.net/slideshow/frostbite-rendering-architecture-and-realtime-procedural-shading-texturing-techniques-presentation/916077 | Frostbite procedural foliage/terrain slides (older, 2007-era) | Not fetched (budget; likely anti-bot) |
| https://dl.acm.org/doi/10.1145/3820014 | AMD paper full text | Not fetched; GPUOpen blog summary used |
| https://www.youtube.com/live/0X6amtHcrUE?feature=shared&t=1191 | CDPR "Road to 60FPS" talk | Video; not transcribed |

Not found by search (queries returned irrelevant results): Frostbite/Battlefield (1, V, 2042) vegetation talks; SEED vegetation; Forza Horizon 4/5 foliage developer talks (only an ArtStation portfolio post for Forza Horizon 6 surfaced); Kingdom Come: Deliverance vegetation; Far Cry 4/6, Assassin's Creed Unity/Origins/Odyssey/Valhalla and The Division vegetation or wind talks; any developer talk on Microsoft Flight Simulator trees other than the Asobo terrain deck above.

## Source reliability notes

- Cinevva blog (https://app.cinevva.com/blog/2026-05-11-foliage-overdraw) is a non-primary compilation that cites many canonical talks; its numeric claims (for example 8-15x overdraw dropping to 1-2x, 4-6x total foliage frame cost) are not traceable to a specific talk and should not be used as measured data.
- Jon Peddie Research is a trade summary of the two HPG 2026 papers; where numbers appear only there they are marked as such above.
