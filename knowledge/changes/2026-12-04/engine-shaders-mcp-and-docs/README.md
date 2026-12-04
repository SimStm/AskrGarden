---
type: change
title: Engine shaders (Unity, Godot, Unreal), impostor card in every format, PBrokkR from the editor, MCP server, documentation site
description: Nine roadmap items in one set - vegetation shader research, the Unity package (URP shaders, Shader Graph for URP and HDRP, importer), Godot addon, Unreal scripts, impostor card in FBX/OBJ/USDA, PBrokkR integration, the MCP server, engine package install, and the VitePress manual in English and Portuguese.
tags: [unity, godot, unreal, shader, shader-graph, impostor, wind, mcp, pbrokkr, docs, engine-packages]
---

# Engine shaders, impostor card in every format, PBrokkR, MCP server, documentation site

- **Date:** 2026-12-04
- **Task:** owner request, 9 items in sequence (hub thread `criar-o-treegenerator-gerador-de-arvores-por-nodes`; no
  issue id). Owner decisions during the work: HLSL for URP and Shader Graph for URP and HDRP (HDRP untested for now);
  the shaders ship as a Unity package with an install entry in the File menu; the work could be split across
  sessions and agents.
- **Repositories:** TreeGenerator (this set). PBRGenerator has its own session and bundle for the PBrokkR side
  (texture pack export, CLI contract); nothing here edits it.

## What changed

| # | Roadmap item | Result | Status after |
| --- | --- | --- | --- |
| 1 | `vegetation-shader-research` | `knowledge/research/vegetation-shaders.md`: decisions, per-engine notes, wind / leaf / alpha / impostor formulas, feature table, open questions; sources added to `sources.md` | done |
| 2 | `unity-impostor-shader` | `engine/unity`: "AskrGarden/Impostor" (URP) and `Shaders/Graph/Impostor.shadergraph` (URP + HDRP), importer; new export data `<name>_Impostor_Strips.png` and the nudged card UV0 | in-validation |
| 3 | `unity-wind-shader` | `engine/unity`: "AskrGarden/Vegetation" (URP), `Shaders/Graph/Vegetation.shadergraph` (URP + HDRP), `AskrWind` component | in-validation |
| 4 | `unreal-materials` | `engine/unreal`: `.ush` includes and a Python script that builds the materials, a wind controller script | in-validation (never run in Unreal) |
| 5 | `godot-shaders` | `engine/godot/addons/askrgarden`: shaders, wind node, plugin, GLB post-import script | in-validation (never run in Godot) |
| 6 | `impostor-other-formats` | The card mesh in FBX (`<name>_LOD<n>`, joins Unity's LOD Group), OBJ and USDA; `impostor.format_meshes` in the manifest | in-validation |
| 7 | `pbrgen-integration` | `treegen/pbrgen.py`, routes `/api/pbrgen*`, **Make with PBrokkR…** on the PBR material node, Preferences row | in-validation (tested with a stand-in CLI) |
| 8 | `mcp-server` | `treegen mcp`: 27 tools, 5 resources, 2 prompts on stdio, restricted to allowed folders | in-validation |
| 9 | documentation | VitePress site in `docs/site`, English and pt-BR with the same tree, generated reference pages, MCP set-up per harness | delivered with the site |
| + | engine package install | `treegen/engines.py`, `treegen engine-package`, `/api/engines`, `/api/engine-package`, MCP tool `install_engine_package`, **File > Install engine support…** | new |

Product docs written or updated: `unity-shaders.md`, `godot-shaders.md`, `unreal-materials.md`,
`engine-packages.md`, `mcp-server.md`, `pbrokkr-integration.md`, `impostors.md`, `engine-data.md`,
`export-and-import.md`, `textures-and-materials.md`, `web-editor.md`.

## Decisions

- **One maths file per feature, three hosts.** `AskrWind.hlsl` and `AskrImpostor.hlsl` include no pipeline file.
  The hand-written URP shader, the Shader Graph Custom Functions and (as ports) the Godot and Unreal shaders all
  follow them, so a fix lands once.
- **Strip bounds as a texture.** The per-frame strip edges were only in the JSON; a vertex shader cannot read JSON,
  and 64 frames × 8 rows × 2 edges is too much for material properties. `<name>_Impostor_Strips.png` (8 × frames
  texels, point sampled) carries them to every engine.
- **Card UV0 nudge instead of a second UV set.** The shader must know which strip edge a vertex is. UV1 would say it
  but not every importer keeps it; UV0 is always kept, so its v is moved 1/64 of a row into the strip and the shader
  rounds. Every strip group stays in the mesh (an empty one as a sliver) so a shader can re-cut all of them.
- **The strips slider stays** although the research (decision 9) found little gain: the owner asked for it. It
  merges rows in the shader, so one mesh serves 8, 4, 2 or 1 strips.
- **Shader Graphs are generated, not hand-edited JSON.** `scripts/unity/graphgen/AskrGraphGen.cs` builds them with
  Shader Graph's internal data model in a batch-mode Unity and the files are committed. The generator's assembly
  takes the name of an assembly that Shader Graph, URP and HDRP list in `InternalsVisibleTo`; it lives in
  `scripts/`, outside the package.
- **Graph functions read properties by reference name** instead of through dozens of wires: the graphs stay small,
  and the property names equal the hand-written shader's, so the importer and saved materials work with both. The
  cost: each graph needs its own include file (HLSL checks every function of an included file, and the two
  graphs declare different properties).
- **The impostor graph finds the viewer from the view matrix.** The hand-written shader uses pass defines and URP's
  light globals; a graph has neither in a portable way. `-Rᵀt` and the back axis of `UNITY_MATRIX_V` give the camera
  or the shadow-casting light in every pass of both pipelines.
- **HDRP gets the graphs only.** A hand-written HDRP lit shader is a large surface that changes between versions;
  the graph target follows the pipeline by itself.
- **Not in the graphs:** translucency (the Lit targets have no input for it without a diffusion profile), alpha to
  coverage, cheaper depth and shadow variants.
- **Engine packages are copied only on request** (File menu, CLI, MCP), into a recognised project's package folder
  or any folder, or as a deterministic zip. The core still never writes into an engine project by itself.
- **MCP mirrors the CLI and the editor** and every tool goes through `treegen.api` (one pipeline). Paths are confined
  to `--root`, `--library` and `--allow` folders.
- **PBrokkR is run as a child process** of its own checkout's interpreter; no code is shared and nothing is
  installed.
- **No licence file in the Unity package yet**: the repository has none, so `package.json` names none. The owner
  decides.

## Checks

- `python -m pytest -q tests`: see "Results" below.
- `web`: `npx tsc --noEmit`, `npm run build`, `npm test`; one UI smoke run.
- Unity 6000.6.10f1, URP 17.6, batch mode (`scripts/unity_shader_check.py`):
  - `AskrCheck.Run`: the 2 hand-written shaders and the 2 graphs, every pass, several keyword sets (alpha test,
    normal map, ORM, wind, quality levels, LOD cross-fade, shadow kinds, Forward+, DOTS instancing): 0 messages.
    The check was proven to catch errors by injecting one.
  - `AskrCheck.Render` and `AskrCheck.RenderGraph` on the textured broadleaf FBX export: imports, 4-level LOD Group
    (the impostor is LOD3), mesh and impostor render with shadows; mean absolute difference mesh against impostor
    2.7 to 6.6 of 255 over 6 views with the hand-written shaders, 2.7 to 5.3 with the graphs.
  - `AskrCheck.RunHdrp` (HDRP 17.6 added for the run, an HDRP asset made active): both graphs select their HDRP
    subshader, 11 passes each, 5 keyword sets, 0 messages. Compile only; nothing was rendered in HDRP.

## Results

- `python -m pytest -q tests`: **310 passed** (263 s; the suite includes the UI smoke run).
- `web`: `npx tsc --noEmit` clean, `npm run build` ok, `npm test` 18 passed.
- UI smoke (`node scripts/ui_smoke.mjs`, one headless Edge): **40 checks, all pass**, with two new ones: *File >
  Install engine support…* copies the Unity package into a folder, and *Make with PBrokkR…* opens from the PBR
  material node and reports the PBrokkR checkout it found (the real sibling checkout, version 1.0.0).
- Unity, URP: 4 shaders compile with every keyword set, 0 messages; FBX export imports into a 4-level LOD Group;
  mesh against impostor 2.7 to 6.6 of 255 (hand-written) and 2.7 to 5.3 (graphs).
- Unity, HDRP: the two graphs compile, 11 passes each, 0 messages.
- Not run: a real PBrokkR generation from the dialog (tests use a stand-in CLI), Godot, Unreal.

## Release

This set closes **AskrGarden 1.0.0**: `treegen/__init__.py`, `web/package.json`, `engine/unity/package.json` and
the Godot `plugin.cfg` say 1.0.0; `CHANGELOG.md` dates the section. Sample projects keep the `generator` they were
written with (it records the writer, not a requirement).

## Open, by design

- A person has not used the Unity package in a real project; wind motion and motion vectors were not judged by eye.
- HDRP at run time, the GLB route in Unity, Forward+ and GPU Resident Drawer at run time.
- Godot and Unreal: nothing was run; both READMEs carry a "Not validated" checklist.
- The PBrokkR dialog and the engine install dialog were exercised by tests and one smoke run, not by hand.
- Close to the camera the impostor shows a lighter soft patch in the crown.
