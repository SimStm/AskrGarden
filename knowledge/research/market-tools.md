---
type: Reference
title: Market tools survey - tree generators, node models and texture handling
description: Per-tool notes on how market tree generators model hierarchy, parameters, randomness, textures and engine export. Concepts only, for original design.
tags: [research, market, trees, textures, export]
---

# Market tools survey

Accessed 2026-12-03. Everything is paraphrased from public docs; the goal is to learn concepts, not to copy names or UI. Where a page did not state something, it is marked "not documented". Fetching was done via summarising fetchers, so fine details should be re-verified before being relied on.

## 2. Unity legacy Tree Creator

- Structure: root node plus levels; trunk is level one; each level holds one or more branch groups; leaf groups also sit in levels but cannot have children. https://docs.unity3d.com/2018.4/Documentation/Manual/tree-Structure.html (and https://docs.unity3d.com/520/Documentation/Manual/tree-Structure.html)
- Branch group: group seed, frequency (children per parent), distribution type (including whorled with a step count), twirl, growth scale and growth angle (curves relative to the parent with a fade slider), geometry mode (branches, branches+fronds, fronds), LOD multiplier, length/radius with radius curve, crinkliness, seek sun, noise with flare, breaking, and separate branch/break-cap/frond materials. https://docs.unity3d.com/2018.4/Documentation/Manual/tree-Branches.html
- Leaf group: same distribution parameters, geometry mode (plane, cross, tri-cross, billboard, or custom mesh), size range, perpendicular and horizontal alignment, animation weights (main wind, turbulence, edge turbulence). https://docs.unity3d.com/2018.4/Documentation/Manual/tree-Leaves.html
- Root: tree seed (whole structure) vs group seeds; area spread; baked ambient occlusion with density; translucency colour and view dependence; alpha cutoff; shadow strength/offset and caster resolution; LOD quality. https://docs.unity.com/en-us/engine/6000.6/manual/creating-environments/script-terrain/terrain-trees/class-tree/tree-root-node
- Leaf textures need brighter centres and darker borders when used as billboards (same page).

## 3. EZ-Tree (open source, three.js)

- Repo, MIT licence, web editor exports PNG or GLB. https://github.com/dgreenheck/ez-tree
- Model: a seed plus a small number of recursive levels; per-level arrays for angle, children count, gnarliness, length, radius, sections (along length), segments (radial), start position (0-1 along parent), taper, twist; a global growth force (direction + strength). Tree type switch (deciduous / evergreen). https://github.com/dgreenheck/ez-tree and https://www.eztree.dev/
- Bark: choice of bundled bark texture sets, tint, flat shading, texture scale X/Y. Leaves: leaf type texture, single or double (two perpendicular quads) billboard, angle, count, start, size and variance, tint, alpha test. A "trellis" force-attraction feature was added in later releases.
- LOD: generateLODs builds a THREE.LOD with distance steps, per-level section stride, segment factor, leaf stride, leaf scale and a billboard flag; GLB export keeps all LODs. https://github.com/dgreenheck/ez-tree

## 4. proctree.js

- Single-file generator with parameters such as seed, segments, levels, twigScale, initial branch length, length falloff factor and power, clump min/max, branch factor, drop/grow/sweep amounts, max radius, radius falloff, taper, climb rate, trunk length, trunk kink, twist rate. https://github.com/supereggbert/proctree.js (page does not explain each parameter's semantics)
- Output is two meshes: branch (vertices, normals, UVs, faces) and "twig" (separate vertex/normal/UV/face arrays), i.e. leaves/twigs are separate geometry with their own material. Same source.

## 5. Blender Sapling Tree Gen (Weber and Penn based)

- Shipped add-on following the Weber and Penn paper; settings for bevel resolution, scale and variation, radius scale and variation, a seed for all randomness. https://www.blender.org/manual/en/addons/add_curve/sapling.html
- Community fork wiki lists parameter groups: levels, base splits, trunk height, split height/bias, per-level branches and segment splits, split angle and rotate angle (with variation), outward attraction, curvature/back-curvature (two-part bend), taper and auto taper, down angle (angle from parent, varying along parent), length per level, vertical attraction, pruning envelope (ratio, width, peak, power curves), leaves (shape, count, distribution types like alternate/opposite/palmate, angles, scale taper, horizontal), armature animation with wind and gust parameters. https://github.com/abpy/improved-sapling-tree-generator/wiki
- Presets are exportable files. Weber-Penn style systems are defined by per-level parameter tables (up to roughly 93 values in four hierarchies per one Arbaro guide). https://sourceforge.net/p/arbaro

## 6. Arbaro

- Java implementation of the Weber and Penn algorithm, GPL, parameters stored in readable XML files. https://sourceforge.net/p/arbaro (key names not verified; sources found did not list them)

## 7. ngPlant

- Interactive plant modeller with a core library independent of any 3D API; tool is GPL, libraries BSD; ships a model library. https://ngplant.sourceforge.net/ (branching group model, curves and texture details not on this page; not verified)

## 8. Tree It (Evolved Software)

- Editing of joints and breaks, adjustable LOD, leaves can be created from rendered images. Exports DBO, FBX (ASCII), OBJ, X. Wind is a vertex-shader effect driven by vertex colours, and wind data is included in DBO and FBX exports. https://www.evolved-software.com/treeit/treeit

## 9. PlantFactory (e-on, now discontinued)

- Last releases 2023/2024 under Bentley; free to download. Export has custom mesh hierarchy levels (how many levels the mesh is split into), a Pivot Painter 2.0 style support for Unreal, an export-central panel and published parameters editor. Graph internals not found. https://www.bentley.com/en/products/e-on-software/ and https://www.cgchannel.com/2024/05/check-out-the-new-features-in-vue-2024-and-plantfactory-2024/

## 10. SideFX Houdini (Labs Tree tools, L-system SOP)

- Labs tree toolset nodes: Tree Controller (global settings, e.g. thigmotropism override), Trunk Generator, Branch Generator, Branch Placer (also hand-drawn branches), Leaf generators, plus a quick preset; a Maps Baker bakes trees to a single polygon with alpha for background trees. https://www.sidefx.com/tutorials/tree-generator and search coverage at https://sidefx.com/docs/houdini/labs
- L-System SOP: iteration-based shape definition suited to flora, background in The Algorithmic Beauty of Plants. https://sidefx.com/docs/houdini/shelf/lsystem (per-node parameter docs not retrieved)

## 11. The Grove (F12)

- Growth-simulation approach on top of Blender or Houdini. Press coverage: ray-traced shade and phototropism (grow toward brightest direction), shade avoidance, reaction wood, branch demise, reaction-force objects (block, deflect, attract, shade), interactive pruning and bending. https://80.lv/articles/the-grove-2-1-is-out-featuring-realistic-secondary-growth-simulation, https://www.cgchannel.com/?p=109099, https://cgpress.org/archives/the-grove-4-is-out.html (as summarised by a search tool; official docs not fetched)
- "Twigs" are instanced geometry packs for leaves, flowers and fruit. Bark texture repeat around the circumference is auto-scaled by branch thickness (2.3); exports use a split seam layout (end caps separated, per-point normals/UVs). Static export FBX, OBJ, USD; animated (growth, wind) via Alembic. https://digitalproduction.com/2026/03/02/the-grove-2-3/

## 12. Blender Geometry Nodes tree workflows

- Typical node-group workflow: trunk and primary branches from curve sampling, recursive branches, leaves placed on branch curves by sampling; add-ons such as a node-based modular generator (Tree Mesher fed by Trunk and Branches nodes) and Geometry-Nodes based "easy" generators exist. https://extensions.blender.org/add-ons/modular-tree/ (page blocked, via search summary), https://github.com/IRCSS/Trees-With-Geometry-Nodes-Blender
- Not deeply verified; treat as pattern evidence only.

## 13. Unreal Engine

- Procedural Vegetation Editor (experimental plugin): node graph with Sources (from image/mesh skeletons, point scatter, seed generator), Grower (botanical simulation: phyllotaxy, light, gravity, bifurcation, auxin), post-growth modifiers (carve, gravity, slope, scale, object interaction, manual edit), Mesh Builder (trunks/branches, materials by generation/radius/age), Foliage palette and distributor, trunk texture setup that builds a shared texture sheet, Export node that bakes Nanite foliage assets or static meshes and generates wind data; no dedicated LOD node (distant plants use Nanite foliage voxel representation). Growth data is transient and only mesh data reaches Export. https://dev.epicgames.com/documentation/unreal-engine/procedural-vegetation-editor-in-unreal-engine
- Procedural Foliage Tool: spawner volume with foliage types; seeds spread over simulated years with age, shade tolerance, overlap priority, clustering distance; placement options (align to normal, random yaw); blocking volumes. This is scattering, not tree construction. https://dev.epicgames.com/documentation/unreal-engine/procedural-foliage-tool-in-unreal-engine
- PCG framework is the general graph system the vegetation editor borrows from. https://dev.epicgames.com/documentation/unreal-engine/procedural-content-generation-framework-in-unreal-engine

## Not covered

Godot plant generators, TreeSketch, and an official Grove manual page were not retrieved. Firecrawl credits ran out mid-run, so later pages were read with a generic web fetcher that summarises content; claims there are lower-confidence.

## Addendum 2026-12-03 — verified with Firecrawl MCP

All items below were read in full from the cited page in this pass (labelled [V]). Paraphrased; no page text is pasted.

### The Grove (official docs; section 11 was press-only)

- Twigs: a twig is any polygonal object used as the "latest flush of growth"; it is instanced at branch ends; the twig library is a folder of twig sub-folders each with its own textures; the object's origin must sit at the branch start and the branch must point along +X; end/side/upward/dead variants are chosen by a name suffix convention; twig and preset are independent (adjust the simulation scale and twig density to match twig size); an average twig is about one or two years of growth and roughly 30 cm. [V] https://www.thegrove3d.com/learn/twigs/ and https://www.thegrove3d.com/learn/build/
- Build step: adaptive polygon reduction (base ring resolution set by the user, e.g. 24 around the trunk base, falling to 3 points on the thinnest tips); extra nodes make branch junctions blend; bark UV is automatic, randomised per branch, repeats several times around the girth, follows the bark texture's aspect ratio and runs to the tip; tiny triangles written during the build carry the position and rotation used later to instance twigs with geometry nodes; simulation data (shade, thickness, photosynthesis, vigor) is written as attributes usable in materials. [V] https://www.thegrove3d.com/learn/build/
- Wind and growth animation are shape-key based, not vertex-data based: a set of wind shapes (directional bend plus turbulence-driven leaf-weight randomisation) with key frames two frames apart, looped by extra boundary keys; growth is recorded as year-by-year objects blended spring to summer; both export well through Alembic. **So The Grove does not bake per-vertex wind data; its wind is a baked animation.** [V] https://www.thegrove3d.com/learn/animate-growth-and-wind/
- The static export claim (FBX, OBJ, USD) in section 11 stays press-sourced [S] and was not re-checked.

### Blender Sapling

- **Corrected in addendum:** the manual path in section 5 (…/manual/en/addons/…) and the 2.79 path both fail; the page exists in the 3.6 manual. Confirmed: bundled add-on, GPL, community support level, authors Andrew Hale, Aaron Butcher and CansecoGPC, based on the Weber and Penn paper; settings groups geometry, branch radius, branch splitting, branch growth, pruning (an envelope object), leaves, armature, animation; **presets export as a Python file** in a preset folder (section 5 said only "exportable files"); optional "limit import" builds only two branch levels and no leaves. [V] https://docs.blender.org/manual/en/3.6/addons/add_curve/sapling.html
- The 4.x extension-platform page was not fetched.

### Unity legacy Tree Creator (current manual, 6000.6)

- Still documented and still supported. Notable constraints worth designing around: trees only render correctly from a folder named Ambient-Occlusion; Tree Creator trees must use the two built-in Tree Creator shaders (leaves, bark) and custom shaders are not allowed; a tree has four materials (leaf, frond, bark, break cross-section); wind comes from a Wind Zone created from the tree inspector; leaves can attach to any branch group or the root (leaves on the root scatter on the ground); hand edits disable procedural properties until "convert to procedural group", which discards the edits; colliders are capsules. [V] https://docs.unity3d.com/Manual/tree-FirstTree.html
- Branch and Leaf group sub-pages were not re-fetched; section 2 keeps its earlier sourcing.

### Tree It

- Confirmed: free, exports DBO, FBX, OBJ and X; **FBX is written as ASCII**, and the author points to Autodesk's converter for binary; wind is a vertex-shader effect driven by vertex colours, and the wind data goes into DBO and FBX exports; the page links the Crysis vegetation animation chapter of GPU Gems 3 as the technique; the author says generator code dates from 2008-2012; models made with it may be sold if the work is the user's own; installer updated 7 May 2026 (date shown as 7/5/2026); needs DirectX 9 and old C++ runtimes. [V] https://www.evolved-software.com/treeit/treeit
- Concept for us: per-vertex wind in vertex colours is the cheapest portable route, which matches section 4 of market-patterns.md.

### SideFX Labs tree tools

- Only the tutorial index page was readable: Tree Controller, Trunk Generator, Branch Generator, Branch Placer, Maps Baker (bake a tree or branch to a single textured polygon), plus lessons for pine, willow and umbrella trees; the developer was an intern; needs the non-production Labs build and Houdini 18.5 or later; comments show the controller can override tropism and that variation across a forest is better done with a handful of pre-generated trees than per-tree loops. Per-node parameter docs were not read. [V] https://www.sidefx.com/tutorials/tree-generator

### Still not verified in this pass

- Unreal Procedural Vegetation Editor in UE 5.7: the docs URL redirected to the documentation root and returned no page content. Section 13 stays at its earlier confidence.
- ngPlant: the scrape was refused by anti-bot protection. PlantFactory: not attempted (discontinued product).
