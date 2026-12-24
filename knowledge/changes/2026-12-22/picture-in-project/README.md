---
type: Change
title: The picture lives in the project
description: Saved trees carry their thumbnail as base64 inside the JSON; examples and templates ship theirs, so the gallery and opening a project no longer wait for drawings.
tags: [file-format, gallery, thumbnail, server]
---

# The picture lives in the project

- Task: owner's request (2026-12-22), after YmirLand's `thumbnails-explorer`.

## What changed

- `preview` in `.treegen.json` (rules in [`file-format.md`](../../../product/file-format.md)). `project.picture`, `set_picture`,
  `content_key`. `schema_version` stays 1: older versions ignore it.
- The server adds it after a save, in the background. A picture that arrives after a newer save is thrown away.
- `<library>/thumbnails/` and `<name>.treegen.png` are no longer written. Old ones move into the project when needed.
- `scripts/sample_pictures.py` draws the pictures of the 50 examples and of every preset (`samples/pictures/`, 1.2 MB);
  `make_samples.py` and `make_library.py` run it. A test fails when one is out of date.
- Fixed: the **Templates** tab asked for dozens of drawings at once and held the browser's six connections, so opening a
  project waited in line.

## Checks

- `tests/test_server.py`, `tests/test_species.py`: pass.
- Request of the opened project, busy machine: 7.1 s of waiting before, 5 ms now.
- UI smoke: every section passes, but only in two parts, the second with longer waits (the machine was at 100 %).

## Not done

- **Finder.** Explorer is in [`askrgarden-extension`](../askrgarden-extension/README.md).
- Files made by the CLI or MCP get their picture when the gallery first shows them.
