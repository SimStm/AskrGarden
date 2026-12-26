---
type: Concept
title: "Desktop programs and the release workflow"
description: "askrgarden and askrgarden-cli built with PyInstaller, window presence, single instance, the Windows installer and macOS disk image, and the manual GitHub Actions release that versions, builds, tags and publishes."
tags: [desktop-app, packaging, pyinstaller, installer, inno-setup, dmg, release, github-actions, versioning]
---

# Desktop programs and the release workflow

Same design as PBrokkR's (sibling repository), adapted to AskrGarden's Vite editor and data files.

## The two programs

| Program | Entry point | Console | What it does |
| --- | --- | --- | --- |
| `askrgarden` | `treegen/desktop.py` `gui_main` | no (windowed) | starts the local server and opens the editor window; stops when the window is closed |
| `askrgarden-cli` | `treegen/desktop.py` `cli_main` | yes | `treegen/cli.py` under the program name `askrgarden-cli` (new, validate, export, import, serve, mcp, engine-package, …) |

From source the same entry points run through `askrgarden.cmd` / `askrgarden.sh` (pythonw, no console on Windows)
and `askrgarden-cli.cmd` / `askrgarden-cli.sh`. `treegen.cmd` / `treegen.sh` (now aliases of `askrgarden-cli`) and `python -m treegen` stay as they
were; MCP set-ups and scripts that call them keep working. `--version` prints `AskrGarden <version>` under any name.

### Window lifecycle (`askrgarden`)

- **Single instance:** `server.running_instance(port)` asks `/api/settings` on the port (8770 by default); the
  answer carries `"name": "AskrGarden"`. If the editor answers, a new window opens on it and the second process
  exits. A port held by another program makes it serve on a free port (port 0).
- **App folder:** `desktop.app_root()` (the checkout, or the bundle's `_internal`) is passed as `root`, so the
  examples are found wherever the program is started from. `serve` without `--root` now uses the same folder.
- **Presence:** the editor posts `/api/heartbeat` at load and every 15 s, and `navigator.sendBeacon('/api/bye')` on
  `pagehide` (`web/src/App.tsx`). With `exit_when_closed` (`askrgarden`, or `serve --exit-when-closed`)
  `server.watch_presence` stops the server 10 s after a goodbye not followed by a heartbeat (a reload sends one at
  once), after 150 s without a heartbeat (background windows throttle timers), or 180 s after start when no page ever
  connected. A plain `serve` ignores presence.
- **No console:** a windowed program has `sys.stdout` = None; `desktop._quiet_streams` (called before argparse) sends
  stdout / stderr to `<config dir>/askrgarden.log` (`%APPDATA%\AskrGarden` on Windows), overwritten at each start.
- The window is Edge / Chrome in app mode (`server.open_editor`), else the default browser. No embedded webview.

### Frozen layout

`packaging/askrgarden.spec` builds both programs into one folder (`dist/askrgarden/`) sharing `_internal/`
(Python, numpy, and the data below, with the repository's layout). Every path the core resolves from its own file
(`Path(__file__).parent.parent`) lands in `_internal`, so nothing changed in the lookups:

| Data | Read by |
| --- | --- |
| `web/dist` | `server.WEB_DIST` (the editor; **built first**, `npm ci; npm run build` in `web/`) |
| `samples/` | the Examples (`State.examples`), `mcp_server.SAMPLES_DIR` |
| `engine/` | `engines.ENGINE_ROOT` (File > Install engine support, `engine-package`) |
| `treegen/layouts.json`, `treegen/schema/` | the dock layouts, the project schema |

Excluded: `bpy`, `tkinter`, `pytest`, Pillow and other heavy modules the core never imports. Icons:
`packaging/askrgarden.ico` (Windows) and `askrgarden.icns` (macOS), made by `scripts/make_brand_assets.py`. Nothing is
written in the program folder: the library and the settings live elsewhere. The folder is about 115 MB on Windows
(most of it the examples' textures, numpy and `wgpu`, which draws impostors with the graphics card).

Verified on Windows (2026-12-04): a broadleaf GLB + FBX export from the frozen `askrgarden-cli` is byte-identical to
the source run; the frozen server finds the examples in `_internal/samples`, serves the editor, and stops 15 s after
`/api/bye`; `engine-package --list` sees the three engines.

Local build (build-time dependency `requirements-build.txt`, PyInstaller 6.22.3; config and output in `.cache`):

```powershell
cd web; npm ci; npm run build; cd ..
$env:PYINSTALLER_CONFIG_DIR = "$PWD\.cache\pyinstaller"
.venv\Scripts\python -m PyInstaller --noconfirm --clean --distpath .cache\pyi-dist --workpath .cache\pyi-build packaging\askrgarden.spec
```

## Release workflow (`.github/workflows/release.yml`)

Manual only (`workflow_dispatch`, input `bump`: patch / minor / major). Nothing runs on push.

1. **version** (`scripts/release.py next`): no `v*` tag yet → the version already in `treegen/__init__.py`;
   otherwise the highest tag, compared numerically, bumped. Fails if the tag exists. (`v1.0.0` was tagged by hand
   before the workflow existed, so the first workflow run bumps from it.)
2. **build** on `windows-latest`, `ubuntu-latest`, `macos-latest` (arm64): `release.py apply <v>` writes the version
   into `treegen/__init__.py` (the About dialog, `--version`, exported files' `generator`, the MCP server info and the
   feedback `appVersion` all read it) and into the engine packages (`engine/unity/package.json` `version`, shown by
   the Unity Package Manager, and `engine/godot/addons/askrgarden/plugin.cfg`) before the build; the release job commits
   those files too (until 1.5.0 the Unity package stayed at 1.3.0 because only `__init__.py` was written); Node 24 builds `web/dist` and runs `npm test`; pytest
   (Windows and Linux, with `TREEGEN_SKIP_UI_SMOKE=1`: the browser smoke test runs on a developer machine before each
   commit); PyInstaller; smoke test (`--version` equals `AskrGarden <v>`, `new`, `validate`, a GLB + FBX `export`,
   `engine-package --list`); the installer (below), installed and checked on the runner; zip
   `askrgarden-<v>-<platform>.zip` holding the folder `askrgarden-<v>-<platform>/` plus the user README
   (`packaging/README.md`, copied as `README.md`) and the add-to-PATH script; all uploaded as a workflow artifact.
   The repository's README, CHANGELOG and licence are not shipped: the repository is private, so the download
   carries only how to use the program (owner's request, 2026-12-04).
3. **release**, only when every build passed: `release.py apply` again, commit `Release v<v>` to the branch the
   workflow ran on (when anything changed), annotated tag `v<v>`, push both, then `gh release create` with the
   installers, the zips, `SHA256SUMS.txt` and the CHANGELOG section of `<v>` as notes (`release.py notes`,
   without links to change bundles and without line breaks inside a paragraph).

`release.py apply` turns the `## [Unreleased]` notes into `## [<v>] - <date>` and leaves a fresh `Nothing yet.`; a
version that already has a section is left as it is; an empty Unreleased becomes "Maintenance release". The workflow
token needs `contents: write` (declared in the workflow). Sample projects keep the `generator` they were written with:
a release does not rewrite them.

## Installers

| System | File | Made by | What it does |
| --- | --- | --- | --- |
| Windows | `askrgarden-<v>-windows-x64-setup.exe` | Inno Setup 6 (`packaging/askrgarden.iss`, on the runner; installed with Chocolatey if the image lacks it) | installs the PyInstaller folder for the current user by default (`{autopf}`, no administrator; the first page offers all users), Start menu entry, optional desktop icon, uninstaller in Settings > Apps, English or Portuguese wizard. A fixed `AppId` makes a newer installer replace the old version; `_internal` is cleared first so two versions' libraries never mix. Trees, exports and settings live outside the program folder and are never touched |
| macOS | `askrgarden-<v>-macos-arm64.dmg` | `hdiutil` from `dist/AskrGarden.app` (the spec's `BUNDLE`, macOS only) | disk image with `AskrGarden.app` and an `Applications` link to drag it onto. `LSUIElement` keeps the app out of the Dock (it is a local server; the window is the browser's). Both programs are in `Contents/MacOS`; PyInstaller places the data under `Contents/Resources` with links from `Contents/Frameworks`, so `app_root()` lookups work unchanged |

The workflow checks each installer before release: Windows installs silently (`/VERYSILENT /CURRENTUSER`) into the
runner's temp folder, runs the installed `askrgarden-cli --version`, uninstalls and checks the folder is gone; macOS
mounts the `.dmg` and runs `--version`, `new` and a GLB `export` from the app inside it. Linux keeps the zip only.

## The file type and its picture in Explorer

The installer's `associate` task (ticked by default) ties `.askrgarden` to `askrgarden.exe "%1"` (`gui_main` takes a project
file; a second start opens it in the running editor) and registers `askrgarden_preview.dll`. The DLL
(`packaging/preview/`, C++, built by `build.cmd`) is an `IThumbnailProvider` on a stream: it reads the first megabyte,
takes `preview.view` and returns the PNG with its transparency. It reads no other file and draws nothing. Test:
`tests/test_preview_handler.py` calls it without registering it; the release workflow installs, checks and uninstalls.

## The command line on the PATH

| Download | How | Checked by the workflow |
| --- | --- | --- |
| Windows installer | task `addtopath` (ticked by default): `[Code]` in `askrgarden.iss` appends `{app}` to `HKCU\Environment\Path` (HKLM for an all-users install) as `REG_EXPAND_SZ`, once; unticking it on an upgrade or uninstalling removes it. `ChangesEnvironment=yes` tells running programs | silent install puts the folder on the user PATH; uninstall takes it out |
| Windows zip | `add-to-path.cmd` (`/remove`): reads and writes `HKCU\Environment\Path` raw (`DoNotExpandEnvironmentNames`), so `%VAR%` entries survive, then a dummy `SetEnvironmentVariable` broadcasts the change | add and remove on the runner |
| macOS disk image | `Add askrgarden-cli to PATH.command`, a copy of `add-to-path.sh`: finds `AskrGarden.app` in `/Applications` or `~/Applications` (never the mounted image) | from the mounted image, with a fake home: `zsh -l` then runs `askrgarden-cli --version` |
| macOS / Linux zip | `add-to-path.sh` (`--remove`): adds the script's own folder | add and remove with a fake home |

The shell script writes one line ending with the marker `# askrgarden-cli (added by AskrGarden)` to the start-up
files (macOS `~/.zprofile` + `~/.bash_profile` if present; Linux `~/.profile` + `~/.bashrc` / `~/.zshrc` if
present); running it again replaces the line, `--remove` deletes it. No symlink in `/usr/local/bin`: that needs an
administrator password on Apple Silicon Macs.

Tests: `tests/test_release.py` (bump, first-release rule, numeric tag order, CHANGELOG rewrite and notes; the
installer script, the spec and the workflow agree on names and the fixed `AppId`),
`tests/test_feedback.py` (presence, the two entry points, `serve --exit-when-closed`).

## Open points

Code signing (SmartScreen / Gatekeeper warnings), file association on macOS and Linux, a Linux
package, auto-update, and opening the Linux and macOS builds on a desktop are not done: roadmap item
`recheck-in-future/desktop-app`.
