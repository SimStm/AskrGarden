---
type: Concept
title: Writing .spm files
description: How AskrGarden writes edits back into a .spm file (patch) or builds a new .spm project from any tree (synthesize), from the CLI, API, server, editor and MCP, and what is not verified yet.
tags: [product, export, spm]
---

# Writing `.spm` files

AskrGarden can write a `.spm` tree project in two ways: **patch** the original file an imported
tree came from, keeping everything the importer did not map untouched, or **synthesize** a new minimal project from
any AskrGarden tree. The reading side is [`spm-import.md`](spm-import.md).

## Where it lives

- **Editor:** the **Export** dialog (`Ctrl+E`) lists **SPM** (`spm`) with the other formats. For a tree
  converted from a `.spm`, a checkbox **Update the original file** (`data-export="spm-writeback"`) appears; off
  (the default) writes a new `.spm` into the destination folder, on overwrites the file named in
  `doc.source.spm.original` after a warning. The dialog shows that original path and the same choice in *Copy CLI*.
- **Command line:**
  ```powershell
  .\askrgarden-cli.cmd export my.askrgarden -f spm -o out\my        # new .spm (patched copy if imported, else synthesized)
  .\askrgarden-cli.cmd export my.askrgarden -f spm --spm-write-back # overwrite the original .spm recorded on import
  .\askrgarden-cli.cmd spm-patch original.spm my.askrgarden -o out\my_edited.spm
  .\askrgarden-cli.cmd spm-patch original.spm my.askrgarden --in-place
  ```
  `-f spm` can be combined with mesh formats (`-f glb,fbx,spm`); with only `spm` no geometry is built.
  `spm-patch` prints the patch report as JSON; it defaults to writing `<project folder>/<project name>_edited.spm`
  and only overwrites `original.spm` with `--in-place`.
- **API:** `treegen.api.export_spm(doc, out_path, base_dir=".", write_back=False, original=None,
  allow_overwrite=None) -> report`; `treegen.api.spm_original_path(doc) -> str | None`.
- **Server:** `POST /api/export` accepts `"spm"` in `formats` and `spm_write_back: true`; the answer carries
  `spm: report` and the `.spm` in `files` (also as a single-file download). See
  [`web-editor.md`](web-editor.md) for the route details.
- **MCP:** `export_project` accepts `formats: [..., "spm"]` and `spm_write_back`; `spm` in the result is the report.
- **Python:** `treegen.spm_write.write(doc, out_path, base_dir=None, write_back=False, original=None,
  allow_overwrite=None)` dispatches to `patch(...)` or `synthesize(...)`; `treegen.spm_write.SpmWriteError` is raised
  for unreadable originals or invalid documents.

## Patch (write back into an imported project)

`patch` reads the original `.spm` / `.stt` (gzip or plain XML, same tolerance as the importer), updates in place
only the properties listed in `doc.source.spm.generators[guid].bindings` (recorded by the importer:
AskrGarden parameter, property name, inverse conversion, original value), and writes a gzipped `.spm`
with the original XML declaration. Everything else is kept as-is: `<Assets>`, `<Nodes>` cache, `<Links>`, forces,
statistics and every property the importer did not bind. Number text keeps integer/float style; variances are
updated on `SplineProperty` elements; a misspelt or absent property is added with a warning.

A copy in another folder gets its texture and mesh paths rewritten, so it finds the same files.

Report keys: `mode: "patch"`, `original`, `out`, `changed` (`node`, `param`, `property`, `from`, `to`), `unchanged`,
`skipped` (mappings that cannot be inverted or whose node/generator is missing) and `warnings`. Same document and
original → same bytes.

Safety:
- The original file is never overwritten unless asked: CLI `--spm-write-back` / `spm-patch --in-place`, the
  editor checkbox, server `spm_write_back: true` or MCP `spm_write_back: true`. Exporting a copy into another folder
  patches the original in memory and writes the result to the new path.
- If a patch cannot be applied (for example the recorded original is unreadable), exporting a new `.spm` falls back
  to synthesis and adds a warning to the export; explicit write-back reports an error instead.

## Synthesize (any AskrGarden tree → new `.spm`)

`synthesize` builds a minimal project from the document's node graph: `trunk` → `Tree` (level 0) + a
`Branch` "Trunk"; each `branches` node → a `Branch` on the generator of its `select` level; `leaves` → `Leaf Mesh`,
`fronds` → `Frond`, `fins` → `Fin`, `decals` → `Decal`, `cap` → `Cap`, `knots` → `Knot`. Parameters map to the
corresponding properties (counts with the observed `Generation:Mode` values, ranges, angles, lengths,
radii, size, gravity; curves by position on the parent go to `CompoundParentSpline`), materials become `Material_v8` assets (colour factors, and texture references when the paths
resolve from `base_dir`, those of a PBRGenerator manifest included), explicit `<Links>` join generators and GUIDs are
deterministic. The tree is grown when the file is opened.

What a new file must have to open and be dressed:

- a `<Window>`: without one the file is refused. It also holds the camera;
- one `<Node Type="Tree">` in `<Nodes>` for the `Tree` generator: without it the file does not open;
- `MultiPropertyChildren` on every list property (`Materials:Branch`, `Leaves:Type`, ...), or the materials are ignored;
- a mesh for leaves: `<name>_<material>.obj`, a card written beside the `.spm`, is the cutout of the material. Keep both together;
- the opacity named as a map of its own: the alpha of the leaf picture (`TexSource` 4).

Report keys: `mode: "new"`, `out`, `files` (the leaf cards), `generators` (node → generator type, name, GUID), `skipped` (nodes or params
without a counterpart) and `warnings`. The report always says that the tree
is drawn again: the same recipe, not the same branches.

## Limits

- A tree written back and a new file with bark and leaves open with their materials (2026-12-23). Fronds, fins, decals, caps and
  knots of a new file were not checked.
- Texture paths are relative to the `.spm`. Export into a folder: a file downloaded through the browser does not find them.
- An edited curve is not written back; the value it multiplies is, for lengths, radii and sizes.
- Patched files are re-serialized by Python's XML writer (empty elements may become `<Tag />`, indentation may
  differ where new elements were added); semantic content is preserved.
- Synthesis is approximate: parameters without a property in the format keep its defaults, and non-branch
  nodes (`lsystem`, `space_colonization`, modifiers without a branch counterpart) are skipped and reported.
- Runtime exports (`.st`, `.st9`, `.stsdk`), seasons, growth and the Fan wind settings are not written.
