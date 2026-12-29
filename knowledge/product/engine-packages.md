---
type: Concept
title: Engine support packages
description: How the engine/ folders (Unity package, Godot addon, Unreal scripts) are installed into a project, a folder or a zip from the editor, the CLI and the MCP server.
tags: [product, engines, unity, godot, unreal, export]
---

# Engine support packages

The repository ships what an engine needs to set exported trees up (shaders, wind, importer) under `engine/`:

| Engine | Source (under `engine/`) | Installs as | A project is recognised by |
| --- | --- | --- | --- |
| `unity` | `unity/` (UPM package `br.dev.sims.askrgarden.forest`, `.meta` files included) | `<project>/Packages/br.dev.sims.askrgarden.forest` | `Assets/` plus `Packages/` or `ProjectSettings/` |
| `godot` | `godot/addons/askrgarden/` | `<project>/addons/askrgarden` | `project.godot` |
| `unreal` | `unreal/` (HLSL includes, Python scripts, README) | `<project>/Plugins/AskrGarden` | a `*.uproject` file |

`treegen/engines.py` (stdlib only) installs one. `ENGINE_ROOT` (one constant, like `server.WEB_DIST`) is the only place
that knows where `engine/` is, so a packaged desktop build can redirect it.

## Modes

- **project**: the destination is a recognised project; the package goes where that engine looks for it.
- **folder**: any other folder; the package folder (`br.dev.sims.askrgarden.forest`, `askrgarden`, `AskrGarden`) is copied inside it.
- **zip** (`zip=true`): `AskrGarden-<Engine>-<version>.zip` (`treegen.__version__`) inside the destination folder, or
  at the destination itself when it is a path ending in `.zip` whose folder exists. Entries are rooted at the install
  folder name (unzip into `Packages/`, `addons/`...), sorted, with fixed timestamps: same sources, same bytes.

The result is `{engine, mode, path, files, detected_project, hint}`; `hint` is a short English next step (Unity: it
imports the package the next time the project gets focus, and exported trees are then set up by themselves).

## Rules

- A reinstall replaces the old one cleanly: files no longer in the source are removed and emptied folders pruned.
  Nothing outside the package's own target folder is touched; a target that is a link or a file is refused.
- Refused: a destination inside the source folder (or a target overlapping it), a missing destination folder, an
  unknown engine, and a missing source folder ("engine support is not present in this build"). `overwrite=false`
  (API and MCP only) refuses when the target already exists.
- `__pycache__`, `*.pyc`, `.DS_Store` and `Thumbs.db` are never copied.

## Front ends

- CLI: `askrgarden-cli engine-package <unity|godot|unreal> <dest> [--zip]`; `askrgarden-cli engine-package --list` prints each
  engine and whether its source is present.
- Server: `GET /api/engines` (`available`, `reason`, install path, how projects are recognised) and
  `POST /api/engine-package` `{engine, dest, zip}`; `dest` is a full path of this computer (the server is local).
- Editor: File > Install engine support… (`EngineDialog.tsx`): engine cards (missing ones disabled), folder picker,
  "Save as a zip file instead", then the result with where it went, whether a project was detected and the next step.
- MCP: tool `install_engine_package` (`engine`, `dest`, `zip`, `overwrite`); `dest` must be inside the allowed folders
  (`mcp-server.md`).
