---
type: Change
title: Forge app contract (manifest, call, registry) and the installed PBrokkR
description: AskrGarden finds PBrokkR as the installed program as well as a checkout, answers `askrgarden-cli manifest` and `call`, registers itself, and its engine packages carry the app version.
tags: [interop, cli, forge, pbrokkr, release, unity]
---

# Forge app contract and the installed PBrokkR

- Task: owner's hub thread `askrgarden-e-pbrokkr-adotar-o-contrato-de-apps-do-forge-acei` (2026-12-20), plus the
  owner's report that the Unity package still showed 1.3.0 under AskrGarden 1.5.0.
- Repositories: TreeGenerator (this one) and PBRGenerator (PBrokkR), same bundle name in both.
- Contract source: the Forge app boilerplate 0.2.0 (`forgeapp/interop.py`, `knowledge/product/interop.md`).

## What changed

- `treegen/interop.py`: registry entry (`register_self`), manifest, recognising a program folder or a checkout,
  discovery in the boilerplate's order, calling another app's contract. Standard library only.
- `treegen/pbrgen.py`: PBrokkR is found as the **installed program** (`pbrokkr-cli[.exe]`, program folder, `.app`) as
  well as a checkout, through the setting, `TREEGEN_PBRGEN`, the registry, the PATH, the install folders and the
  siblings. `status()` adds `kind` and the new `source` values; presets are read from the program's data folder too.
  A folder that holds another Forge app is refused. Messages name PBrokkR.
- `askrgarden-cli manifest` / `call <feature> --args JSON|@file` (`treegen/cli.py`, `mcp_server.feature_manifest` /
  `call_feature`): the features are the MCP tools; `call` is not confined to the workspace (`Workspace(unrestricted)`).
- Every CLI run and every editor start writes `<registry>/askrgarden.json`.
- Preferences and dialog texts (pt, en), MCP tool descriptions, CLI help, generated CLI and MCP reference pages,
  `docs/site/building/texture-packs.md` and `docs/site/mcp/index.md` (en + pt-BR).
- Release: `scripts/release.py apply` also writes the version into `engine/unity/package.json` and the Godot
  `plugin.cfg`, and the workflow commits them; both set to 1.5.0 now (they were 1.3.0 and 1.0.0).

## Why

The owner has only the installed programs on some machines. AskrGarden 1.5.0 refused `%LOCALAPPDATA%/Programs/PBrokkR`
(it wanted `pbrgen/__main__.py` and a `.venv`), so **Make with PBrokkR…** did not work without a checkout. The Unity
Package Manager showed `com.askrgarden.unity` 1.3.0 because only `treegen/__init__.py` followed the release version.

## Checks

- `tests/test_pbrgen.py`: program folder, `pbrokkr-cli` and the window program accepted; found by the install folder,
  the PATH and the registry (an entry whose program is gone is skipped); another app in the setting is an error.
- `tests/test_interop.py`: manifest = MCP tools, `call` results and errors, the registry entry written once, this
  checkout recognised, probed and called through the contract.
- `tests/test_release.py`: the engine packages carry `__version__`; `apply` rewrites them; the workflow commits them.
- Full suite: 535 passed, 1 skipped before the last additions; the touched suites pass after them.
- By hand, 2026-12-20: `askrgarden-cli make-textures ... --pbrgen %LOCALAPPDATA%/Programs/PBrokkR` with the installed
  PBrokkR 1.0.2 (no checkout involved) made and imported a bark set; `pbrgen_status` with no setting found the
  installed program through the PATH.
