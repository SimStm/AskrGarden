---
type: Change
title: Project files end in .askrgarden
description: New extension for project files, old ones still open; on Windows a double click opens the tree and Explorer shows its picture.
tags: [file-format, desktop, installer, explorer]
---

# Project files end in `.askrgarden`

- Task: owner's decision (2026-12-22), to match YmirLand's `.ymirland`.

## What changed

- `project.EXT`, `OLD_EXT`, `is_project_file`, `stem` (`web/src/projectFile.ts` in the editor). New files, imports, examples and
  the 50 samples use `.askrgarden`. `.treegen.json` opens and saves in place. Rules:
  [`file-format.md`](../../../product/file-format.md).
- Bundles keep `project.treegen.json` inside, so earlier versions open them.
- `askrgarden <file>` opens a project, also in an editor that is already running.
- `packaging/preview/`: Explorer thumbnail handler, after YmirLand's. Ours keeps the transparency of the picture.
  Registered by the installer's `associate` task ([`desktop-release.md`](../../../product/desktop-release.md)).

## Checks

- Tests of files, server, MCP, species, export and pickers pass. `test_preview_handler.py` calls the built DLL directly.
- The installer itself was not built here; the release workflow installs it, checks the registry and uninstalls it.

## Not done

- Finder preview (macOS) and file association on macOS and Linux.
