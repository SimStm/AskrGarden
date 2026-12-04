---
type: Concept
title: Architecture
description: One headless Python core evaluates a node graph into a tree; the CLI, the local web editor and future MCP/desktop/web front ends all call it with JSON in and files out.
tags: [product, architecture]
---

# Architecture

## Purpose

TreeGenerator builds trees for game engines (Unity first) and offline render from a **node graph** saved as a JSON
document. The same graph gives the same tree, byte for byte, whatever front end runs it.

## Layers

```
            .treegen.json (graph + materials + export settings)
                              │
                     treegen.api  (headless, JSON in / JSON out)
          ┌──────────────┬────┴────────────┬────────────────────┐
     treegen.cli    treegen.server     (future) MCP server   (future) desktop shell
     (argparse)     (stdlib http,      wraps treegen.api      Tauri/Electron around
                     127.0.0.1)                                the local server
                         │
                web/ (React + React Flow + three.js), talks only JSON + GLB to the server
```

Inside the core:

```
treegen/
  project.py      load / save / validate / migrate the native format (file-format.md)
  schema/         JSON Schemas: the project file, the node catalog (generated from the registry)
  graph.py        nodes, ports, edges; type check, topological order, evaluation with a content-hash cache
  nodes/          one module per node family; a registry maps type -> class (node-catalog.md)
  skeleton.py     the Skeleton data type: stems (polylines with radius, parent, level, offset on parent)
  rng.py          seeded random streams; one stream per node, derived from the graph seed + node id
  mesh/           tube mesher (parallel-transport frames), leaf cards, normals, UVs, engine vertex data
  material.py     material slots and texture bindings; PBRGenerator manifest import (textures-and-materials.md)
  io/             glb.py / gltf, obj.py, usda.py, fbx.py (binary 7.4 writer + reader) (export-and-import.md)
  api.py          build(project) -> TreeResult; export(result, format, path); describe_nodes(); validate(doc)
  cli.py          new, validate, build, export, import, nodes, serve
  server.py       JSON API + static files of the built editor
```

## Data flow

1. **Graph** — a DAG of typed nodes. Edges carry typed values: `skeleton`, `mesh`, `material`, `texture`, `volume`,
   `curve`, `scalar`.
2. **Skeleton stage** — generator nodes (trunk, branches, space colonization…) and modifiers (bend, prune, radius
   rule…) produce one `Skeleton`: every stem as a polyline with per-point radius, its parent stem, its level and where
   on the parent it starts. Every generator emits the same type, so meshing, wind data, LOD and export never care
   which generator made a stem (research: `knowledge/research/research-implications.md`).
3. **Mesh stage** — mesher nodes turn stems into bark tubes and leaf placements into cards, with UVs, normals,
   tangents and engine vertex data (`engine-data.md`).
4. **Output** — the `Tree Output` node gathers meshes per material slot, the LOD settings and the export defaults.
   `api.build` returns a `TreeResult` (meshes, materials, stats, warnings); writers turn it into files.

## Invariants

- **One pipeline.** The CLI, the editor preview, the editor export and the Python API all call `treegen.api`. The
  editor never generates geometry in JavaScript: the server returns GLB, and the viewport loads it. An editor export
  and `askrgarden-cli export` with the same file write the same bytes (tested).
- **Deterministic.** No randomness without the graph seed; per-node streams come from `hash(seed, node_id)`, so
  editing one node does not re-roll the others. No dependence on cache state.
- **Headless first.** Every feature is reachable from `treegen.api` with JSON input and JSON output (plus file
  paths), before it gets UI. This is what the future MCP server and desktop app need.
- **Units and axes.** Meters, right-handed, +Y up, the tree grows from the origin along +Y (glTF convention).
  Writers convert where a format needs it (for example FBX axis and unit settings).
- **Dependencies.** Core: Python 3.12+, numpy. Optional extras need the owner's yes. Web: npm packages inside `web/`.

## Why the core is Python with numpy only

- The tool sits next to PBRGenerator (also Python + numpy) and can call it or read its output directly.
- A numpy-only core can later run in the browser through Pyodide, which is the cheapest route to the future static
  web version (no server needed).
- Generation of a game tree (tens of thousands of vertices) is fast enough in numpy for an interactive preview
  through the local server; the budget is under 300 ms for a typical tree, measured by tests.

## Future surfaces (designed, not built)

See `knowledge/roadmap/pending/` items `mcp-server`, `desktop-app`, `web-publication`. All three wrap
`treegen.api`; none adds a code path of its own.
