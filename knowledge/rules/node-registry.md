---
type: Playbook
title: The node registry is the source of truth
description: Ports, params, defaults, ranges and bilingual help of every node live in the registry and nowhere else.
tags: [agents, rules, nodes]
---

# The node registry is the source of truth

- Do define a node's ports, params (type, default, range, unit), English doc and pt-BR/English help in its
  `treegen/nodes/` class. The CLI (`askrgarden-cli nodes`), `/api/nodes`, the JSON Schemas and the editor read from there.
- Do add, with every new node or param: a test, the help in both languages, and a line in
  `knowledge/product/node-catalog.md`.
- Do not hard-code param labels, ranges or help in `web/`.
- Do write a migration in `treegen/project.py` when a param is renamed or its meaning changes.
