---
type: Reference
title: SpeedTree Modeler 10 - how it works, how it differs from AskrGarden, what we take
description: Study of SpeedTree Modeler v10.2.1 (installed files and official docs) compared with AskrGarden, with the concepts adopted and the gaps left on the roadmap (2026-12-16).
tags: [research, speedtree, generators, game-ready, spm]
---

# SpeedTree Modeler 10: study and comparison

Dated study (2026-12-16). Research notes are not rewritten when the product changes; what was built from this study is
recorded in `knowledge/product/spm-import.md` and in the OKF bundle
`knowledge/changes/2026-12-16/speedtree-analysis-and-import/README.md`.

## 1. What was examined

- The local install `G:\Tools\SpeedTree\SpeedTree Modeler v10.2.1`: 98 `.spm` / `.stt` files (samples and templates),
  17 export presets, vertex/texture/mesh packing configs, render modes and the standard wind shader header.
- Official SpeedTree Modeler 10 and Runtime SDK 10 documentation (Unity-hosted docs; links in §6).
- The community parser notes for `.spm`/`.stt` (`dcc-mcp-speedtree`), marked as community evidence where used.

## 2. How SpeedTree Modeler works

### 2.1 Model: a fixed generator hierarchy, not a free graph

A SpeedTree file is one `Tree` generator plus a tree of generators beneath it. A generator is one *kind of growth*
(`Branch`, `Frond`, `Leaf Mesh`, `Batched Leaf`, `Cap`, `Knot`, `Fin`, `Decal`, `Mesh detail`, `Zone`, `Vine`, `Mesh`).
The editor shows the generators as a hierarchy ("Generation Editor") and a property bar per generator. The cached
generated instances are stored too (`Nodes` with `GeneratorGUID`, `ParentGUID`, position and LOD data).

- `Branch` is the universal axis generator: trunks, boughs, twigs, roots and hand-drawn branches are all Branch
  generators with different settings; "Trunk" is only a template name.
- `Frond` deforms a leaf card mesh along a branch spine (palms, ferns, grass blades).
- `Leaf Mesh` places editable leaf/cluster meshes; `Batched Leaf` is the faster bulk variant without per-node edit,
  Dynamic LOD or growth.
- `Cap` closes broken ends, `Knot` adds knots/lumps, `Fin` adds thin flaps (moss, fungus), `Decal` wraps a flat mesh,
  `Mesh detail` blends scanned mesh detail into a branch, `Zone` is a non-branch parent (ferns, ivy, topiary),
  `Vine` is a physics-guided crawler.

### 2.2 Generation rules

Each generator places instances on its parent generator:

- **Modes**: Classic, Proportional (count scales with parent length), Proportional Steps, Absolute, Absolute Steps,
  Phyllotaxy, Interval (regular spacing), Bifurcation (at bends), Flood (random) and Parent (at the origin).
- **Bounds**: `First`/`Last` along the parent, plus clip/sink/rotation rules.
- **Curves and variance**: numeric properties are `value + variance` and may be multiplied by curves along the parent
  (compound parent splines) or along the node itself (profile splines, e.g. radius taper, wind weight, leaf size).
- **Pruning and knockout**: interior/up/down/ground pruning, a pruning curve, and random knockout with proximity.
- **Forces**: world-space Direction, Magnet, Gnarl, Twist, Curl, Planar, Return, Season light/wind, and Geometry forces
  that attract, avoid, obstruct, crawl or stop growth. Gravity and Up are Branch shape properties, not force types.
- **Hand-drawn**: Bézier branch splines drawn in the viewport; procedural children, skinning and forces still apply.
- **Mesh and photogrammetry**: `Mesh` places scans; `Stitch` joins a scan to a procedural branch; Mesh Anchors parent
  growth on mesh surfaces.

### 2.3 Seasons, growth, wind and LOD

- **Seasons**: a 0–1 slider; generator `Season` properties pick among assigned materials through Material Season
  curves. Exports bake one season state; there is no automatic multi-season atlas.
- **Growth**: a timeline grows/reveals branches, leaves and fronds; exported as Alembic because topology changes.
- **Wind**: the Fan system — Games algorithms for real-time engines (per-generator weights, levels, branch/leaf
  motion, gusting) and VFX algorithms for offline point caches. The installed `standard_shaders/SpeedTreeWind.h`
  matches the engine-side wind data.
- **LOD**: Dynamic LOD curves reduce segments/radius and grow leaves smoothly; the lowest LOD is an atlas of
  billboard views around the tree (azimuth matching, 3D→billboard cross-fade), optionally with a top-down view.

### 2.4 Game-ready export

- Runtime formats: `.st`/`.st9` for Unity and Unreal (prefab/LOD Group/wind/shaders in Unity; material-editor GPU wind
  in Unreal) and `.stsdk` for custom C++ engines. Static formats: FBX, OBJ, USD; VFX adds Alembic.
- Export presets present in the install: Unity, Unity one draw call, Unreal (ST/ST9), Runtime SDK, Generic FBX and DCC
  presets (Maya, 3ds Max, Houdini, Blender, Cinema 4D, USD, Alembic, Wind, Growth). **There is no Godot preset.**
- Packed data: texture atlases (None / non-wrapping / everything + V-wrap), billboard atlas, vertex colours and AO,
  vertex/mesh packing scripts per engine, lightmap UVs, collision capsules/spheres, optional bones.

### 2.5 The `.spm` / `.stt` file format

Observed in the installed files and the community notes:

- Both are **gzip-compressed XML** (plain XML also accepted by readers). Root `<SpeedTree Version="8">` for project
  files and `Version="5"` for some `.stt` templates (those hold only `Generators`).
- `Generators` holds one element per generator with `Type`, `GUID`, `Name`, `Level`, `Hidden`, `Extra` and
  `Properties`. Each property is either `<Property><Name/><Value/></Property>` or a `<SplineProperty>` with `Value`,
  `Variance`, a `ProfileSpline` (control points `X`,`Y`) and a `CompoundParentSpline` (one or more curves).
- `Nodes` holds the generated instances (`GeneratorGUID`, `ParentGUID`, `GUID`, position name, LOD/extra data). The
  generator hierarchy and the real number of children per parent (e.g. 16 main branches on a trunk, 30 frond stems per
  shoot) are derived from this node tree.
- `TreeInfo` carries model/species/biome metadata; `Statistics` holds triangle count and bounds; `Assets` holds
  materials that point at **external** textures (the `.spm` does not embed them; SpeedTree's packaged format does).
- Axes are Z-up. Lengths in the installed templates match **feet** (for example a 45-unit trunk with 69-unit bounds
  and a 0.82-unit grass template), so a meters-based pipeline converts with about 0.3048.
- No public schema is published. A community parser shows that editing scalar/spline values in the XML and re-writing
  the gzipped file preserves the rest of the document, and that a licensed Modeler must reopen/regenerate it.

## 3. What SpeedTree does differently from AskrGarden

| Area | SpeedTree Modeler 10 | AskrGarden before this change | After this change |
| --- | --- | --- | --- |
| Shape | Fixed generator hierarchy (Tree → Branch/Frond/Leaf…) | Free typed node graph (skeleton/foliage/volume/mesh/material) | Same graph; `.spm` files are converted into it |
| Trunk forking | Branch children can take over thickness; bifurcation mode | `split_tip` only at branch tips | `stem_fork` node: cuts a stem and grows co-dominant limbs with continuous pipe-model thickness, repeatable |
| Fronds (palms, ferns, grass) | `Frond` generator, leaf card strip deformed along a spine | Leaves as cards on stems; no paired-leaflet frond node | `fronds` node: paired leaflet cards along selected stems with taper, angle, droop and tip leaf |
| L-systems | Not a generator type (hand-drawn/procedural branches instead) | Roadmap only | `lsystem` node with built-in grammars (binary tree, fern, bush) and custom rules |
| Hierarchy of leaves | Leaf Mesh, Batched Leaf, Frond, Cap, Knot, Fin, Decal, Mesh detail | Leaves mesher, PBR materials, cards, leaf shaping | Leaf/mesh concepts remain ours; Cap/Knot/Fin/Decal/Mesh detail are skipped on import and noted |
| Generation modes | 10 modes + First/Last + curves + variance | Count/density/placement/range + curves + variance | Import maps them to count/range/curves (approximate); modes not yet exposed as such |
| Forces | World-space force objects (magnet, gnarl, twist, curl, geometry, obstruction) | Bend, wobble, branch gravity/up-bend, prune | Not added; roadmap |
| Hand-drawn branches | Bézier splines in viewport | Roadmap `stem-hand-edit` | Not added |
| Seasons / growth | Season slider, material sets, growth timeline (Alembic) | Roadmap `seasons`, `growth-sim-node` | Not added; roadmap |
| Wind | Fan Games/VFX wind with per-generator weights | Wind vertex data (flutter, bend weight, pivot, level) + engine shaders | Unchanged (SpeedTree's data is not converted) |
| LOD | Dynamic LOD + 360° billboard atlas, cross-fade | LOD fractions, impostor LOD, shadow proxies, engine packages | Unchanged |
| Export | `.st`/`.st9`/`.stsdk`, FBX/OBJ/USD/Alembic, Unity/Unreal/SDK presets | GLB/glTF/FBX 7.4/OBJ/USDA, impostor, atlas, vegetation cards, engine packages for Unity, Godot and Unreal, MCP server | Same; imported trees export like any other project |
| Engines | Unity and Unreal runtime formats; no Godot preset | Unity (checked), Godot and Unreal packages | Same |
| File format | `.spm` / `.stt` (gzipped XML, closed) | `.treegen.json` (open JSON) + `.treegenz` bundle | Reads `.spm`/`.stt`, converts to `.treegen.json`; no write-back to `.spm` yet |

Summary: SpeedTree's advantages are the breadth of growth rules (generation modes, forces, hand-drawn branches,
photogrammetry stitches), the visual generation editor, the season/growth tooling and the deep Unity/Unreal runtime
integration. AskrGarden's advantages are an open JSON graph, deterministic builds from seeded streams, a headless
pipeline with CLI/MCP, free composition of generators/modifiers/volumes, built-in impostor and vegetation cards, and
engine support that includes Godot. The biggest practical gaps for complex vegetation were palms/ferns/grass style
foliage, forked trunks and rule-based branching — those three were added in this change.

## 4. Concepts adopted in this change

- **SpeedTree file import** (`treegen/spm.py`): gzipped XML reader, description report and a deterministic conversion
  into an editable AskrGarden graph (trunk → branch chain → leaves → radius rule → meshers → output, plain PBR
  colours, approximations listed). Exposed in the CLI, the local server, the editor's File menu and as an MCP tool.
- **`stem_fork`**: cut a stem at a fraction of its length, grow 2–8 co-dominant limbs with continuous radius
  (pipe model), optionally repeat on the new limbs.
- **`fronds`**: paired leaflet cards along stems (palms, ferns, grass tufts), with size/angle curves along the stem,
  droop, tip leaf and atlas variants; combines with existing leaf placements.
- **`lsystem`**: 3D turtle L-system generator with binary-tree, fern and bush grammars plus custom axioms/rules.
- **Presets**: `fern`, `grass_tuft` and `forked_oak`, showcasing the new nodes.
- **L-system, fork and frond** are original implementations from the papers/concepts already cited in
  `generation-algorithms.md`; names and parameters are our own.

## 5. Left for later (roadmap)

> Status update (2026-12-17): the first two bullets below were implemented in the follow-up
> (`knowledge/product/spm-export.md`, `spm-import.md`): patch/synthesize `.spm` write-back and Cap/Knot/Fin/Decal/
> Mesh detail/Zone import mapping. Opening the result in a licensed Modeler is still unverified. The remaining
> bullets (seasons, variants, growth, bones, hand-drawn edits) are still roadmap items.

- Writing modifications back into a `.spm` file for SpeedTree to reopen (community evidence suggests scalar/spline
  edits can round-trip; a licensed Modeler is needed to verify regeneration).
- Cap, Knot, Fin, Decal, Mesh detail, Zone/Vine and stitched scan meshes on import.
- Season slider + material sets, variants batch export, growth simulation, bones/skinned wind, hand-drawn edits.
- Godot dedicated export preset equivalent (our Godot addon reads GLB + wind data; nothing to change here).

## 6. Follow-up (2026-12-17): faithful import, write-back and export

Field evidence from the installed 10.2.1 corpus (139 XML files: samples, templates, tree_templates):

- **Materials**: `<Assets><Material_v8 ID Name>` with 12 `<Map Name=...>` blocks (`Color`, `Opacity`, `Normal`,
  `Gloss`, `Specular`, `Metallic`, `SubsurfaceColor`, `SubsurfaceAmount`, `AO`, `Height`, `Custom`, `Custom2`). Each
  map carries a relative `TexFilename` (all `.png` in the corpus, 0 absolute), brightness/contrast/saturation and
  channel-invert flags; `TwoSided`, `CutoutMeshID`, `Variations` and material groups (`IsGroup`/`Members`) sit beside
  them. Per-season/atlas variants are separate `Material_v8` assets. Generators pick materials through properties
  like `Materials:Branch:0:Material`, `Leaves:Type:0:Material`, `Cap:Material:0:Material`, `Material:Frond`,
  `Fins:Type:0:Material`, `Mesh:Material:0:Material`; the referenced value is the material asset ID (group IDs
  resolve to their concrete member).
- **Embedded card meshes**: `<Assets><Mesh ID Name>` with `<EmbeddedData_v7 NumVertices NumIndices ...>` whose
  `Vertices` base64 field is `NumVertices * 148` bytes (37 little-endian float32: position 0-2, normal 3-5, tangent
  6-8, bitangent 9-11, uv 12-13, extra data after) and `Indices` are uint32 little-endian. The card space already
  matches our custom card convention (x across, y up from the base, z normal, height ~1); base64 occasionally lacks
  padding or a trailing character and needs tolerant decoding. `Cutout MaterialID` links a mesh to its cutout
  material; `Leaves:Type:0:Mesh` `-9`/`-10` resolve to the cutout mesh of the channel's material, other values are a
  material ID whose `CutoutMeshID` is used or a direct mesh ID.
- **Generator census**: Branch 557, Leaf Mesh 166, Cap 91, Tree 77, BatchedLeaf 59, Frond 58, Knot 32, MeshDetail 31,
  Decal 27, BranchMesh 18, Base 11, Stitch 11, Target 10, BaseRef 8, Zone 5, Conversion-Tools 4, Fin 3 (no Vine).
  The first ten (Tree/Branch/Leaf-like/Cap/Knot/Fin/Decal/MeshDetail) are geometry generators; Zone is a placement
  region helper and Base/BaseRef/Stitch/Target/BranchMesh/Conversion-Tools/Spine are photogrammetry/template workflow
  helpers, not part of the visual output.
- **Write-back**: a project `.spm` is a gzipped XML tree whose `<Generators>` hold named `Property`/`SplineProperty`
  elements; changing their `<Value>` (and `<Variance>`) while leaving `<Assets>`, `<Nodes>` cache, `<Links>` and
  unrelated properties untouched produces a semantically edited copy (community parser notes agree). Whether the
  licensed Modeler 10.2.1 reopens and regenerates a patched file, or a synthesized project without `<Nodes>`, was
  not verified here (still unverified; the installed Modeler needs a licensed desktop session).
- **Units and conventions**: lengths/radii feet -> meters at 0.3048, angles stored in radians; normal maps assumed
  OpenGL (+Y up) unless the material's flags say otherwise (inferred, not confirmed against a render).

## 8. Follow-up (2026-12-17): Palm_Desktop.spm fidelity

The owner compared an imported `Palm_Desktop.spm` against SpeedTree Modeler side by side: AskrGarden produced a
narrow crown and 30,348 triangles / 18,952 vertices while SpeedTree reported 8,498 triangles and a crown about 7 m
wide and 12.2 m tall. Evidence from the installed sample, the official Modeler 10 documentation (Units, Leaf mesh
generator properties, Frond generator and properties, Branch generator properties) and the docstrings/statistics
inside the `.spm`:

- **Leaf and fin units**: SpeedTree is unitless and these files use feet (the default scene unit). `Leaves:Size = 4`
  on the palm is 4 ft (1.22 m), not 4 inches; the hanging dead fronds are visibly about 1 m long in the original.
- **Frond**: one mesh lies along its parent branch spine; its length always comes from the spine and only width and
  height are scaled. `Frond Shoots` start at 27° above the horizontal (the `Start angle` is an elevation above the
  parent perpendicular, not an angle from the parent tangent) and are `Skin:Type = 3` (spine only, no bark mesh), so
  the 312 branch triangles are the trunk alone.
- **Length**: `Spine:Length:+ % of parent` multiplies the parent's *full* length (1.9 ft + 0.35 × 32.05 ft = 13.1 ft),
  not the rest above the attachment point, so children near a tip keep their SpeedTree length.
- **Result after the fixes**: the palm converts to 8,463 triangles / 6,082 vertices (trunk 120, green fronds 3,475,
  dead fronds 2,086, palmetto cards 2,758, cap 24), 11.85 m tall with a 7.3 m crown, matching SpeedTree's 8,498
  triangles and ~12.2 m / ~7.5 m proportions.

## 7. Sources

Official SpeedTree Modeler 10 / Runtime SDK 10 documentation (accessed 2026-12-16):

- Generator types: <https://docs.unity.com/en-us/speedtree-modeler/10/generator-types>
- Intro to generators: <https://docs.unity.com/en-us/speedtree-modeler/10/intro-to-generators>
- Generation properties: <https://docs.unity.com/en-us/speedtree-modeler/10/generation-properties>
- Curves: <https://docs.unity.com/en-us/speedtree-modeler/10/curves>
- Variance: <https://docs.unity.com/en-us/speedtree-modeler/10/variance-editor>
- Branch properties: <https://docs.unity.com/en-us/speedtree-modeler/10/branch-generator-properties>
- Frond generator: <https://docs.unity.com/en-us/speedtree-modeler/10/frond-generator>
- Batched leaf generator: <https://docs.unity.com/en-us/speedtree-modeler/10/batched-leaf-generator>
- Forces: <https://docs.unity.com/en-us/speedtree-modeler/10/forces>
- Hand draw: <https://docs.unity.com/en-us/speedtree-modeler/10/hand-draw>
- Seasons: <https://docs.unity.com/en-us/speedtree-modeler/10/seasons>
- Growth: <https://docs.unity.com/en-us/speedtree-modeler/10/growth>
- Wind: <https://docs.unity.com/en-us/speedtree-modeler/10/wind>, Games: <https://docs.unity.com/en-us/speedtree-modeler/10/wind-games>
- Level of detail: <https://docs.unity.com/en-us/speedtree-modeler/10/level-of-detail>
- Files (create/open/save): <https://docs.unity.com/en-us/speedtree-modeler/10/create-open-or-save-files>
- Games export options: <https://docs.unity.com/en-us/speedtree-modeler/10/games-export-options>
- Import to Unity: <https://docs.unity.com/en-us/speedtree-modeler/10/import-to-unity>
- Import to Unreal: <https://docs.unity.com/en-us/speedtree-modeler/10/import-to-unreal>
- Runtime SDK: <https://docs.unity.com/en-us/speedtree-runtime-sdk/10/how-to-use-this-sdk>
- Community `.spm` parser notes (not vendor-supported): <https://github.com/dcc-mcp/dcc-mcp-speedtree/blob/main/docs/node-authoring.md>, <https://github.com/dcc-mcp/dcc-mcp-speedtree/blob/main/src/dcc_mcp_speedtree/graph.py>

Local install examined: `G:\Tools\SpeedTree\SpeedTree Modeler v10.2.1` (samples, tree templates, `templates/combined`,
`export_presets`, `vertex_packing`, `texture_packing`, `mesh_packing`, `standard_shaders`, `app_data/TreeInfoChoices.ini`).
