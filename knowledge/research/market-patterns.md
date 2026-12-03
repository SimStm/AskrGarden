---
type: Reference
title: Market patterns - tree generator taxonomy, parameters, textures, export data
description: Cross-tool synthesis of node taxonomy, recurring parameter patterns, texture binding and engine export data, ending with design implications for TreeGenerator.
tags: [research, patterns, trees, textures, export, design]
---

# Market patterns synthesis

Based on [market-tools.md](market-tools.md). Sources are listed there; this file only synthesises.

## 1. Common node / generator taxonomy

Almost every tool reduces to a rooted hierarchy with a small set of node roles:
- **Root / tree**: global seed, units, global quality, wind and LOD policy.
- **Axis generators** (trunk, bough, branch, twig, root): the same node type reused at every level; level is implied by depth in the graph (SpeedTree Branch, Unity branch groups, EZ-Tree per-level arrays, Weber-Penn levels).
- **Attachment generators** placed on a parent axis: leaves, fronds, flowers, fruit, caps. Leaves are terminal (Unity leaf groups cannot have children).
- **Volume / zone nodes**: a parent that is not a branch (SpeedTree Zone, Unreal point scatter) used for shrubs, ground cover, multi-trunk starts.
- **Force / environment objects**: directional or volume forces, collision or exclusion volumes, ground plane, light (for shade-driven growth).
- **Post-process / output nodes**: pruning, mesh building, atlas/packing, wind baking, LOD, export (Unreal PVE separates growth data from mesh building, and only mesh data reaches Export).

Two architectural styles exist: (a) fixed hierarchy with property panels (SpeedTree, Unity, Sapling), and (b) free node graph with data flowing between typed stages (Unreal PVE, Houdini, Blender Geometry Nodes). The two-stage idea "skeleton first, mesh later" appears in the second style and is what makes texture, LOD and wind passes cheap.

## 2. Recurring parameter patterns

- **Per-level / per-parent curves**: values are scaled by a curve along the parent (SpeedTree parent curves, Unity growth scale/angle curves, Sapling down-angle varying along parent, EZ-Tree start 0-1). Profile curves along the node itself drive radius taper, wind weight, noise.
- **Count rules**: frequency or count per parent plus a distribution mode (regular interval, random, whorled/steps, phyllotaxy styles, at-bends/bifurcation, at-origin). Boundaries (first/last along parent) and clipping.
- **Angles**: start/down angle from parent direction, roll/rotate angle around the parent (golden-angle style phyllotaxy), alignment toward world up, unify for opposite pairs.
- **Length and radius**: composed values (absolute + fraction of parent + fraction of radius) with clamps; radius of a child as a fraction of parent radius at the attachment point, clamp to parent; taper along length; length/radius ratio kill to drop hairlike branches.
- **Shape forces**: gravity/drop, upward or sun attraction (phototropism), ancestor attraction, straightness, twist, curl, zigzag, noise (early vs late), directional force with strength, per-branch curvature and back-curvature (two-part bend).
- **Pruning**: by position (curve), by orientation (up/down/interior), by ground contact, by envelope shape (Sapling prune envelope), by random knockout, by thinness. Mostly applied as a final pass on a generated skeleton.
- **Breaks and splits**: probabilistic split into two open ends and broken branch with an end cap.
- **Randomness**: one global seed plus per-node seeds, with per-property variance; changing one node seed re-rolls only that group; deterministic reproduction is a core promise (Unity tree seed vs group seed; SpeedTree seed groups and variance; EZ-Tree single seed).
- **Resolution knobs**: length segments and radial segments each as absolute + relative-to-size, with curvature-adaptive optimisation, scaled down per LOD.
- **Season / growth time**: some tools expose age or season sliders that animate shape and material swaps.
- **Simulation-driven growth** (Grove, Unreal Grower, Procedural Foliage): light/shade competition, apical dominance-like hormone ideas, resource-based branch death; they produce an organic result but cost compute and are less predictable.

## 3. Texture-binding patterns

- **Bark**: tileable PBR set mapped with U around the circumference and V along the length. Key decisions: integer U repeats for seamless wrap (scaled with radius so texel density stays constant, as in SpeedTree and the Grove's auto-scaling), V repeat tied to length with aspect preservation and taper skew correction, optional U twist, random U/V offsets per branch to avoid visible repetition, tiling free vs "0-1 patch" UVs (patches are needed for atlasing at the price of duplicated seam vertices), blending of bark textures at child-parent junctions using vertex alpha and normal bending to hide seams.
- **Material variety on trunks**: choose bark materials by weight/location/generation; unique base texture at the trunk base and tiling above; bark-feature vertices from material meshes.
- **Leaves**: cutout alpha cards (single quad, crossed quads, or custom mesh), texture atlas with several leaf variants chosen by weight, rounded/puffy normals to avoid flat cards, vertex-normal editing for clustered foliage, billboards need bright centres and dark edges in the texture (Unity), subsurface/translucency colour + amount for backlit leaves, alpha cutoff threshold, two-sided rendering flag that can force material splitting on export.
- **Fronds/grass/ferns**: strips deformed along a spine with a contour curve.
- **Map slots seen**: albedo/colour, opacity, tangent-space normal, gloss (inverse roughness) or roughness, specular, metallic (usually zero), subsurface (colour and amount), AO (multiplied with per-vertex AO), height, plus a free custom channel used for packing. Albedo range checks and subsurface checks are offered as validation views.
- **Atlas and packing**: engines favour few materials per tree (3-4 typical in Unity); export tools offer atlas modes (none / only non-wrapping UV / everything), V-wrap placement for branches, per-engine channel packing, per-material atlas groups, lightmap UV generation, and baked colour variants.

## 4. Engine-export data patterns

- **Hierarchy information in vertices**: wind needs a per-vertex weight that reflects distance along the branch and branch level; also a per-branch phase offset, and a per-leaf pivot or fine-flutter weight. Some tools write these as vertex colours (one example: fine bending, phase, branch amount in R, G, B), others pack them in extra UV channels or a custom layout configurable per engine.
- **Per-vertex AO and blend alpha**: baked ambient occlusion by depth in the canopy; alpha used for junction blending.
- **Pivots**: leaf/branch pivot points for GPU-side animation (an Unreal-style pivot-painter approach appears in PlantFactory export), and "mesh hierarchy levels" splitting the export into separable parts.
- **LOD**: discrete LODs with screen-height thresholds, a final billboard or impostor LOD (atlas of views using the same material maps), smooth cross-fade, and shrink-away removal of interior geometry; geometry reduction by lowering segments and thinning leaves (EZ-Tree strides, SpeedTree dynamic LOD).
- **Billboards/impostors**: multi-view atlas with optional top-down faces; shadows rotate toward light in engine.
- **Collision**: optional generated colliders (Unity importer option) or a simplified trunk capsule.
- **Units and axes**: export-time scale and axis flip; Unity importer converts units (default feet to metres for that tool).
- **Formats**: GLB/glTF (EZ-Tree), FBX, OBJ, USD (static), Alembic for animated growth, engine-specific proprietary files plus runtime SDK; bones for skeleton-based wind (Sapling armature, FBX bones).
- **Material handoff**: engine importers either auto-generate materials per LOD or accept user-defined ones; re-import must not wipe user edits.

## 5. Gaps and opportunities noticed

- Open formats like glTF are rarely first-class in commercial tools; wind/LOD data in glTF would need extras or extension conventions.
- Wind weights and pivots are usually undocumented in layout detail; an open, documented packing would be a differentiator.
- Seed handling is often per-node and opaque; a stable, documented seed derivation scheme (node id + global seed) gives reproducibility across versions.
- Texture binding is mostly UI-specific; a declarative "texture slot with mapping rules" schema is portable.

## Implications for TreeGenerator

Phrased as original concepts; names are descriptive, not borrowed.

**Node catalog ideas**
- `Seed`/`Root`: global seed, unit scale, up axis, target engine profile.
- `Axis` (one type for trunk, bough, twig, root): length rule (absolute + parent fraction + radius fraction + clamps), radius rule (+ taper curve, clamp to parent), start direction rule, bend/gravity/attraction, noise, twist, split chance, break chance.
- `Scatter on Parent`: modes `interval`, `random-count`, `rings`, `golden-angle`, `at-bends`, `at-tip`, with first/last bounds and a distribution curve; each parameter accepts a constant, a curve along parent, and a variance range.
- `Leaf Cluster`: card kinds (single, crossed, custom mesh), atlas variant weights, size and variance, orientation pipeline (toward light, toward parent direction, flip), normal shaping (spherical blend).
- `Strip Along Axis` for fronds and grass blades with a contour curve.
- `Tip Cap` for broken ends and stubs.
- `Prune` as a separate post stage: by position curve, orientation, thickness ratio, volume envelope, ground contact, random knockout.
- `Force Field` and `Volume Include/Exclude` nodes (directional force, sphere/box exclusion, ground plane, optional light direction for sun-seeking).
- `Growth Sim` optional node (light competition, branch demise) feeding the same skeleton type; keep deterministic and optional.
- `Skeleton` as a typed intermediate; `Mesher`, `Wind Bake`, `LOD`, `Impostor`, `Pack Textures`, `Export` as downstream nodes so users can reorder or reuse.
- Per-node `Active at quality` curve to enable or swap nodes per LOD or quality tier.

**Randomness**
- One global seed, per-node derived seeds from a stable hash of node id; per-parameter variance; a "re-roll this node only" action; store the seed derivation version in the file.

**Texture slots**
- Bark material: albedo, normal (state tangent space and Y convention, e.g. record as metadata and convert at export), roughness (offer gloss inversion on import), AO, height, optional metallic (default 0). Mapping rules: U repeats = round(circumference / texel-world-size) so density is constant, V by length with aspect-keeping and taper skew correction, optional U twist, per-branch random U/V offset, tiling vs 0-1 patch mode, junction blend width and contrast.
- Leaf material: albedo+alpha, normal, roughness, AO, translucency/subsurface colour and amount (or thickness), alpha cutoff, double-sided flag, atlas rectangle table with per-variant weights.
- Optional custom data channel for packed extras.
- Validation views: albedo range, normal sanity, alpha coverage, texel density heat-map.
- Packing profiles: per-engine channel packing presets (e.g. engine-lit packing) separate from the authoring slots.

**Export data**
- Per-vertex: wind weight by branch level and distance along branch, per-branch phase, leaf pivot and flutter weight, baked canopy AO, junction blend alpha; write to documented vertex colour/UV sets, with an engine profile choosing the layout.
- Per-mesh: separate submeshes by material class (bark, leaf cutout, frond), optional split by hierarchy level.
- LOD set with screen-size thresholds plus a generated impostor atlas (multi-view, top-down option) and cross-fade metadata.
- Optional simplified collision proxy (trunk capsules).
- Formats: GLB/glTF with documented extras for wind/LOD, FBX/OBJ/USD for engine pipelines; keep unit/axis conversion explicit; texture atlas with optional "keep 0-1 only" mode.
- Unity first: generate a prefab-friendly set (LOD group data, materials referencing slots, wind params as material properties) and never overwrite user-edited materials on re-import.

## Addendum 2026-12-03 — verified with Firecrawl MCP

Evidence: see the matching addendum in [market-tools.md](market-tools.md). Only changes to this file's claims are listed.

- **Corrected in addendum (section 5, "wind weights and pivots are usually undocumented"):** SpeedTree documents the full list of per-vertex inputs it can pack (wind pivot, direction, tip position and weight for two branch levels, a ripple scalar, AO, blend alpha, geometry type, bone id) and the default packed layout of one byte per wind scalar. What stays undocumented is the packing script itself. The opportunity is therefore a fully open, versioned layout, not the existence of such data. https://docs.unity.com/en-us/speedtree-modeler/10/vertex-packing
- **Wind data needed per vertex (confirmed shape):** per branch level 1 and 2: pivot position, branch direction, weight; plus a ripple weight (fine leaf motion along the normal) and a branch phase offset. Shared whole-tree sway needs no per-vertex data beyond position. Only two independent branch levels are supported, chosen by the author. https://docs.unity.com/en-us/speedtree-modeler/10/wind-games
- **Two valid wind strategies, not one:** (a) runtime shader driven by per-vertex data (SpeedTree, Tree It via vertex colours, Unity Tree Creator via Wind Zone); (b) baked animation through shape keys and Alembic (The Grove). Strategy (a) is the one that fits game engines and glTF; (b) is useful only for offline renders. https://www.thegrove3d.com/learn/animate-growth-and-wind/ and https://www.evolved-software.com/treeit/treeit
- **Packing as a user-replaceable layer:** SpeedTree separates authoring data (inputs) from the packed per-vertex layout (script). This supports our idea of an engine profile that chooses the layout; the profile should be data (a table of channel to source), with an optional script escape hatch. https://docs.unity.com/en-us/speedtree-modeler/10/mesh-packing
- **Draw-call splitting by rule:** a packer can assign a batch id per vertex (by two-sided flag, by blend need, by geometry type). Our Mesher or Export node should expose "split submeshes by" with those three keys. https://docs.unity.com/en-us/speedtree-modeler/10/vertex-packing
- **Texture mapping detail (confirmed for The Grove):** bark repeat around the girth follows the texture aspect ratio, UV offsets are randomised per branch, and the V coordinate runs to the tip. This supports the rules in section 3 and in the "Texture slots" implication. https://www.thegrove3d.com/learn/build/
- **Twig convention worth borrowing as a concept:** an instanced child mesh needs a defined pivot at the attachment point and a defined forward axis, and variants are selected by role (end, side, upward, dead). In our design the Leaf Cluster and Strip nodes should declare pivot and forward axis explicitly. https://www.thegrove3d.com/learn/twigs/
- **Unity legacy Tree Creator limits (design lesson):** it forces built-in shaders and a special folder for baked AO. For a Unity-first tool this argues for exporting plain prefabs with standard materials plus documented per-vertex data, not a custom importer-bound system. https://docs.unity3d.com/Manual/tree-FirstTree.html
- Unchanged and still unverified in this pass: the colour-channel example (fine bending, phase, branch amount in R, G, B) from a legacy-engine wind page, the Unreal pivot-painter reference for PlantFactory, and the Unreal PVE claims.
