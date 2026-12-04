---
type: Playbook
title: One headless pipeline
description: Every front end calls treegen.api; the editor never builds geometry itself; same file, same bytes.
tags: [agents, rules, architecture]
---

# One headless pipeline

- Do route the CLI, the web server, and any future MCP server or desktop shell through `treegen.api`.
- Do make every feature work headless (JSON in, files and JSON out) before it gets UI.
- Do not build or edit geometry in JavaScript: the editor shows the GLB the server returns.
- Do not add a code path that only one front end takes for the same result. An editor export and `askrgarden-cli export`
  of the same document write the same bytes (tested).
- See also: `knowledge/product/architecture.md`.
