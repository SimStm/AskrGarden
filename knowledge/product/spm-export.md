---
type: Concept
title: Writing SpeedTree files (.spm)
description: How AskrGarden writes edits back into a SpeedTree .spm file (patch) or builds a new .spm project from any tree (synthesize), from the CLI, API, server, editor and MCP, and what is not verified yet.
tags: [product, export, speedtree, spm]
---

# Writing SpeedTree files (`.spm`)

AskrGarden can write a SpeedTree Modeler project (`.spm`) in two ways: **patch** the original file an imported
tree came from, keeping everything the importer did not map untouched, or **synthesize** a new minimal project from
any AskrGarden tree. The reading side is [`spm-import.md`](spm-import.md); the format study is
[`knowledge/research/speedtree-modeler-10.md`](../research/speedtree-modeler-10.md), section 6.

## Where it lives

- **Editor:** the **Export** dialog (`Ctrl+E`) lists **SpeedTree** (`spm`) with the other formats. For a tree
  converted from a `.spm`, a checkbox **Update the original file** (`data-export="spm-writeback"`) appears; off
  (the default) writes a new `.spm` into the destination folder, on overwrites the file named in
  `doc.source.spm.original` after a warning. The dialog shows that original path and the same choice in *Copy CLI*.
- **Command line:**
  ```powershell
  .\askrgarden-cli.cmd export my.treegen.json -f spm -o out\my        # new .spm (patched copy if imported, else synthesized)
  .\askrgarden-cli.cmd export my.treegen.json -f spm --spm-write-back # overwrite the original .spm recorded on import
  .\askrgarden-cli.cmd spm-patch original.spm my.treegen.json -o out\my_edited.spm
  .\askrgarden-cli.cmd spm-patch original.spm my.treegen.json --in-place
  ```
  `-f spm` can be combined with mesh formats (`-f glb,fbx,spm`); with only `spm` no geometry is built.
  `spm-patch` prints the patch report as JSON; it defaults to writing `<project folder>/<project name>_speedtree.spm`
  and only overwrites `original.spm` with `--in-place`.
- **API:** `treegen.api.export_speedtree(doc, out_path, base_dir=".", write_back=False, original=None,
  allow_overwrite=None) -> report`; `treegen.api.speedtree_original(doc) -> str | None`.
- **Server:** `POST /api/export` accepts `"spm"` in `formats` and `spm_write_back: true`; the answer carries
  `spm: report` and the `.spm` in `files` (also as a single-file download). See
  [`web-editor.md`](web-editor.md) for the route details.
- **MCP:** `export_project` accepts `formats: [..., "spm"]` and `spm_write_back`; `spm` in the result is the report.
- **Python:** `treegen.spm_write.write(doc, out_path, base_dir=None, write_back=False, original=None,
  allow_overwrite=None)` dispatches to `patch(...)` or `synthesize(...)`; `treegen.spm_write.SpmWriteError` is raised
  for unreadable originals or invalid documents.

## Patch (write back into an imported project)

`patch` reads the original `.spm` / `.stt` (gzip or plain XML, same tolerance as the importer), updates in place
only the SpeedTree properties listed in `doc.source.spm.generators[guid].bindings` (recorded by the importer:
AskrGarden parameter, SpeedTree property name, inverse conversion, original value), and writes a gzipped `.spm`
with the original XML declaration. Everything else is kept as-is: `<Assets>`, `<Nodes>` cache, `<Links>`, forces,
statistics and every property the importer did not bind. Number text keeps integer/float style; variances are
updated on `SplineProperty` elements; a misspelt or absent property is added with a warning.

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

`synthesize` builds a minimal SpeedTree project from the document's node graph: `trunk` → `Tree` (level 0) + a
`Branch` "Trunk"; each `branches` node → a `Branch` on the generator of its `select` level; `leaves` → `Leaf Mesh`,
`fronds` → `Frond`, `fins` → `Fin`, `decals` → `Decal`, `cap` → `Cap`, `knots` → `Knot`. Parameters map to the
corresponding SpeedTree properties (counts with the observed `Generation:Mode` values, ranges, angles, lengths,
radii, size, gravity), materials become `Material_v8` assets (colour factors, and texture references when the paths
resolve from `base_dir`), explicit `<Links>` join generators and GUIDs are deterministic. No `<Nodes>` cache or
`<Statistics>` are written: SpeedTree regenerates them on load.

Report keys: `mode: "new"`, `out`, `generators` (node → generator type, name, GUID), `skipped` (nodes or params
without a SpeedTree counterpart) and `warnings`. The report always includes the warning `experimental: not verified
in licensed SpeedTree`.

## Limits

- **Not verified in SpeedTree Modeler.** The files are structurally valid XML and the installed 10.2.1 samples
  round-trip through parse/patch, but opening a patched or synthesized `.spm` in a licensed Modeler and letting it
  regenerate geometry was not checked here (the installed Modeler needs a licensed desktop session). This is the
  open unknown `speedtree-spm-writeback` verification item on the roadmap.
- Patched files are re-serialized by Python's XML writer (empty elements may become `<Tag />`, indentation may
  differ where new elements were added); semantic content is preserved.
- Synthesis is approximate: parameters without a SpeedTree property keep SpeedTree defaults, and non-branch
  nodes (`lsystem`, `space_colonization`, modifiers without a branch counterpart) are skipped and reported.
- SpeedTree runtime exports (`.st`, `.st9`, `.stsdk`), seasons, growth and the Fan wind settings are not written.
