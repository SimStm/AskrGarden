---
type: Concept
title: Native file format (.treegen.json)
description: The project file is one JSON document with a schema version, external textures by relative path, and an optional zip bundle for sharing.
tags: [product, file-format, json, schema]
---

# Native file format — `.treegen.json`

## Decision

**One JSON document** per tree, named `<name>.treegen.json`. Optional **bundle** `<name>.treegenz` (a zip of the
document plus its textures) only for sharing. Not JSONL, and the zip is never the working format.

Why (research: `knowledge/research/file-formats-and-fbx.md`, section E):

| Need | One JSON document | JSONL | Zip as working file |
| --- | --- | --- | --- |
| Schema version and migrations | one `schema_version` at the top | per line, awkward | inside, fine |
| Git diffs | line diffs, small with stable key order | fine for logs, not for a nested graph | binary blob |
| Textures | external, by relative path | same | embedded |
| AI agents and MCP | read and write it whole, validate with JSON Schema | must reassemble records | must unzip |
| Editors | any text editor, JSON tooling (`.json` suffix) | partial | none |

JSONL fits streams and logs; a node graph is one nested object whose parts reference each other, so it belongs in
one document. The double suffix keeps `.json` tooling working and still says what the file is.

## Shape (schema_version 1)

```json
{
  "format": "treegen",
  "schema_version": 1,
  "generator": "treegen 0.1.0",
  "name": "Oak sample",
  "units": "meters",
  "up_axis": "+Y",
  "seed": 1234,
  "graph": {
    "nodes": [
      {"id": "trunk", "type": "trunk", "params": {"length": 6.0, "base_radius": 0.25}},
      {"id": "boughs", "type": "branches", "params": {"count": 9, "angle": 55}},
      {"id": "bark", "type": "pbr_material", "params": {
        "name": "bark",
        "pbrgen_manifest": "textures/oak_bark_manifest.json",
        "base_color": {"path": "textures/oak_bark_BaseColor.png", "color_space": "srgb"},
        "normal": {"path": "textures/oak_bark_Normal.png", "color_space": "linear", "normal_convention": "opengl"}
      }},
      {"id": "bark_mesh", "type": "bark_mesher", "params": {"radial_segments_max": 10, "uv_tiles_around": "auto"}},
      {"id": "out", "type": "tree_output", "params": {"lods": [1.0, 0.5, 0.2]}}
    ],
    "edges": [
      {"from": "trunk.skeleton", "to": "boughs.parent"},
      {"from": "boughs.skeleton", "to": "bark_mesh.skeleton"},
      {"from": "bark.material", "to": "bark_mesh.material"},
      {"from": "bark_mesh.mesh", "to": "out.meshes"}
    ]
  },
  "export": {"default_format": "glb"},
  "editor": {"positions": {"trunk": [0, 0], "boughs": [260, 0]}, "viewport": {"x": 0, "y": 0, "zoom": 1}}
}
```

Rules:

- `format` and `schema_version` are required. `schema_version` is an integer; it goes up only when an old reader
  would misread a new file.
- **Node ids** are stable strings chosen when the node is created (`trunk`, `branches_2`…); they seed the node's
  random stream, so renaming a node re-rolls it. The editor never renumbers ids.
- **Edges** use `"<node id>.<port>"` strings.
- `params` holds **every** param, not only the ones that differ from the defaults, so a file builds the same tree
  after a later version changes a default. Missing params (hand-written files) take the catalog default.
- **Materials are nodes** (`pbr_material`), so the whole tree is one graph that an agent can read in one pass.
- **Editor-only state** (node positions, viewport, collapsed panels) lives under `editor`, so the graph section diffs
  cleanly when only the layout moved, and headless tools can drop it.
- **Paths** are relative to the document, with forward slashes. Absolute paths are refused on save (portability
  between Windows and macOS).
- Keys are written sorted inside `params`, nodes and edges in creation order, 2-space indent, UTF-8, LF, trailing
  newline. Floats are rounded to 6 significant digits on save so diffs stay quiet.

## Versioning and migration

- `treegen/project.py` holds an ordered list of migrations `migrate_1_to_2(doc) -> doc`, each a pure function.
- Loading a file with an older version runs the chain in memory; saving writes the current version. A file newer than
  the reader is refused with a clear message.
- `tests/fixtures/projects/v<N>/` keeps one sample per released version; a test loads every one.

## JSON Schema

- `treegen/schema/project.schema.json` (draft 2020-12) validates the document shell.
- `askrgarden-cli nodes --json` / `GET /api/nodes` emits the node catalog with a JSON Schema per node's params, generated
  from the node registry. `askrgarden-cli validate file.treegen.json` checks both: shell and every node's params and edges.
- These schemas are the contract for AI agents and the future MCP server.

## Bundle — `.treegenz`

A zip with `project.treegen.json` at the root plus every referenced file under its relative path, and
`bundle.json` (`{"format": "treegen-bundle", "bundle_version": 1}`). `askrgarden-cli pack` / `askrgarden-cli unpack`. Opening a
bundle in the editor unpacks it into a folder first.

## Open questions

- None blocking. A future binary cache of built meshes (for very large forests) would live beside the file, never
  inside it.
