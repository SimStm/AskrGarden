# AGENTS.md — AskrGarden (treegen)

Agent-facing guide for this repository. Read it whole before changing anything. `CLAUDE.md` only imports this file
(`@AGENTS.md`), so edits go here.

**AskrGarden** (formerly TreeGenerator; slogan "Plant a graph. Grow a tree.") is **a node-based tree generator for
game engines and render.** The product name is AskrGarden and the command line is `askrgarden-cli` (from a checkout:
`askrgarden-cli.cmd` / `.sh`); the Python package, the JSON `format` field and the bundle (`.treegenz`) keep the short
name `treegen`. Project files end in `.askrgarden`; `.treegen.json` (up to 1.5) opens and saves in place. `treegen.cmd` / `.sh` remain only as old
aliases of `askrgarden-cli`: docs, UI and examples name `askrgarden-cli`. A tree is a graph of nodes (trunk, branches, leaves,
meshers, PBR materials, output) saved as one JSON document (`.askrgarden`). A headless Python core evaluates the
graph into meshes and writes GLB/glTF, FBX, OBJ and USD, with PBR textures bound to bark and leaves. Front ends: a
CLI, a local web editor (React Flow graph + three.js preview), an MCP server (`askrgarden-cli mcp`), engine packages for
Unity, Godot and Unreal (`engine/`), and two released programs, `askrgarden` (the editor window) and `askrgarden-cli`
(PyInstaller, `knowledge/product/desktop-release.md`). A public web version is designed but not built.

It is **original**: other tools were studied for concepts only (`knowledge/rules/originality.md`). It is not a Unity
package. Sibling repository: **PBRGenerator** (`pbr-generator`), whose `<prefix>_manifest.json` texture sets feed
TreeGenerator's materials (`knowledge/product/textures-and-materials.md`).

**Language:** code, identifiers, comments, JSON keys, `knowledge/`, `CHANGELOG.md` and `README.md` are in
**English**. The web UI is bilingual: Portuguese (pt-BR, default) and English. Chat with the owner may be in
Portuguese; durable artifacts stay in English.

**State (2026-12-04):** version 1.0.0 tagged; releases are made by the manual GitHub Actions workflow
`.github/workflows/release.yml` (never tag or release by hand). Later work is planned outside this repository
(`knowledge/rules/roadmap.md`).

## Before you start

1. Read this file.
2. Read every `knowledge/rules/*.md` file **except** `knowledge/rules/README.md`.
3. Skim the relevant `knowledge/product/` docs (start with `architecture.md`).
4. For planned work, ask the owner: the roadmap is not in this public repository (`knowledge/rules/roadmap.md`).
5. For the *why* behind a design choice, see the product docs and the OKF bundle of the change; the studies are in the
   owner's private hub (`knowledge/rules/roadmap.md`).

## Stack

| Layer | Choice |
| --- | --- |
| Core | Python 3.12+ (developed on 3.13), numpy only; `wgpu` optional, for impostors drawn by the graphics card |
| CLI | `argparse` (`treegen/cli.py`), launchers `askrgarden-cli.cmd` / `askrgarden-cli.sh` |
| Server | Python standard library `http.server`, bound to 127.0.0.1 (`treegen/server.py`) |
| Editor | Vite + React + TypeScript, `@xyflow/react` (React Flow), three.js, in `web/` |
| Formats | own writers/readers: GLB/glTF, FBX binary 7.4, OBJ+MTL, USDA; native `.askrgarden` |
| Tests | pytest (`tests/`); Node tests in `web/` (three.js loaders, gltf-validator); headless browser UI smoke |
| Lint / format | none configured; 120-column lines, double quotes in Python, Prettier defaults in `web/` |

## Project structure

```
treegen/             core library + CLI + server (see knowledge/product/architecture.md)
  project.py         native format: load / save / validate / migrate
  schema/            JSON Schemas (project file; node catalog generated from the registry)
  graph.py           typed graph, evaluation, cache
  rng.py             seeded per-node random streams
  skeleton.py        stems: the shared output of every generator
  nodes/             node registry and node implementations
  mesh/              tubes, leaf cards, normals, UVs, engine vertex data, LODs
  material.py        PBR slots, PBRGenerator manifest import
  io/                glb.py, fbx.py, obj.py, usda.py
  api.py cli.py server.py
web/                 the editor (Vite + React + React Flow + three.js)
samples/             sample projects and texture sets
tests/               pytest suites and fixtures (tests/fixtures/projects/v<N>/ for format migrations)
scripts/             UI smoke test, screenshots, render_bench/ (GPU time of the preview)
docs/images/         README screenshots
docs/brand/          logos (originals in source/; sizes made by scripts/make_brand_assets.py)
knowledge/
  rules/             short always-on rules (any agent)
  product/           durable product knowledge
  changes/           OKF change bundles
```

Generated, never committed: `.venv/`, `.cache/`, `out/`, `web/node_modules/`, `web/dist/`.

## Conventions that matter

- **One headless pipeline**: every front end calls `treegen.api`; the editor never builds geometry
  (`knowledge/rules/one-pipeline.md`).
- **Deterministic**: same document → same bytes; randomness only from per-node seeded streams
  (`knowledge/rules/determinism.md`).
- **Every generator emits a `Skeleton`**; meshing, wind data, LODs and export never depend on which generator made a
  stem.
- **The node registry is the single source** of ports, params, defaults and bilingual help
  (`knowledge/rules/node-registry.md`).
- **Units and axes**: meters, right-handed, +Y up, trees grow from the origin. Writers convert per format.
- **Normals are OpenGL (+Y) internally**; a texture's convention is recorded and converted on export, never guessed.
- **Native format is versioned** with migrations and fixtures (`knowledge/rules/file-format.md`).
- **Nothing installed globally** (`knowledge/rules/local-environment.md`).

## Knowledge

### Always-on rules — `knowledge/rules/`

Short, tool-agnostic rules. Load them at task start. Add a new short rule when a constraint should apply to every
future task, and index it in `knowledge/rules/README.md`. Do not rely on IDE-only rule folders.

### Product knowledge — `knowledge/product/`

When work introduces or changes durable behaviour (a node, a param meaning, a format, an export channel, an API
route, a CLI command), create or update `knowledge/product/<topic>.md`. Change-specific notes go to
`knowledge/changes/`.

### Research

Studies of tools, papers, talks and formats live in the owner's private hub, not here. Cite the paper or talk behind an
algorithm in the module docstring (`knowledge/rules/originality.md`).

### OKF changes — `knowledge/changes/` (required for every feature or fix)

Spec: [Open Knowledge Format (OKF)](https://github.com/GoogleCloudPlatform/knowledge-catalog/blob/main/okf/SPEC.md).

```
knowledge/changes/<yyyy-MM-dd>/<feature-or-fix-name>/
  README.md
  *.md
```

1. One directory = one implementation set. Follow-ups stay in the same directory.
2. Cross-repo work (for example with PBRGenerator) uses the same `<feature-or-fix-name>` in every affected
   repository.
3. The bundle `README.md` lists issues/tasks (id and URL when known) and affected repositories.
4. Every file has OKF frontmatter (`type` required; prefer `title`, `description`, `tags`).

### Roadmap

Plans for later live in the owner's private hub, not here. This repository keeps the changes, the product docs and
the rules. Rule: `knowledge/rules/roadmap.md`.

### Self-learning loop

| After the work… | Write to… |
| --- | --- |
| Constraint for every future task | `knowledge/rules/<topic>.md` + index in `rules/README.md` |
| Durable product/domain behaviour | `knowledge/product/<topic>.md` |
| New study of tools, papers or formats | the owner's private hub (`knowledge/rules/roadmap.md`) |
| This feature/fix set | `knowledge/changes/<date>/<name>/` |
| Work for later, or a status change of planned work | the owner's private hub (`knowledge/rules/roadmap.md`) |
| Human macro history | `CHANGELOG.md` (link the OKF bundle) |
| Human onboarding / run / structure changed | `README.md` |

- Prefer updating an existing doc over writing a near-duplicate.
- A chat conclusion that changes how treegen behaves is incomplete until it is written into `knowledge/`.

### Agent definition of done

- [ ] Code + tests as needed; `python -m pytest -q tests` passes
- [ ] UI changes: the UI smoke test passes (and screenshots refreshed if the look changed)
- [ ] OKF bundle created/updated for the change set
- [ ] `CHANGELOG.md` entry linked to the OKF bundle
- [ ] Product docs and/or rules updated if durable behaviour or constraints changed
- [ ] Roadmap item moved / updated if the work came from one
- [ ] `README.md` updated if the human-facing surface changed (commands, nodes, formats, UI)

## CHANGELOG.md

Append a macro entry after each feature or fix set (English, newest first). Keep a Changelog categories: Added, Changed, Fixed, Removed.

- Never break a line inside a paragraph or an item: one paragraph, one line. The screen that shows it wraps the text.
- An item ends with its bundle in parentheses, when it has one: `- What changed. ([bundle-name](knowledge/changes/<date>/<bundle-name>/README.md))`. No `OKF:` lines at the top of a version.
- Release notes are written for the people who download the app: `scripts/release.py notes` takes the version's section without the bundle links and without broken lines. A release text written by hand follows the same two rules.

## README.md

`README.md` is the human manual: install, quick starts (CLI and editor), how to build a tree, textures, export,
Unity notes, CLI reference, limitations. Update it in the same change when any of those change. Its "Known
limitations" list names what the program does not do yet.

## Code quality bar

- numpy only in the core; any other dependency (Python or a big npm package) needs the owner's agreement. Stdlib
  only for the server.
- Pure functions per node: inputs + params + random stream → output. No hidden global state.
- Vectorise with numpy where it matters (rings, cards, attribute packing); keep the per-stem loop readable.
- Algorithms from papers cite the paper in the module docstring.
- New node or param: registry entry with help in both languages, a test, a line in
  `knowledge/product/node-catalog.md`, README if user-facing.
- The server stays local (127.0.0.1) and single-user; no auth, accounts or remote hosting.

## Commands

```powershell
# Windows (PowerShell), from the repo root
py -3.13 -m venv .venv
$env:PIP_CACHE_DIR = "$PWD\.cache\pip"
.venv\Scripts\python -m pip install -r requirements.txt

.\askrgarden-cli.cmd new out\oak.askrgarden                      # sample project
.\askrgarden-cli.cmd validate out\oak.askrgarden
.\askrgarden-cli.cmd export out\oak.askrgarden -f glb -o out\oak  # GLB (also gltf, fbx, obj, usda)
.\askrgarden-cli.cmd serve --open                                  # editor on http://127.0.0.1:8770
.\askrgarden.cmd                                            # the editor in its own window (the released program)
.venv\Scripts\python -m pytest -q tests
cd web; npm install; npm run build; npm test
```

```sh
# macOS / Linux
python3 -m venv .venv
PIP_CACHE_DIR="$PWD/.cache/pip" .venv/bin/python -m pip install -r requirements.txt
./askrgarden-cli.sh serve --open
.venv/bin/python -m pytest -q tests
```

## What not to do

- Do not install anything globally or on C: (no `pip install --user`, no global npm packages, no Blender/SDK
  without the owner's yes).
- Do not commit `out/`, `.venv/`, `.cache/`, `web/node_modules/`, `web/dist/`.
- Do not generate or edit geometry in `web/`.
- Do not copy names, UI, presets, files or code of other tree tools; no GPL code in this repo.
- Do not bundle the Autodesk FBX SDK or Blender.
- Do not write parameter help in the UI code: it comes from `/api/nodes`.
- Do not change the native format without a schema bump, migration and fixture.
- Do not leave a feature or fix without an OKF bundle and a CHANGELOG entry.
- Do not commit or push without the owner asking.
