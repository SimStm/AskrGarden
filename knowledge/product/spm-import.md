---
type: Concept
title: Opening SpeedTree files (.spm / .stt)
description: How AskrGarden reads a SpeedTree Modeler project or template with its materials, textures, embedded card meshes and every generator type, what it maps into the node graph, and which approximations it reports.
tags: [product, import, speedtree, spm]
---

# Opening SpeedTree files (`.spm` / `.stt`)

AskrGarden can read a tree saved by SpeedTree Modeler (`.spm`) or one of its generator templates (`.stt`) and convert
it into an ordinary, editable AskrGarden project, carrying its materials, textures and leaf card shapes along.

## Where it lives

- **Editor:** *File > Importar…* (`Import…`) lists the source formats; **SpeedTree Modeler (.spm, .stt)** is open
  today (FBX, glTF, OBJ and USD are placeholders for later). Picking a file uses the operating system's own file
  dialog and loads the converted tree. The converted project and its assets are staged in your library under
  `Imported/<name>/` (the original SpeedTree file is never modified); `Save` writes that copy, `Save as` puts your own
  copy anywhere and copies the textures/meshes it references. A notice shows mapped and skipped generators and
  approximations.
- **Command line:**
  ```powershell
  .\askrgarden-cli.cmd import tree.spm -o out\tree.askrgarden   # convert; textures and meshes copied beside it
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

## What is kept

The file is gzip-compressed XML, read with the standard library; no other program runs and the original is never changed.
Runtime exports (`.st`, `.st9`, `.stsdk`) are binary engine formats and are not read.

| In the file | AskrGarden |
| --- | --- |
| `Tree` and the root `Branch` | `trunk`, and the species name on `tree_output` |
| nested `Branch` | `branches`, one level each (`level_<n>`), with `placement = saved` when the file keeps its instances |
| `Leaf Mesh`, `BatchedLeaf` | one `leaves` per layer, with its own material and `leaf_mesher`; the embedded card is its `mesh_input` |
| `Frond` | `fronds` with `style = spine`: one card along the stem, bent with it |
| `Cap`, `Knot`, `Fin`, `Decal`, `MeshDetail` | `cap`, `knots`, `fins`, `decals`, custom card leaves |
| materials | `pbr_material`: colour, opacity, normal, gloss (inverted to roughness), metallic, occlusion, height, light through the leaf; the colour sliders of each map are applied to a copy of the picture |
| seasons | `seasons` of each material |
| wind, LODs, collision capsules | `tree_output` |
| sun and sky | `source.spm.light`, used by the preview while **Light of the imported file** is on |

**Saved placement.** `placement = saved` keeps one row per stem or leaf: `[parent, x, y, z, ...]` in meters, +Y up. Thickness,
size and the curve between the points still come from the node, so they edit as usual; numbers drawn by chance are kept in
`saved_draws`, and parts changed by hand in the file keep their change. Another `placement` grows the node from its rules.

Textures are copied to `<name>_textures/<material>/`, embedded cards to `<name>_meshes/`. `source.spm` keeps the path of the
original, the unit scale and the bindings used by [`spm-export.md`](spm-export.md).

## Limits

- `Zone`, `Vine`, `Stitch` and template helpers are skipped and listed in the report; so is everything approximated.
- Some random numbers are not kept: the side of fronds without leaves, small bumps of the bark, the foot of the trunk.
- Leaf edits of the *Final Adjustments* and *Deformation* groups, growth timelines and billboard settings are not read.

## Report

`report` has `generators`, `skipped`, `warnings`, `approximations`, `materials`, `textures`, `meshes` and `settings`. The CLI prints
it, MCP returns it and the editor shows a short notice.
