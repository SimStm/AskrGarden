---
type: Reference
title: mcp-server
description: MCP server (stdio) so AI agents can build, edit, preview and export trees; implemented, waiting for a check with a real MCP client.
tags: [roadmap, in-validation]
---

# mcp-server

**Status:** in-validation · **Priority:** — · **Created:** 2026-12-03 · **Updated:** 2026-12-04 · **Depends on:** web-editor · **Origin:** Owner's future list / research, 2026-12-03

## Goal

MCP server so AI agents can build trees: create a project from a preset, edit the graph, look at a preview, check
the numbers and export engine-ready files, with every tool documented for the model.

## What exists today

- `treegen/mcp_server.py` (standard library only, newline-delimited JSON-RPC on stdio) and the `askrgarden-cli mcp`
  command (`--root`, `--library`, `--allow`). Thin wrapper over `treegen.api`: no geometry code of its own.
- 27 tools, 5 resources (guide, node catalog, project schema, sample projects, node template) and 2 prompts.
  Reference: `knowledge/product/mcp-server.md`.
- Tests: `tests/test_mcp.py` drives a real `askrgarden-cli mcp` subprocess over its pipes.

## Open before it is done

- Connect a real client (Claude Desktop, Claude Code, an IDE agent) with the config in the product doc and build a
  tree end to end.
- Not implemented by design: resource subscriptions, progress, cancellation, logging notifications.
- `make_textures` needs PBRGenerator installed; it was not exercised against a real checkout in the tests.

## Acceptance

- A client lists the tools, creates a tree from a preset, edits it, sees the preview and exports a GLB that
  matches `askrgarden-cli export` byte for byte.
- Paths outside the allowed folders are refused.
