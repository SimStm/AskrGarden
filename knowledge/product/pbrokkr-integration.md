---
type: Concept
title: PBrokkR integration (make textures from the editor)
description: How treegen finds PBrokkR (the installed program or the PBRGenerator checkout), runs it as a child process, binds the result to a pbr_material, the server routes and the limits.
tags: [product, textures, pbrgen, pbrokkr, server, editor]
---

# PBrokkR integration

PBrokkR is the product name of the sibling repository **PBRGenerator** (CLI and Python package still `pbrgen`). It
makes tileable PBR sets from a photo, a height map or a normal map. AskrGarden calls it so a bark, leaf or ground set
can be made without leaving the editor. Code: `treegen/pbrgen.py` (the run), `treegen/server.py` (routes),
`web/src/components/PbrgenDialog.tsx` (dialog). Tests: `tests/test_pbrgen.py` (a fake CLI; no real PBrokkR needed).

## No code is shared

treegen never imports PBrokkR. It runs PBrokkR's command line as a child process, in either form PBrokkR comes in
(the Forge app contract, `forge-apps.md`):

- the **installed program**: `pbrokkr-cli[.exe]` in the program folder (`%LOCALAPPDATA%/Programs/PBrokkR`,
  `/Applications/PBrokkR.app/Contents/MacOS`);
- a **checkout**: its own interpreter, `<checkout>/.venv/Scripts/python.exe -m pbrgen ...` (`.venv/bin/python` on
  macOS and Linux), with the checkout on `PYTHONPATH`.

The run uses a scratch folder as working directory, stdin closed, stdout and stderr merged into one log
(`interop.child_env`: UTF-8, no `PYTHONHOME`, and a frozen AskrGarden never hands its own `PYTHONPATH` to the child).
Nothing is installed and PBrokkR's files are never edited (`knowledge/rules/local-environment.md`).

## Finding PBrokkR

First hit wins; an explicit path that is wrong is reported as an error and never silently replaced by the next one.

1. The **saved setting** `pbrgen` (key of the editor's `settings.json`, next to `library`): the dialog's "PBrokkR
   folder" and Preferences > Files > "PBrokkR location". Empty means auto-detect.
2. The environment variable **`TREEGEN_PBRGEN`**.
3. The **Forge apps registry**: `<registry>/pbrokkr.json` (`%APPDATA%/SIMSDEV Forge/apps`), written by every
   PBrokkR 1.1.1+ run; skipped when the program it names is gone.
4. `pbrokkr-cli` on the **PATH** (PBrokkR's installer adds it by default).
5. The usual **install folders**: `%LOCALAPPDATA%/Programs/PBrokkR`, `%ProgramFiles%/PBrokkR`,
   `%ProgramFiles(x86)%/PBrokkR`, `/Applications/PBrokkR.app`, `~/Applications/PBrokkR.app`, `~/.local/share/pbrokkr`,
   `/opt/pbrokkr`.
6. A **sibling** folder of this repository: `../PBrokkR`, `../pbrokkr`, `../PBRGenerator`, `../pbr-generator` (source
   runs only).

Steps 3-6 are `interop.search("pbrokkr")`, the same order as the Forge app boilerplate. The value of 1 or 2 may be the
**program folder** (with `pbrokkr-cli[.exe]`, or a `.app`), `pbrokkr-cli` itself, the window program, the **checkout
folder** or one of its launchers (`pbrgen.cmd` / `pbrgen.sh`) (`interop.recognise`). A checkout is valid when it has
`pbrgen/__main__.py` and a `.venv`; a folder that holds another Forge app (AskrGarden) is refused. The status also
runs `--version` (cached per program and its modification time) to confirm PBrokkR answers. `status()` reports `kind`
(`installed` or `source`) and `source` (`setting`, `env`, `registry`, `path`, `installed`, `sibling`).

## Run

`pbrgen generate IMAGE --kind <photo|height|normal> -o <scratch> -p <preset> --set output_prefix=<name> --set k=v
--pack <bark|leaf|ground|generic>` in a temporary folder. The `.pbrpack` it writes is imported with
`treegen.texpack.import_pack` into `<project folder>/textures/<name>/`, exactly like an imported pack (see
`textures-and-materials.md`, "Texture pack"). A PBrokkR that predates `--pack` is detected and its manifest is packed
by treegen instead. For a photo that does not tile, the texture kind implies `seam_mode=periodic` (bark, ground);
the user can change it. Options treegen passes: `resize`, `seam_mode`, `tile_size_m`, `normal_strength`; their
choices, ranges and bilingual help are read from PBrokkR itself (`params --json`), never written in treegen.
Presets are the `presets/*.json` of the checkout, or of the program's data folder (`_internal/presets` in a
PyInstaller folder, `Contents/Resources/presets` and similar in a macOS bundle). Checked with the installed PBrokkR
1.0.2 on 2026-12-20 (`--pack`, `params --json`, presets): a bark set made from the program folder alone.

## Routes

| Route | Meaning |
| --- | --- |
| `GET /api/pbrgen` | `{found, path, source (setting, env, registry, path, installed, sibling), kind (installed, source), version, command, error, env, kinds, input_kinds, kind_defaults, busy, job}`; `job` = `{name, elapsed, tail}` of the run in progress (the editor polls it once a second for its progress text) |
| `GET /api/pbrgen/options` | `{options: [{key, type, default, choices, range, help_en, help_pt, tip_en, tip_pt}], presets}`; empty lists when PBrokkR is missing |
| `POST /api/pbrgen/run` | body `{project, source, kind, input_kind, name, preset, options}`; `source` is an image path relative to the project folder (or absolute). The request stays open until PBrokkR finishes. Answers what `/api/texpack` answers (`manifest`, `params`, `files`, `folder`, `notes`...) plus `log`, `seconds`, `pbrgen {version, path}`. Errors: 400 bad input, 404 PBrokkR not found, 409 another run in progress, 502 PBrokkR failed (`{error, log}`) |
| `POST /api/settings` `{pbrgen}` | saves the location (`""` = auto-detect); `GET /api/settings` answers `pbrgen` and `pbrgen_status` |
| `POST /api/upload?kind=photo` | stores the source image in `<project folder>/textures/source/` (`<root>/uploads/textures/source/` without a project); `.png .jpg .jpeg .tif .tiff .bmp .webp .tga` |

## Editor

Under a PBR material's manifest field, next to **Import texture pack…**, the button **Make with PBrokkR…**
(`data-path="make-pbrokkr"`) opens the dialog (`data-dialog="pbrgen"`): choose an image (the photo is uploaded when
you press Make), what it is (photo, height, normal), the texture kind, the set name, an optional preset and the
options PBrokkR reports. While it runs the dialog shows the elapsed time and the last lines PBrokkR printed; on
failure the message and the log tail stay in the dialog (`data-pbrgen="error"`). On success the manifest and the
material params are set in **one** undoable edit, like a texture pack, and a toast lists what was set. When PBrokkR is
not found the dialog (`data-pbrgen="missing"`) says why and offers the folder picker and "Detect by itself"; it names
the `TREEGEN_PBRGEN` variable. The editor never builds geometry and never calls PBrokkR: only the server does.

## Limits

- The input is an **image**, not a text prompt: PBrokkR derives the maps from a photo, height or normal map.
- One run at a time per server (409 otherwise). No cancel button: closing is blocked while it runs. Timeout 300 s,
  after which the process tree is killed and the log so far is returned.
- The request is synchronous: a browser or proxy with a short timeout would cut a long run (the local server has none).
- Only the four options above are exposed; everything else uses the PBrokkR preset or its defaults.
- The log answered is the last 24,000 characters.
