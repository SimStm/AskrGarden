---
type: Change
title: Core graph and native format (slice 1)
description: Native .treegen.json load/save/validate/migrate, node registry with bilingual catalog and JSON Schemas, typed graph evaluator with cache, seeded streams, CLI skeleton.
tags: [change, core, format, graph, cli]
---

# Core graph and native format (slice 1)

- **Roadmap item:** `knowledge/roadmap/done/core-graph-and-format/` (priority 1).
- **Repositories:** tree-generator only.

## What changed

- `treegen/project.py`: canonical save (fixed top-level key order, sorted params, floats rounded to 6 significant
  digits, 2-space indent, LF), refusal of absolute paths, shell validation mirroring
  `treegen/schema/project.schema.json`, migration chain (empty at schema_version 1), refusal of newer files.
- `treegen/nodes/base.py`: `NodeSpec` / `Port` / `Param`, registration checks (value types, help in en and pt), a
  `seed_offset` param added to every node, `catalog()` with a JSON Schema per node's params.
- `treegen/graph.py`: edge parsing (`node.port`), type check (unknown nodes, params, ports, value types,
  single-connection inputs, required inputs, unique nodes, cycles) with node ids and paths, Kahn order stable by
  document order, evaluation of the nodes upstream of `tree_output`, content-hash cache. `lod_aware` nodes are the
  only ones whose cache key includes the LOD detail.
- `treegen/rng.py`: node stream seed = SHA-256 of `treegen/<version>/<seed>/<node id>/<seed_offset>`; sub-streams by
  integer keys (numpy `SeedSequence`).
- `treegen/params.py`: constant, `{value, variance}` and `{curve, domain, variance}` values.
- `treegen/api.py`, `treegen/cli.py` (`new`, `validate`, `nodes [--json]`, `build`, `export`, `import`, `pack`,
  `unpack`, `serve`), launchers `treegen.cmd` / `treegen.sh` (they put the repo on `PYTHONPATH`).
- Fixture `tests/fixtures/projects/v1/broadleaf.treegen.json`.

## Verification

`tests/test_core.py`: byte-identical save/load round trip, rounding, newer file refused, absolute path refused,
fixtures load, shell errors, bad edges / cycles / params / missing inputs named by node id, stable and independent
streams, `seed_offset` re-rolls only its node, cache re-runs only changed nodes, catalog defaults validate against
their own schemas, `treegen nodes --json`.
