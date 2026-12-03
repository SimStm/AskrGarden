---
type: Reference
title: Always-on agent rules
description: Short, agent-agnostic rules. Load every file in this directory before implementing.
tags: [agents, rules]
---

# Always-on rules

These files are **tool-agnostic**. `AGENTS.md` tells agents to read every `*.md` here (except this README) at the
start of a task. Keep each rule short and enforceable; depth lives in `knowledge/product/`.

| File | Topic |
| --- | --- |
| [`english-artifacts.md`](./english-artifacts.md) | English for durable artifacts, bilingual UI |
| [`local-environment.md`](./local-environment.md) | venv, pip cache and node_modules stay inside the repo |
| [`originality.md`](./originality.md) | study other tools, never copy their names, branding, UI or files |
| [`one-pipeline.md`](./one-pipeline.md) | every front end calls `treegen.api`; no geometry in JS |
| [`determinism.md`](./determinism.md) | seeded per-node random streams, same file = same bytes |
| [`node-registry.md`](./node-registry.md) | node ports, params and help live only in the registry |
| [`file-format.md`](./file-format.md) | schema bump + migration + fixture for format changes |
| [`roadmap.md`](./roadmap.md) | future work lives only in `knowledge/roadmap/<status>/<item>/` |
