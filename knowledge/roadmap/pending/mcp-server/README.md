---
type: Reference
title: mcp-server
description: MCP server so AI agents can build trees (design only for now).
tags: [roadmap, pending]
---

# mcp-server

**Status:** pending · **Priority:** — · **Created:** 2026-12-03 · **Updated:** 2026-12-03 · **Depends on:** web-editor · **Origin:** Owner's future list / research, 2026-12-03

## Goal

MCP server so AI agents can build trees (design only for now).

## What exists today

`treegen.api` is headless with JSON Schemas (`knowledge/product/architecture.md`).

## Proposal

- Tools: `list_nodes`, `describe_node`, `validate_project`, `build_project` (stats + preview PNG path), `export_project`, `apply_patch` (JSON Patch on the document).
- Resources: the node catalog, the project schema, sample projects.
- Transport: stdio, a thin wrapper over `treegen.api`; no geometry code of its own.

## Acceptance (draft)

Out of scope now (owner, 2026-12-03).
