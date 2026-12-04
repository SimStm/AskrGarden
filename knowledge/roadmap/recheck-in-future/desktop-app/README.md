---
type: Reference
title: desktop-app
description: askrgarden and askrgarden-cli built with PyInstaller and released by a manual GitHub Actions workflow; delivered as a Windows installer, a macOS .dmg and zips, with signing, file association and non-Windows desktop checks left.
tags: [roadmap, recheck-in-future, desktop, packaging, release]
---

# desktop-app

**Status:** recheck-in-future · **Priority:** — · **Created:** 2026-12-03 · **Updated:** 2026-12-04 · **Depends on:** web-editor · **Origin:** Owner's future list / research, 2026-12-03; packaging route chosen by the owner on 2026-12-04 (PyInstaller, three systems; Tauri dropped because of its build weight)

## Delivered (2026-12-04)

Product doc: `knowledge/product/desktop-release.md`. Change bundle:
`knowledge/changes/2026-12-04/desktop-release-and-feedback/`. The same design as PBrokkR's, asked for by the owner.

- Two programs in one PyInstaller one-folder build (`packaging/askrgarden.spec`): `askrgarden` (windowed: server +
  editor window, single instance, stops when the window closes) and `askrgarden-cli` (the CLI under its release
  name). From a checkout the CLI is `askrgarden-cli.cmd` / `.sh` (`treegen.cmd` / `.sh` stay as old aliases).
- Decisions on the open questions below: keep the Edge / Chrome app-mode window (no pywebview); publish on GitHub
  Releases as zips, plus installers for Windows (Inno Setup) and macOS (`.dmg` of an `.app`), asked for by the
  owner on 2026-12-04; no auto-update and no code signing yet; PyInstaller accepted as a build-time
  dependency (`requirements-build.txt`). The proposal's step 1 (a resource-lookup helper) was not needed: the bundle
  keeps the repository's layout, so every existing lookup works unchanged.
- `.github/workflows/release.yml`: manual run with patch / minor / major; builds the editor with Node, writes the
  version into the app before the build; builds and smoke-tests on Windows, Linux and macOS; tags and releases only
  when all pass.
- Acceptance checked on Windows: a frozen GLB + FBX export is byte-identical to the source run; the frozen server
  lists the examples and stops 15 s after the window's goodbye; the package holds no `bpy`, tests or
  `node_modules` (92 MB).

## Leftovers

- The windowed `askrgarden` was not double-clicked on a machine without Python (the CI smoke test runs
  `askrgarden-cli`).
- Linux and macOS builds are only smoke-tested in CI, never opened on a desktop; the Windows installer and the
  macOS `.app` are checked by the workflow only (silent install, `--version`, export).
- Unsigned programs: SmartScreen and Gatekeeper warn on first start. A certificate is an owner decision.
- `.treegenz` file association, a Linux package, and an update check. (The PATH entry was delivered in 1.1.1:
  installer task plus `add-to-path` scripts; `knowledge/product/desktop-release.md`.)

The proposal below is kept as written.

## Goal

Someone with no Python and no Node installs AskrGarden on Windows, macOS or Linux and gets two things: the editor
as a program with its own icon and window, and the `askrgarden-cli` command for the terminal.

## What exists today

- The editor is a static build (`web/dist`) served by the Python server (`treegen/server.py`), which already
  behaves like a desktop app inside the browser (`knowledge/changes/2026-12-03/desktop-editor-ux/`).
- `askrgarden-cli serve --app` opens it in a chromeless Edge / Chrome window (`treegen/server.py`, the browser lookup and
  `--app=<url>` launch); with no Edge or Chrome it falls back to the default browser.
- Launchers `askrgarden-cli.cmd` / `askrgarden-cli.sh` need a `.venv` in the repository.
- The whole runtime is Python + numpy; everything else is the standard library. `bpy` (Blender) is an optional
  route for FBX, imported only when asked for, and must stay out of the package.
- Files the program finds by its own location, which a packaged build must still find:
  `WEB_DIST` in `treegen/server.py` (`<repo>/web/dist`), `treegen/layouts.json`, `treegen/schema/`, and the app
  folder with `samples/` (the read-only Examples).
- User files already live outside the program: `<Documents>/AskrGarden` (`knowledge/product/web-editor.md`,
  "Files and folders").

No packaging exists: no spec file, no installer, no build workflow.

## Proposal

**One package, two programs.** PyInstaller in *folder* mode (`onedir`), with one spec file that builds two
executables into the same folder, so they share one copy of Python and numpy:

| Program | Kind | Does |
| --- | --- | --- |
| `AskrGarden` | windowed (no console) | starts the server on a free local port and opens the editor (`serve --app`); quits the server when the window closes |
| `treegen` | console | today's CLI, unchanged (`new`, `validate`, `export`, `import`, `serve`, …) |

Why two programs and not one: on Windows a windowed program has no console, so one executable cannot be both a
double-click app without a black window and a command that prints to the terminal. Why one package and not two
downloads: both need the same 30 to 60 MB of Python and numpy (estimate, not measured), and shipping it twice
doubles the download and lets the versions drift.

Why folder mode and not a single self-extracting file (`onefile`): the single file unpacks itself into the
system's temporary folder on every start, which is slower and writes to the system drive each time. The installer
hides the folder from the user anyway.

Steps:

1. **Resource lookup.** One helper that answers "where are my bundled files" both from a checkout and from a
   PyInstaller build (`sys._MEIPASS` / the executable's folder), used by `WEB_DIST`, `layouts.json`, the schemas
   and the examples folder. The examples ship read-only inside the package.
2. **App entry point** (`treegen/app.py`): free port, server thread, open the window, clean exit. With no Edge or
   Chrome it opens the default browser and stays alive in the background (a later step can swap the window for
   `pywebview`, which needs the owner's yes as a new dependency).
3. **Spec file** (`packaging/askrgarden.spec`): the two executables, `web/dist` and the data files, the icon from
   `docs/brand/`, `bpy` and test modules excluded.
4. **One build per system.** PyInstaller cannot build for another system, so each one is built on itself: a
   GitHub Actions workflow with a Windows, a macOS and a Linux runner that builds `web/dist`, runs the tests,
   runs PyInstaller and uploads the result. Local builds stay possible with a script per system.
5. **Installers** (PyInstaller only makes the program folder; installing is a separate tool):
   - Windows: an installer (Inno Setup or similar; installing that tool needs the owner's yes) with Start menu
     entry, `.treegen.json` / `.treegenz` association and a ticked-by-default **Add `treegen` to PATH** option.
     Also a plain zip for people who do not want an installer.
   - macOS: `AskrGarden.app` in a `.dmg`; the CLI lives inside the bundle, with a menu command or a documented
     one-line symlink to put `treegen` on the PATH.
   - Linux: a `.tar.gz` (and an AppImage if it proves simple), a `.desktop` file, and a symlink into
     `~/.local/bin` for the CLI.
6. **Version and updates.** The version shown in the app comes from `treegen.__version__`; the first version only
   says when a newer release exists (no self-update).

PATH note: PyInstaller never touches the PATH. Putting `treegen` on it is the installer's job (Windows), or a
symlink (macOS, Linux); the zip / tar builds leave it to the user.

## Open questions

- **Code signing.** Unsigned builds work but warn: Windows SmartScreen on first run, and macOS refuses to open an
  unsigned, un-notarized app without a manual override. Signing needs paid certificates (an Apple Developer
  account for macOS; a code-signing certificate for Windows). Buy them, or ship unsigned with instructions first?
- macOS: build for Apple Silicon only, or also Intel (two builds or one universal build)?
- Linux: which form is wanted first (tar.gz, AppImage, .deb)? The window depends on Chrome / Chromium being
  installed; else the default browser opens.
- Should the app window move to `pywebview` (own window, native dialogs, no dependency on an installed browser)?
  It is a new Python dependency outside the core.
- Where do releases live: GitHub Releases of this repository?
- File association: double-clicking a `.treegen.json` opens it in the app. `.json` is a shared extension, so the
  association may have to be `.treegenz` only.

## Draft acceptance

- On a clean Windows, macOS and Linux machine (no Python, no Node), the package installs and `AskrGarden` opens
  the editor with the examples listed, builds the broadleaf sample and exports a GLB.
- From a new terminal on the same machines, `askrgarden-cli export <sample> -f glb -o <dir>` writes the same bytes as the
  editor export (the existing smoke-test check), using the installed program.
- Closing the window leaves no server process behind.
- The package does not contain `bpy`, the tests or `node_modules`; its size is recorded in the change bundle.
- The three packages come out of one workflow run from a tagged commit.
