---
type: Reference
title: Market tools survey - tree generators, node models and texture handling
description: Per-tool notes on how market tree generators model hierarchy, parameters, randomness, textures and engine export. Concepts only, for original design.
tags: [research, market, speedtree, trees, textures, export]
---

# Market tools survey

Accessed 2026-12-03. Everything is paraphrased from public docs; the goal is to learn concepts, not to copy names or UI. Where a page did not state something, it is marked "not documented". Fetching was done via summarising fetchers, so fine details should be re-verified before being relied on.

## 1. SpeedTree Modeler (v10, Unity-hosted docs)

Base URL: https://docs.unity.com/en-us/speedtree-modeler/10/

**Hierarchy model**
- One Tree generator per model holds global settings; other generators hang off it in a "generation hierarchy". https://docs.unity.com/en-us/speedtree-modeler/10/generator-types
- Generator types: Branch (trunks, boughs, twigs, roots), Leaf Mesh (any leaf or leaf cluster geometry), Batched Leaf (many thousands of leaves for VFX, no per-node editing), Frond (a mesh deformed along a parent branch spine), Zone (a parent object other things grow from), Cap (closes open branch ends). Spine and Leaf are legacy generators replaced by those. https://docs.unity.com/en-us/speedtree-modeler/10/generator-types
- A "Spine only" skin style lets a branch exist as an invisible stem that only carries fronds or children. https://docs.unity.com/en-us/speedtree-modeler/10/branch-generator-properties

**Generation modes** (how many child nodes and where on the parent). https://docs.unity.com/en-us/speedtree-modeler/10/generation-properties
- Proportional (scales with parent size), Proportional steps (rings of several nodes, pine-like), Absolute and Absolute steps (exact counts), Phyllotaxy (common leaf arrangements), Interval (regular spacing), Bifurcation (at bends of the parent, to simulate splits), Flood (exact count at random positions), Parent (at parent origin), Classic (legacy).
- Shared controls: first/last boundaries on the parent, clip, rotation and position offsets, sink (push below ground), a pruning curve, a random knockout amount, extension nodes at the open end(s) of a parent (including split-aware variants such as "fat" or "skinny" split), include/exclude by 3D geometry volumes, mesh-alignment options, a size scalar, and mask assets.
- A "pass" number orders computation; a child cannot be in an earlier pass than its ancestors. An "active" curve toggles a generator depending on resolution level.

**Curves per parameter**. https://docs.unity.com/en-us/speedtree-modeler/10/curves
- A curve acts like a volume knob on a property; the static value is the maximum.
- Parent curves are evaluated by where the child sits along its parent (relative to the boundaries, or absolute along parent length) and can span several ancestor levels. Profile curves apply identically to each node along its own length (e.g. radius taper). Distribution curves reshape where a fixed count of nodes lands. Pruning curves delete nodes by position. Resolution and LOD curves vary properties by detail level.

**Branch parameters** (all from https://docs.unity.com/en-us/speedtree-modeler/10/branch-generator-properties)
- Spine length = absolute + percent of parent + percent of radius, with min/max clamp; optionally match exactly one V tile of the material.
- Orientation: start angle relative to the parent direction, start roll, alignment toward world up, roll, unify (opposite nodes oriented equally), weld start.
- Shape forces: gravity, ancestor attraction/repulsion, straightness (strong at base, fading to tip), twist, parent curl on three axes, zigzag, path deformation, early/late noise, jink, break. Pruning by orientation (interior, up, down, random, ground contact).
- Forces: named scene forces (directional etc.) can be enabled per generator, scaled by the generator value and a profile curve along the branch; forces can also steer initial alignment (individual or group).
- Segments: an internal accuracy count for the spine plus length and radial segment counts built from absolute + relative parts, with adaptive curvature-based optimisation.
- Skin: radius = absolute + percent of parent, clamp to parent, length-kill ratio (drop very thin branches), welding to the parent with spread and texture blending, optional subdivision surface junctions, squash (elliptical section), splits (chance, spread, expand, smooth), visibility threshold.
- Feature vertices: extra vertices taken from meshes attached to bark materials (or painted) so geometry follows bark features.
- Displacement (fine, shape, flares), growth animation, season transitions, physics, lightmap weight, "geometry force crawling" (growing along surfaces).

**Randomness**: every generator has a seed group; properties with "variance" take their random value from those seeds; a "randomize all" action exists, and an "Optimal" seed style (new models, accounts for descendants) vs "Legacy" exists. https://docs.unity.com/en-us/speedtree-modeler/10/random-seeds-properties (individual seed types not documented there).

**Textures and UVs on branches** (https://docs.unity.com/en-us/speedtree-modeler/10/branch-generator-properties)
- U runs around the circumference: tile count = absolute + relative-to-radius, forced to an integer for seamless wrap (fractional U allowed for atlas targeting). Optional twist of UVs per V tile.
- V runs along the length: absolute, relative to length, or relative keeping the material aspect ratio, with skew correction for tapering radius, anchor at start or end, pinch near the tip.
- Tiling styles: free tiling; or "0-1 patches" where every UV island stays in 0-1 (one material for all patches, or a mix of materials by weight and location), which doubles vertices along patch seams.
- Intersection blending: vertex alpha and texture blending between child and parent at welds, plus normal bending ("light seam reduction") to hide lighting seams.

**Leaf mesh generator** (https://docs.unity.com/en-us/speedtree-modeler/10/leaf-mesh-generator-properties)
- Leaves pick a material/mesh from the material bar by weight; deformation (height, fold, curl, twist, noise); facing (random flip, synchronized orientation, cross, face parent growth); local orientation pipeline (anchor, unify, sky influence, fold, align, face); size with percent of parent; welding to the parent skin.
- Normals can be edited: smoothing, "puffiness" (normals pushed outward like a sphere), unify toward an average direction, world-up normals for grass. Lightmap weight per generator.
- Frond generator: a mesh strip deforming along its parent spine, with offset-direction modes and a contour curve for the cross-section. https://docs.unity3d.com/speedtree-modeler/manual/spine-generator-properties.html

**Materials and maps** (https://docs.unity.com/en-us/speedtree-modeler/10/materials-and-maps)
- Map slots: Color (albedo), Opacity (cutout mask), Normal (tangent space), Gloss (inverse roughness), Specular, Metallic (normally zero for trees), Subsurface (two maps: colour and amount), Ambient Occlusion (multiplied with per-vertex AO, so keep it mostly white), Height, and a Custom slot usable for extra packed data.
- Per-material attributes that the docs mention elsewhere: two-sided flag (can force material splitting at export), per-material atlas assignment, variations (colour variants baked at export).

**Wind** (https://docs.unity.com/en-us/speedtree-modeler/10/wind-games and https://docs.unity3d.com/speedtree-modeler/manual/fan-games.html)
- A global "fan" object defines settings: strength 0-1, response times, shared motion (whole-tree bend/oscillation, slowest), branch motion at one or two chosen levels (bend, oscillation, speed, turbulence, flexibility, independence, stretch limit), ripple on leaves/fronds along normals with noise, and gusting (frequency, strength, duration, rise/fall).
- Each branch generator has "Wind: apply" to choose the independent level, a weight profile curve along the branch (left side must be zero so branches stay attached), anatomical or absolute weight style, and a level offset (e.g. twigs on trunks behave like twigs further down). A wizard assigns levels and computes weights from anatomy.
- Modes exist per target (VFX, Games, legacy Unity/UE4, a third engine). Wind settings travel with the model and the engines run matching runtime code; the simulation is continuous, not a loop.
- Example of data-driven wind in one mode: vertex colors encode fine leaf bending (R), branch phase offset (G), branch bend amount (B). https://docs.unity3d.com/speedtree-modeler/manual/wind-lumberyard.html
- Which exact attributes the Games mode bakes is not stated in the pages read; custom packing pages are the place to check. https://docs.unity.com/en-us/speedtree-modeler/10/custom-data-packing

**LOD** (https://docs.unity.com/en-us/speedtree-modeler/10/level-of-detail, plus generator "Dynamic LOD" group)
- Continuous Dynamic LOD: geometry hidden in the interior is removed first, shrinking away before deletion; leaves can grow to compensate coverage; weights decide which generator's nodes survive; branches lose length/radial segments by curvature-based optimisation; leaf meshes can swap to lower-quality meshes. Separate "Resolution" levels (high to draft) serve VFX output.

**Export** (https://docs.unity.com/en-us/speedtree-modeler/10/games-export-options)
- Presets for Unity (and a one-draw-call variant), Unreal (two formats), a runtime SDK format, generic FBX; static mesh formats FBX, OBJ, USD, XML. glTF/Alembic not mentioned there.
- Options: which LODs, billboard LOD (atlas of views rendered with the same material maps, optional top-down faces), texture atlas modes (none, non-wrapping only, everything), V-wrapping placement, material separation by two-sided flag, lightmap UV generation, vertex colour override, vertex alpha blend for branch junctions, bones for FBX/XML, custom vertex/mesh packing, texture packing per engine, unit and axis transforms.
- Unity side: importer builds a prefab with an LOD group; materials per LOD are auto-generated, around 3-4 materials per tree; billboard shadows face the light. https://docs.unity3d.com/6000.1/Documentation/Manual/SpeedTree.html
- Unity importer model tab: smooth LOD transitions with cross-fade, wind quality tiers (none to palm), unit conversion, optional colliders, motion vector mode, per-LOD material customisation. https://docs.unity.com/en-us/engine/6000.3/manual/creating-environments/script-terrain/terrain-trees/speed-tree/class-speed-tree-importer/speed-tree-importer-model
- Materials: Unity generates per-LOD material assets and keeps user edits on re-import unless regenerated. https://docs.unity3d.com/6000.1/Documentation/Manual/SpeedTree.html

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

### SpeedTree Modeler 10: wind data, packing and export (fills the "Games mode attributes" gap)

- **Corrected in addendum:** section 1 says the Games-mode attribute set "is not stated". It is documented. The packing pages list every per-vertex input a packer script can read: anchor position, offset from anchor, LOD offset, main UV, lightmap UV, normal/binormal/tangent, vertex colour, vertex blend alpha, baked AO, a two-sided flag, geometry type (branch, frond, leaf, facing leaf, billboard), tree extents, a bone id, and a ripple scalar. For wind it exposes two branch levels, each with tip position, pivot (origin) position, growth direction and a weight. [V] https://docs.unity.com/en-us/speedtree-modeler/10/vertex-packing and https://docs.unity.com/en-us/speedtree-modeler/10/mesh-packing
- Two packing mechanisms exist. (a) Runtime SDK format: an XML description of vertex streams (attribute type from byte/short/half/float/double families, 1-4 components, normalise flag) plus a Lua script run per vertex. (b) Static FBX and USD: a Lua script only, which writes named colour sets and UV sets (names become colour-set and UV-set names in the importing app) and must always write the vertex position from anchor plus offset, otherwise every vertex lands at the origin. [V] same two URLs.
- The default runtime packer (stream "Main") uses four 4-component attributes: half position+U, half LOD position+V, ubyte normal/binormal/tangent/branch-direction, normalised ubyte wind weight/ripple/branch offset/(AO-blend and two-sided packed in one byte). Concept to remember: wind data is quantised to one byte per scalar and the packing is user-replaceable. [V] https://docs.unity.com/en-us/speedtree-modeler/10/vertex-packing
- The runtime packer script can split geometry into separate draw calls by an integer "batch type" (e.g. by two-sided flag, by needing alpha blend, by geometry type) with a per-vertex priority to resolve disagreement inside one polygon, and can delete vertices. [V] same page.
- Wind (Games mode) behaviour, now confirmed: it is the preferred real-time mode from v9; it was beta in Unity and Unreal at v9.0.0; wind settings live on a Fan object plus a "Wind" group on each generator; the generators that move independently are the first ones on any path from the Tree generator with "Wind: Apply" on; only one or two branch levels get independent motion for performance (usually the big branches off the trunk, almost never the trunk itself, which only gets shared sway); speed ordering advice is shared < branch < leaf; ripple moves leaf and frond vertices along their normals with noise; the simulation is continuous, not a loop; a wizard analyses the model and sets values; presets such as breezy and stormy exist. [V] https://docs.unity.com/en-us/speedtree-modeler/10/wind-games
- Games export options, confirmed and extended: presets (Unity, Unity one-draw-call, UnrealEngine ST and ST9, Runtime SDK, generic FBX), preset save/load as .ini; static formats FBX, OBJ, USD and raw XML, no glTF; billboard LOD options (face count, optional top-down faces, top-down height percent); atlas modes None, Non-wrapping, Everything, optional separate atlases, "allow V wrapping" (anything wrapping in V is placed spanning the full atlas height so branches do not eat atlas space); "separate materials" splits by the two-sided flag; "ignore smooth LOD" to reduce draw calls when vertex-morph LOD is unused; variations can be baked into extra materials/textures at export; lightmap UV and vertex blends are unavailable for OBJ; bones only for FBX and XML; per-engine texture packing is replaceable by user scripts; a command-line export exists. [V] https://docs.unity.com/en-us/speedtree-modeler/10/games-export-options
- Not verified (page not fetched): billboard, LOD and Unity-importer details already in section 1 remain at their earlier confidence.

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
- ngPlant: the scrape was refused by anti-bot protection. PlantFactory: not attempted (discontinued product). SpeedTree billboard and LOD details and the Unity importer pages: not re-fetched.
