---
type: Reference
title: core-graph-and-format
description: Native file format, node registry and graph evaluator, with the CLI skeleton.
tags: [roadmap, done]
---

# core-graph-and-format

**Status:** done · **Priority:** 1 · **Created:** 2026-12-03 · **Updated:** 2026-12-03 · **Depends on:** — · **Origin:** TreeGenerator plan, 2026-12-03

## Goal

Native file format, node registry and graph evaluator, with the CLI skeleton.

## What exists today

Done 2026-12-03 (`knowledge/changes/2026-12-03/core-graph-and-format/`): `treegen/project.py` (load/save canonical bytes, shell validation, migrations), `treegen/schema/project.schema.json`, `treegen/graph.py` (type check, cycles, topological order, content-hash cache), `treegen/rng.py`, `treegen/params.py`, `treegen/nodes/base.py` (registry + catalog with JSON Schemas), `treegen/api.py`, `treegen/cli.py`, launchers `treegen.cmd` / `treegen.sh`; tests `tests/test_core.py`.

## Proposal

- `treegen/project.py`: load, save (stable key order, 6 significant digits, relative paths), validate, migrate.
- `treegen/schema/project.schema.json` (draft 2020-12).
- `treegen/graph.py`: typed ports, edge checks, cycle check, topological evaluation, content-hash cache per node.
- `treegen/rng.py`: per-node streams from `(seed, node id, stream version)`.
- `treegen/nodes/__init__.py`: registry, param specs (type, default, range, unit, help en/pt), JSON Schema per node.
- Param values: constant, `{value, variance}`, `{curve, domain, variance}` (`knowledge/product/node-catalog.md`).
- `treegen/api.py`, `treegen/cli.py`: `new`, `validate`, `nodes [--json]`; launchers `treegen.cmd`, `treegen.sh`.

## Acceptance (draft)

pytest: load/save round trip is byte-identical; bad edges and cycles are reported with node ids; same seed → same streams; `treegen nodes --json` validates against its own schema.
