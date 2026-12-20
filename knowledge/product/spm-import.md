---
type: Concept
title: Opening SpeedTree files (.spm / .stt)
description: How AskrGarden reads a SpeedTree Modeler project or template with its materials, textures, embedded card meshes and every generator type, what it maps into the node graph, and which approximations it reports.
tags: [product, import, speedtree, spm]
---

# Opening SpeedTree files (`.spm` / `.stt`)

AskrGarden can read a tree saved by SpeedTree Modeler (`.spm`) or one of its generator templates (`.stt`) and convert
it into an ordinary, editable AskrGarden project, carrying its materials, textures and leaf card shapes along. The
study behind it is [`knowledge/research/speedtree-modeler-10.md`](../research/speedtree-modeler-10.md), sections 1-6.

## Where it lives

- **Editor:** *File > Importar…* (`Import…`) lists the source formats; **SpeedTree Modeler (.spm, .stt)** is open
  today (FBX, glTF, OBJ and USD are placeholders for later). Picking a file uses the operating system's own file
  dialog and loads the converted tree. The converted project and its assets are staged in your library under
  `Imported/<name>/` (the original SpeedTree file is never modified); `Save` writes that copy, `Save as` puts your own
  copy anywhere and copies the textures/meshes it references. A notice shows mapped and skipped generators and
  approximations.
- **Command line:**
  ```powershell
  .\askrgarden-cli.cmd import tree.spm -o out\tree.treegen.json   # convert; textures and meshes copied beside it
  .\askrgarden-cli.cmd import tree.spm                            # print a JSON report, write nothing
  ```
  `--scale` overrides the unit factor (default `0.3048`, feet to meters). With `-o`, referenced textures go to
  `<folder>/<name>_textures/` and decoded embedded card meshes to `<folder>/<name>_meshes/`; without `-o` nothing is
  copied and the report lists what would be.
- **API:** `treegen.api.import_speedtree(path, name=None, scale=None, out_dir=None) -> {"doc", "report"}`.
- **MCP:** the `import_speedtree` tool (`path`, `out`, `name`, `scale`); with `out` the assets are copied beside the
  saved project.
- **Python:** `treegen.spm.load(path)`, `treegen.spm.describe(path)` and `treegen.spm.convert(path, name=None,
  scale=0.3048, seed=1234, out_dir=None)`.

## What the file is

`.spm` and `.stt` are gzip-compressed XML (plain XML is accepted too). A project holds a `Tree` generator and a
hierarchy of generators (`Branch`, `Frond`, `Leaf Mesh`, `BatchedLeaf`, `Cap`, `Knot`, `Fin`, `Decal`, `MeshDetail`,
`Zone`, ...), each with `Property` / `SplineProperty` values (value, variance, profile and parent curves);
`<Assets>` holds the PBR materials (`Material_v8`, with their texture maps and flags) and mesh assets (`Mesh`, either
embedded binary data or a relative file path); `<Links>` holds the generator-to-generator parent links and `<Nodes>`
the cached generated instances (linked by `GeneratorGUID` / `ParentGUID`). Template files (`.stt`) may be an older
version with only `<Generators>`.

The importer reads the XML with the standard library and never runs SpeedTree. It does not modify the original file.
SpeedTree's runtime exports (`.st`, `.st9`, `.stsdk`) are binary engine formats and are **not** imported; export
those from SpeedTree as FBX if you need the mesh itself.

## What is mapped

| SpeedTree | AskrGarden |
| --- | --- |
| `Tree` generator | root of the hierarchy; `TreeInfo` metadata (species, names) on `tree_output` |
| root `Branch` generator | `trunk` (length, base radius, taper, stem count, flare) |
| nested `Branch` generators | `branches` chain (`level_<n>` selection, count from the cached instance ratio, start/end range, angle, length and parent fraction, radius ratio, gravity/bend). SpeedTree's `Spine:Orientation:Start angle` is the elevation above the horizontal, so it becomes our angle from the parent tangent (`90° - start angle`); `Spine:Length:+ % of parent` multiplies the parent's full length, as the branch generator already does, and children are not limited to the parent's remaining length. Branch generators with `Skin:Type = 3` (spine only, used to carry fronds) keep their stems but get no bark tube |
| `Cap` | `cap` mesher (dome/collar on the parent stem tips; `Cap:Size`, `Cap:Slope`, lip and spread properties) |
| `Knot` | `knots` mesher (burls along the parent stems; count from cached instances, range, size, height) |
| `Fin` | `fins` foliage layer + its own `leaf_mesher` and material |
| `Decal` | `decals` foliage layer + its own `leaf_mesher` and material (embedded mesh as custom card when present) |
| `Leaf Mesh`, `BatchedLeaf` (all layers) | one `leaves` node per layer, each with its own `pbr_material` and `leaf_mesher`, `tip_cluster = 0` and `source_node` set to its parent branch node; embedded card mesh as `mesh_input` → `leaf_mesher.custom_card` (`card = custom`) |
| `Frond` (all layers) | one `fronds` node per layer with `style = spine` (one whole card per frond-shoot stem, stretched along the stem and bent with it, length from the parent spine), `size = 1.0` multiplier, `source_node` set to its parent branch node; its `leaf_mesher` has `bend_along_stem = true` and the embedded frond mesh as custom card |
| `MeshDetail` | `leaves` with the embedded mesh as custom card (external-only files are skipped and reported) |
| `<Assets><Material_v8>` | one `pbr_material` per material used: `Color` → `base_color`, `Opacity` → `opacity` (`alpha_mode: mask` for cutouts), `Normal` → `normal`, `Gloss` → `roughness` (inverted), `Specular`/`Metallic` → `metallic`, `AO` → `occlusion`, `Height` → `height`, `SubsurfaceColor` → `translucency`; `TwoSided` → `double_sided`; material groups resolve to their concrete member |
| `<Assets><Mesh>` (`EmbeddedData_v7`) | decoded to OBJ in `<name>_meshes/` (positions, UVs, indices, normalized card space) and wired to the leaf mesher |
| — | `radius_rule`, one lean `bark_mesher` per bark material (`levels` selects its skeleton levels; radial sides 3–6, 0.5 rings/m, no caps, to stay near SpeedTree's game mesh budget), `tree_output` |

Referenced texture files are copied into `<name>_textures/<material>/<file>` (only the maps actually used). The
converted document records its origin under the top-level `source` key; `source.spm` keeps the original path, unit
scale, per-generator GUIDs and the bindings (`param` → SpeedTree property, inverse conversion, original value) used
for [writing back](spm-export.md). Every mapped node keeps a `level_<n>` selection for its parent generator, so the
converted graph builds as a deterministic AskrGarden tree and can be edited with every node, modifier, material and
export option.

## Approximations and limits (also listed in the import report)

- **Units:** SpeedTree lengths in these files are feet (inferred from template bounds and trunk lengths); they are
  converted to meters with `0.3048`. The tree is regenerated in AskrGarden's +Y-up space, so SpeedTree's Z-up axes do
  not need rotation.
- **Generation modes** (Absolute, Interval, Phyllotaxy, Bifurcation, etc.) are not reproduced one-to-one. Counts are
  derived from the cached instance tree (children nodes / parent nodes) and clamped to keep builds interactive; the
  `First`/`Last` range, start angle, length/parent fraction, radius ratio, gravity and size values are mapped to our
  params. Non-flat profile curves on length properties become `along_parent` curves. Placement is approximated as
  `spiral` (or random/alternate for leaves).
- **Deeper levels:** AskrGarden's level selector covers `level_0` to `level_4`; deeper SpeedTree levels are attached
  to `level_4` with a note in the report.
- **Leaf and fin size** uses SpeedTree's scene unit, feet in these files, converted to meters with `0.3048` and
  clamped to 0.02–3.0 m. Embedded card meshes keep their own shape; leaf textures and atlas layouts follow the
  SpeedTree material maps. A `Frond` is one mesh along its parent spine (SpeedTree does not stretch it with an
  independent length), so its card follows the whole stem and bends along it.
- **Spine-only branches:** SpeedTree branch generators with `Skin:Type = 3` draw no tube (they only carry fronds or
  other children); their level is left out of the bark meshers when no skinned branch shares it, and a mixed level is
  meshed with a note in the report.
- **Textures:** map brightness/contrast/saturation adjustments are not baked (the colour tint is folded into the
  material factor). Normal maps are assumed OpenGL (+Y up) unless SpeedTree marks them inverted; this is an
  assumption recorded in the report.
- **Workflow helper generators:** `Zone` is a placement region (its children attach to the zone's parent) and
  `Base`, `BaseRef`, `Stitch`, `Target`, `BranchMesh`, `Conversion-Tools` and `Spine` are photogrammetry/template
  helpers, not visual geometry; they are skipped and listed with their reason. `MeshDetail`/`Decal` that reference
  only an external file that is not on disk are skipped and reported.
- **Not imported:** seasons and material variants (only the active material set is used), the growth timeline, wind
  settings and SpeedTree's billboard/LOD compile settings (AskrGarden writes its own wind data, LODs and impostor).
- **Write-back:** edits can be written back to the source `.spm` or exported as a new `.spm`; see
  [`spm-export.md`](spm-export.md). Whether the licensed SpeedTree Modeler reopens the result is not yet verified.

## Report

`convert` returns `(doc, report)`; `report` holds `format`, `file`, `version`, `generators` (type, name, instances,
which node it became, note), `skipped` (name, type, reason), `warnings`, `approximations`, `materials`, `textures`,
`meshes`, `settings` and `stats`. The CLI prints it as JSON; the editor shows its counts and a compact notice; the
MCP tool returns it with the saved project path.
