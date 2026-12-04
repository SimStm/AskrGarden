---
type: change
title: Desktop programs, manual GitHub Actions release and in-app feedback
description: askrgarden and askrgarden-cli built with PyInstaller, Windows and macOS installers, a hand-started release workflow for Windows, Linux and macOS, and Help > Leave your feedback relayed to the author's API - the same set as PBrokkR's.
tags: [desktop-app, packaging, pyinstaller, installer, release, github-actions, feedback, privacy]
---

# Desktop programs, release workflow and feedback

- **Date:** 2026-12-04
- **Task:** owner request, made in the PBrokkR session and handed over (hub thread
  `criar-o-treegenerator-gerador-de-arvores-por-nodes`): "do the same (feedback feature and desktop app with deploy
  by GitHub Actions) for AskrGarden", following PBrokkR's behaviour. No issue id.
- **Repositories:** TreeGenerator (this set). PBRGenerator has the bundle of the same name (commits `b103df2`,
  `2afd18b`), which this set mirrors; nothing here edits it.
- **Roadmap:** `desktop-app` moved from `pending` to `recheck-in-future` (delivered as installers and zips; signing,
  file association and non-Windows desktop checks left).
- **Follow-up (same day):** the owner asked for Windows and macOS installers, not only zips. The first release run
  (47348039329) was cancelled before it published anything, so the first workflow release carries them.

## What changed

| Area | Files |
| --- | --- |
| Feedback relay | `treegen/feedback.py`; `POST /api/feedback` in `treegen/server.py` |
| Feedback dialog | `web/src/components/FeedbackDialog.tsx`, strings in `web/src/i18n.ts`, Help menu entry and command `feedback` in `web/src/App.tsx`, styles; About says "offline except for feedback" |
| Presence | `server.Presence`, `watch_presence`, `running_instance`; `POST /api/heartbeat`, `/api/bye`; the editor beats every 15 s and says goodbye on `pagehide`; `serve --exit-when-closed`; `/api/settings` reports `name` and `version` |
| Programs | `treegen/desktop.py` (`gui_main`, `cli_main`, `app_root`), launchers `askrgarden.cmd/.sh`, `askrgarden-cli.cmd/.sh`; `cli.main(prog=...)`; `--version` prints `AskrGarden <v>`; `serve` without `--root` uses the folder AskrGarden runs from |
| Packaging | `packaging/askrgarden.spec`, entry scripts, icons (`.ico`, `.icns`, from `scripts/make_brand_assets.py`), `requirements-build.txt` (PyInstaller 6.22.3) |
| Installers | `packaging/askrgarden.iss` (Inno Setup: Windows setup `.exe`); `BUNDLE` in the spec (macOS `AskrGarden.app`), packed as a `.dmg` by `hdiutil` in the workflow |
| Release | `.github/workflows/release.yml`, `scripts/release.py`; CHANGELOG has an `Unreleased` section again |
| Tests | `tests/test_feedback.py` (relay, errors, route, presence, the two entry points), `tests/test_release.py`, UI smoke step 8d (feedback to a fake API in Node), `TREEGEN_SKIP_UI_SMOKE` for the workflow |
| Docs | `knowledge/product/feedback.md`, `desktop-release.md`, `web-editor.md` routes; README (Download, Feedback, Building and releasing); docs site: Desktop programs, install, editor tour, limitations, CLI reference, both languages; AGENTS.md state and commands |

## Decisions

- **Same design as PBrokkR** (the owner asked for the same behaviour): two programs in one PyInstaller folder,
  Edge / Chrome app window, presence-based exit, a hand-started workflow, zips on GitHub Releases, no installer or
  signing yet. Program names follow PBrokkR's pattern: `askrgarden` and `askrgarden-cli`; `treegen` stays the
  name from a checkout, so MCP configs and scripts keep working.
- **No resource-lookup helper.** The roadmap proposal planned one; the bundle keeps the repository's layout
  (`web/dist`, `samples`, `engine`, `treegen/layouts.json`, `treegen/schema`) under `_internal`, so every
  `Path(__file__).parent.parent` lookup works unchanged.
- **The editor is built in the workflow** (Node 24, `npm ci`, `npm run build`, `npm test`) before PyInstaller; the
  spec refuses to build without `web/dist`.
- **The browser smoke test is skipped in the workflow** (`TREEGEN_SKIP_UI_SMOKE=1`): it runs on the developer
  machine before each commit; on a runner it would add a way to fail without testing anything platform-specific.
- **Feedback origin `askrgarden`:** checked against the real API with an invalid rating (the API refused the rating,
  not the origin, and stored nothing; an unknown origin is refused as "origin inválido").
- **Installers:** Inno Setup (free, a build tool on the runner only, nothing bundled) for Windows, installing per
  user without administrator rights by default, with a fixed `AppId` for upgrades; a `.dmg` with `AskrGarden.app`
  for macOS, kept out of the Dock (`LSUIElement`) because the window is the browser's. Zips stay for people who do
  not want to install, and Linux gets the zip only. No PATH entry or file association yet: they need uninstall
  logic that could not be tried locally (Inno Setup is not installed on this machine).
- **Tests survive a version bump.** The workflow writes the new version before the tests, and the samples keep the
  `generator` they were written with, so the library check, the example-save test and the UI smoke "reopen" check
  now leave the `"generator"` stamp out of their comparisons (found by the second release run, 47350206837). The
  workflow also creates `.cache/` for pytest's temp folder, and uses Node 24, which runs the editor's TypeScript
  tests directly (Node 22 could not; first run 47349836735).
- **Versioning:** `v1.0.0` was tagged by hand before the workflow existed, so the first workflow run bumps from it.

## Checks

- `python -m pytest -q tests`: 351 passed (with the UI smoke); also all passing with the version set to 1.1.0.
- `web`: `npx tsc --noEmit`, `npm run build`, `npm test`; UI smoke 41 checks.
- Local PyInstaller build on Windows (`.cache/pyi-dist`, 92 MB): `askrgarden-cli --version` = `AskrGarden 1.0.0`; a
  broadleaf GLB + FBX export from the frozen CLI is byte-identical to the source run; the frozen server finds the
  examples in `_internal/samples`, serves the editor, reports `name` and `version`, and stops 15 s after
  `/api/bye`; `engine-package --list` sees Unity, Godot and Unreal.
- Docs site: locale check (39 pages, same structure) and build.

## Results

- Commits on `main`: `f163935` (programs, workflow, feedback), `a8e98fc` (installers), `3ff7d25` (Node 24),
  `e01edd6` (tests survive the version bump); the workflow added `8826deb` "Release v1.1.0" and the tag `v1.1.0`.
- Release run 47352274485: all three builds and the publish job passed. https://github.com/SimStm/TreeGenerator/releases/tag/v1.1.0
  holds `askrgarden-1.1.0-windows-x64-setup.exe` (52 MB), `askrgarden-1.1.0-macos-arm64.dmg` (59 MB), the Windows
  (61 MB), Linux (82 MB) and macOS (55 MB) zips and `SHA256SUMS.txt`.
- On the runners: the Windows installer installed silently, `askrgarden-cli --version` printed `AskrGarden 1.1.0`,
  and it uninstalled cleanly; the app inside the mounted `.dmg` printed `AskrGarden 1.1.0` and exported a GLB.
- Runs 47348039329 (cancelled for the installers), 47349836735 (Node 22) and 47350206837 (version-bump tests)
  stopped before publishing anything.

## Open

- The windowed `askrgarden` was not double-clicked on a machine without Python; the Linux and macOS builds are only
  smoke-tested by the workflow.
- Unsigned programs (SmartScreen, Gatekeeper), no update check, no file association or PATH entry, no Linux
  package. The installers were built and checked only in the workflow, not run by hand on a desktop.
