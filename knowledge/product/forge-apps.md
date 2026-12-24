---
type: Concept
title: Working with the other Forge apps
description: The Forge app contract AskrGarden answers (manifest, call), the registry entry it writes, and how it finds PBrokkR installed or from source.
tags: [product, interop, cli, forge, pbrokkr]
---

# Working with the other Forge apps

Code: `treegen/interop.py` (the twin of PBrokkR's `pbrgen/interop.py`, both adapted from the Forge app boilerplate's
`forgeapp/interop.py`, contract version 1). Tests: `tests/test_interop.py`, `tests/test_pbrgen.py`. User docs:
`docs/site/mcp/index.md` (`manifest` and `call`) and `docs/site/building/texture-packs.md` (finding PBrokkR).

## The contract

| Command | Answer (JSON on stdout, UTF-8) |
| --- | --- |
| `askrgarden-cli manifest` | `{format: "forge-app-manifest", version: 1, slug: "askrgarden", name, app_version, kind, root, features: [{name, command, group, title{en,pt}, summary{en,pt}, input_schema, read_only}]}` |
| `askrgarden-cli call <feature> --args JSON` | the feature's result (`structuredContent` of the tool), exit 0; `{"error", "status"}` and exit 1 on failure. `--args @file.json` reads a file |
| `askrgarden-cli --version` | `AskrGarden <version>` |

The features **are the MCP tools** (`mcp_server.TOOLS`): `call_feature` goes through `Server._tools_call`, so the
schema checks and results are the MCP server's. Images (`render_preview`) come back as `images: [{mimeType, data}]`.
`call` builds an **unrestricted** `Workspace` (`--root`, `--library` like `mcp`): any path of this computer, like the
other CLI commands; the MCP server stays confined.

## Registry

Every CLI command (`cli.main`) and every editor start (`server.make_server`, the window included) calls
`interop.register_self(library)`, which writes `<registry>/askrgarden.json` only when something changed:
`{format: "forge-app-registration", version: 1, slug, name, app_version, kind, root, cli, gui, contract: true, home,
updated}`. `<registry>` is `%APPDATA%/SIMSDEV Forge/apps`, `~/Library/Application Support/SIMSDEV Forge/apps` or
`$XDG_CONFIG_HOME/simsdev-forge/apps`; `FORGE_APPS_DIR` overrides it (`tests/conftest.py` points it at a temp folder)
and `FORGE_APPS_REGISTER=0` turns writing off. A checkout registers `cli: [<.venv python>, -m, treegen]`, the frozen
programs `askrgarden-cli[.exe]` beside `sys.executable`.

## Finding another app

`interop.locate(slug, linked, env_var)` and `interop.search(slug)`: the user's choice (wrong = an error, never a
silent fallback), then registry → `<slug>-cli` on PATH → install folders → sibling checkouts. `interop.recognise(path)`
accepts a program folder, `<slug>-cli` itself, a launcher or a source folder (package with `__main__.py` + `.venv`;
the slug comes from `KNOWN_APPS` by package, else from a `*-cli.cmd|.sh` launcher). PBrokkR is the one AskrGarden uses
today: `pbrokkr-integration.md`. `interop.call(app, feature, args)` runs another app's contract and is ready for the
day AskrGarden needs more than PBrokkR's `generate`.

## In the editor

Preferences > **Forge apps** lists what `interop.locate` finds for every slug of `KNOWN_APPS` plus the ones the user linked
(`GET /api/apps`, `probe=1` also runs each `manifest` for its version). **Link** takes a program or a source folder and
stores it in `settings.json`; unlinking goes back to finding it. A wrong choice is shown as a problem, not hidden.

## Keeping the twins in step

`treegen/interop.py` and PBrokkR's `pbrgen/interop.py` differ only in the docstring and the `APP_*` constants. A change
to the registry format or to the discovery order goes to both, and to the boilerplate
(`knowledge/rules/interop.md` there).
