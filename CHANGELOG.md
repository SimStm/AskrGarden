# Changelog

All notable changes to **AskrGarden** (formerly TreeGenerator) are documented here (English, macro view).

Deep detail lives in OKF bundles under `knowledge/changes/<yyyy-MM-dd>/<feature-or-fix-name>/`. Format inspired by [Keep a Changelog](https://keepachangelog.com/).

## [Unreleased]

### Changed

- Documentation: the Unity package page explains how to feed the wind of another system (**Source** = **External** and `AskrWind.Publish`). ([external-wind-docs](knowledge/changes/2026-12-30/external-wind-docs/README.md))
- Unity: the Package Manager shows SIMSDEV as the author of the package, with a link to the Forge site. ([unity-package-author](knowledge/changes/2026-12-31/unity-package-author/README.md))

## [1.8.0] - 2026-12-29

### Changed

- **The Unity package is now called `br.dev.sims.askrgarden.forest`.** Installing it from the app removes the old one, `com.askrgarden.unity`; in the other ways, remove that one first. Scenes keep working. ([unity-package-name](knowledge/changes/2026-12-29/unity-package-name/README.md))
- The documentation shows how to install the Unity package straight from GitHub.

## [1.7.0] - 2026-12-27

### Changed

- Unity: the impostor has the light of the tree it replaces, with the sun at any side: it shades itself, shines like the leaves and lets light through. If you had tinted an impostor to correct it, set **Tint** back to white. ([unity-impostor-light](knowledge/changes/2026-12-26/unity-impostor-light/README.md))
- Unity: impostors look sharper with the same export, with more contrast in the crown. ([impostor-quality](knowledge/changes/2026-12-26/impostor-quality/README.md))
- Unity (URP): a dense forest draws faster, because the closest trees are drawn first. ([dense-wood-speed](knowledge/changes/2026-12-26/dense-wood-speed/README.md))
- `AskrGpuForest` can dissolve from one level to the next (**Cross Fade Band**). ([unity-forest](knowledge/changes/2026-12-26/unity-forest/README.md))
- The documentation is easier to scan: every page starts with a highlighted TL;DR, guides end with troubleshooting, and each node has its own page with all of its settings. ([docs-tldr-and-node-pages](knowledge/changes/2026-12-27/docs-tldr-and-node-pages/README.md))
- Release notes and the CHANGELOG are easier to read: no line breaks inside a paragraph, and no internal links in the releases. ([changelog-one-line](knowledge/changes/2026-12-25/changelog-one-line/README.md))

### Added

- Unity: **Askr Forest** draws the trees of Terrains and parent objects in bulk, tens of thousands of them, with levels that dissolve into each other instead of popping. The trees stay ordinary trees that you paint, move and click. ([unity-forest](knowledge/changes/2026-12-26/unity-forest/README.md))
- Unity: grass and small plants can dissolve before the distance where the Terrain stops drawing them. ([unity-forest](knowledge/changes/2026-12-26/unity-forest/README.md))
- **Impostor quality** when you export: Light, Standard, High or Max. High keeps distant trees closer to the real ones. ([impostor-quality](knowledge/changes/2026-12-26/impostor-quality/README.md))
- Unity: soft leaf edges on cameras with TAA or STP, not only with MSAA. ([soft-leaf-edges](knowledge/changes/2026-12-26/soft-leaf-edges/README.md))
- One export can hold several trees of a project, each different: saplings, young, mature and dead trees, with a file that says how much of each to scatter. ([variants](knowledge/changes/2026-12-26/variants/README.md))
- **Leaves as instances**: GLB, glTF and USD files that hold each leaf shape once, for smaller files. ([leaf-instances](knowledge/changes/2026-12-26/leaf-instances/README.md))

### Fixed

- Leaves stay on their twigs in strong wind, in every engine and in the preview. ([leaf-flutter-hinge](knowledge/changes/2026-12-26/leaf-flutter-hinge/README.md))
- Unity (URP): no dark rim around leaves on cameras with MSAA, and smooth leaf edges on trees set up from now on. ([unity-impostor-light](knowledge/changes/2026-12-26/unity-impostor-light/README.md))
- Unity: trees set up from now on carry the fade width that the GPU Resident Drawer needs to dissolve between levels. ([soft-leaf-edges](knowledge/changes/2026-12-26/soft-leaf-edges/README.md))
- Unity 6000.0: the URP shaders compile again, with fog and with the lights of Forward+. ([unity-versions](knowledge/changes/2026-12-26/unity-versions/README.md))
- Unity (URP) on Vulkan: leaves are whole on cameras without MSAA, no longer chequered. ([unity-versions](knowledge/changes/2026-12-26/unity-versions/README.md))
- Unity: impostors of bushes and small trees keep their whole shadow, also with the new shadow bias of Unity 6000.7. ([unity-versions](knowledge/changes/2026-12-26/unity-versions/README.md))

## [1.6.1] - 2026-12-25

### Changed

- Documentation (English and Portuguese) and READMEs say what was checked in the engines since 1.6.0: the Unity package is used in a real scene with URP and HDRP, the Godot add-on runs in Godot 4.8, and `AskrGpuForest` draws forests in URP. ([engine-status-docs](knowledge/changes/2026-12-25/engine-status-docs/README.md))
- Unity: the impostor is drawn 30 % darker (**Shade Between Leaves**), closer to the tree it replaces. ([leaf-light-unity](knowledge/changes/2026-12-25/leaf-light-unity/README.md))
- The design studies (`knowledge/research/`) are kept outside this repository; the product docs and the code comments no longer point to them. ([studies-kept-outside](knowledge/changes/2026-12-25/studies-kept-outside/README.md))

### Fixed

- Unity (URP): leaves no longer turn grey by mirroring the sky, with or without a roughness map. Their shine follows the leaf and not the crown, the backs of sunlit leaves are lit, and light comes through in the leaf's own colour. Trees already in a project get it by updating the package. The Shader Graph versions mirror the sky less too. ([leaf-light-unity](knowledge/changes/2026-12-25/leaf-light-unity/README.md))
- Unity: no shader errors in a project that has only HDRP, and the package brings the wind module it needs. ([leaf-light-unity](knowledge/changes/2026-12-25/leaf-light-unity/README.md))

## [1.6.0] - 2026-12-24

### Changed

- All 41 species and the base samples look better: leafy twigs, own bark colours, roots that spread into the ground. ([better-trees](knowledge/changes/2026-12-24/better-trees/README.md))
- The graphics card draws the impostors, tens of times faster; the cores take over without one. ([gpu-impostors](knowledge/changes/2026-12-23/gpu-impostors/README.md))
- The leaves of the samples and the library are cut to their picture. ([sample-leaf-cutouts](knowledge/changes/2026-12-23/sample-leaf-cutouts/README.md))
- The Godot add-on runs in Godot 4.8; leaves of an OBJ are cut out in Blender. ([godot-blender-checked](knowledge/changes/2026-12-23/godot-blender-checked/README.md))
- The impostor takes over at 12 % of the screen height (it was 6 %), so large groups of trees cost far fewer triangles. Switch sizes typed in the Tree output node stay as they are. ([impostor-switch-size](knowledge/changes/2026-12-21/impostor-switch-size/README.md))
- The editor preview has better light and costs less: sunlight through the leaves, darker crown inside, light from the sky, a shadow that moves with the wind, smooth leaf edges, a steady grid, and a resolution that adapts to slow graphics cards. Dependencies updated (three 0.188). ([preview-rendering](knowledge/changes/2026-12-22/preview-rendering/README.md))
- Project files end in `.askrgarden`. `.treegen.json` files still open and save in place. The Windows installer ties the extension to the app and shows each tree's picture in Explorer. ([askrgarden-extension](knowledge/changes/2026-12-22/askrgarden-extension/README.md))
- Impostors are drawn by several processor cores: 2.5 to 4 times faster, same files. ([faster-impostors](knowledge/changes/2026-12-23/faster-impostors/README.md))
- Unity: forests drawn by `AskrGpuForest` work again in Unity 6000.6 with Direct3D 12. ([unity-forest-dx12](knowledge/changes/2026-12-23/unity-forest-dx12/README.md))
- Trees build several times faster: an imported oak went from 18.8 s to 3.6 s the first time, and from 2.9 s to 0.2 s after an edit. ([faster-builds](knowledge/changes/2026-12-22/faster-builds/README.md))

### Added

- `Age` node: the same tree when it was younger, for growth stages. ([age-node](knowledge/changes/2026-12-23/age-node/README.md))
- A tree with bones can be pushed and felled in Unity; its materials and LODs are set up. ([bone-physics](knowledge/changes/2026-12-23/bone-physics/README.md))
- Six step-by-step tutorials, in English and Portuguese, and new pictures. ([documentation-tutorials](knowledge/changes/2026-12-23/documentation-tutorials/README.md))
- YmirLand is found through the Forge app contract. ([ymirland](knowledge/changes/2026-12-20/ymirland/README.md))
- `force` node (direction, magnet, planar, gnarl, curl), children that end on a ball, trunk relief and root flare, leaves turned and bent one by one, a value multiplied by a curve, and curves that read further up the tree. ([spm-files](knowledge/changes/2026-12-23/spm-files/README.md))
- Welcome window, automatic draft of unsaved trees, a Forge apps page in Preferences, and clearer messages. ([welcome-and-preferences](knowledge/changes/2026-12-22/welcome-and-preferences/README.md))
- Model, Materials and Wind workspaces, each with its own panels; one bar over the 3D view with render modes; a LOD table. ([workspaces](knowledge/changes/2026-12-22/workspaces/README.md))
- Bend, move, hide and draw single branches in the 3D view while the tree stays procedural. ([hand-editing](knowledge/changes/2026-12-22/hand-editing/README.md))
- Leaf cards can use a mesh that hugs the picture, found automatically or drawn by hand. ([leaf-cutouts](knowledge/changes/2026-12-22/leaf-cutouts/README.md))
- Seasons: leaf colours, pictures and fallen leaves from spring to winter; `export --season`. ([seasons](knowledge/changes/2026-12-22/seasons/README.md))
- Each tree has its own wind numbers, exported and used by the preview and the Unity, Godot and Unreal shaders. ([wind-profile](knowledge/changes/2026-12-22/wind-profile/README.md))
- Leaves and branches that grew into each other can be left out. ([collision-pruning](knowledge/changes/2026-12-22/collision-pruning/README.md))
- Optional bones with skin weights in FBX and glTF, for physics and animation. ([bones](knowledge/changes/2026-12-22/bones/README.md))

### Fixed

- Branches open onto the bark they leave from; fronds of `.spm` files are turned to their leaves. ([branch-welds](knowledge/changes/2026-12-23/branch-welds/README.md))
- Imported SpeedTree files (`.spm`) keep their shape, colours, seasons, wind, LODs and collision capsules: every branch, leaf and frond stands where the file has it. New `.spm` files open with bark and leaves. ([spm-files](knowledge/changes/2026-12-23/spm-files/README.md))
- An impostor asked for only in the export (`--impostor`, the export dialog, MCP) now moves the switch sizes too: the last mesh used to stay until 2 %. A tree exported without its impostor keeps its last mesh until 2 %. ([impostor-switch-size](knowledge/changes/2026-12-21/impostor-switch-size/README.md))
- Branches and leaves placed as **opposite** pairs now turn a quarter from one pair to the next. Before, every pair stood in the same plane and the tree was flat. A tree that uses this placement looks different (rounder) in this version.
- Editor: undo right after resetting a parameter no longer undoes the edit before it too.
- Leaves no longer thin out or vanish in the preview when the tree is seen from afar.
- Opening a project from the gallery no longer waits for the template pictures (7 to 30 s on a busy machine). Each project now carries its own picture, and the examples and templates ship with theirs. ([picture-in-project](knowledge/changes/2026-12-22/picture-in-project/README.md))

## [1.5.1] - 2026-12-21

### Added

- The Forge app contract: `askrgarden-cli manifest` (name, version and every MCP tool as a feature with its input schema) and `askrgarden-cli call <tool> --args JSON` (JSON in and out), and every run registers AskrGarden in `%APPDATA%/SIMSDEV Forge/apps/askrgarden.json` so the other Forge apps find it. ([forge-app-contract](knowledge/changes/2026-12-20/forge-app-contract/README.md))

### Fixed

- **Make with PBrokkR…** works with the installed PBrokkR: the program folder (`pbrokkr-cli.exe`), `pbrokkr-cli` itself or a source checkout are accepted in Preferences and in `TREEGEN_PBRGEN`, and with no setting PBrokkR is found through the Forge apps registry, the PATH, the install folders (`%LOCALAPPDATA%/Programs/PBrokkR`, `/Applications/PBrokkR.app`) or a sibling checkout. ([forge-app-contract](knowledge/changes/2026-12-20/forge-app-contract/README.md))
- The Unity package (`com.askrgarden.unity`) and the Godot plugin now carry the app's version (they showed 1.3.0 and 1.0.0); each release writes it. ([forge-app-contract](knowledge/changes/2026-12-20/forge-app-contract/README.md))

## [1.5.0] - 2026-12-20

- Prepare public documentation, GPLv3 distribution and contribution checks. ([open-source-preparation](knowledge/changes/2026-12-19/open-source-preparation/README.md))
- The release workflow pushes its version commit with a dedicated deploy key, so `main` can require reviewed pull requests.

### Changed

- Faster live preview (async pipeline): preview builds run on a server worker with latest-wins cancellation checked between graph nodes (`graph.evaluate(..., cancel=)`, `PreviewBuilds`), while editing an already-built tree the editor first shows a low-detail draft build (`POST /api/build` with `draft: true`, detail scale 0.25) and then replaces it with the full build once editing pauses; obsolete requests are aborted, preview PNG encodings are cached across builds, and the new **Fast preview while editing** preference (`livePreview`) turns drafts off. ([async-live-preview](knowledge/changes/2026-12-17/async-live-preview/README.md))
- SpeedTree import fidelity: branch start angle is mapped as elevation above horizontal, children are no longer clamped to the parent's remaining length, leaf/fin sizes are converted from feet, `Frond` becomes one card along its parent spine (`fronds` `style = spine`, `leaf_mesher.bend_along_stem`), `source_node` targets sibling layers, spine-only branches (`Skin:Type = 3`) get no bark tube and imported bark uses a lean game-mesh budget.
- Preview defaults to a **Scene** look: sky gradient, matte ground surface, grid, fog, sun with soft shadows, live wind animation from the exported wind data, draggable **rotate light** / **rotate wind** gizmos with a settings panel, and a 1.8 m human figure with a height ruler beside the tree; framing fits the panel aspect and keeps the ruler in view.
- Unity package: `AskrVegetation` and `AskrImpostor` compile with DXC on DirectX 12 and WebGPU (`#pragma use_dxc dx12 webgpu`), much faster builds there; Vulkan and Metal stay on FXC because Unity's DXC crashes on their DOTS instancing variants. ([unity-shaders-dxc](knowledge/changes/2026-12-16/unity-shaders-dxc/README.md))
- Leaf wind data lookup (`leaf_wind`) vectorised per stem: byte-identical output and a faster broadleaf build; the sample build-budget test keeps its target with headroom for slower machines.
- Editor File menu standardized: *Abrir projeto…* (gallery), *Abrir do computador…*, *Importar…*, *Salvar*, *Salvar como…*, *Exportar…*; imported SpeedTree files are staged in the library under `Imported/<name>/` with their copied textures and meshes.

### Added

- SpeedTree `.spm`/`.stt` import: `treegen/spm.py` (`load`, `describe`, `convert`), `api.import_speedtree`, `askrgarden-cli import file.spm [-o out.treegen.json] [--scale]`, editor *File → Importar…* (SpeedTree entry), server route for `.spm`/`.stt` and MCP tool `import_speedtree`; converts the generator hierarchy into an editable graph, copies referenced textures and embedded card meshes, and reports mapped/skipped generators and approximations (`knowledge/product/spm-import.md`).
- `.spm` export and write-back: `treegen/spm_write.py` (`patch` an imported project's bound properties back into its source file, or `synthesize` a new minimal project from any tree), the API, `askrgarden-cli export -f spm [--spm-write-back]`, `askrgarden-cli spm-patch`, server `POST /api/export` with `formats: ["spm"]` / `spm_write_back`, editor Export dialog format with **Update the original file**, and MCP `export_project` with `spm` / `spm_write_back` (`knowledge/product/spm-export.md`).
- `.spm` generator coverage on import: `Cap` → `cap` mesher, `Knot` → `knots` mesher, `Fin` → `fins` layer, `Decal` → `decals` layer, `Mesh detail` → custom card leaves; new nodes `cap`, `knots`, `fins` and `decals`; every leaf layer gets its own material and `leaf_mesher`.
- Native operating-system file dialogs for the editor server: `treegen/nativepick.py` (Windows ctypes, macOS osascript, Linux zenity/kdialog) and `POST /api/pick`, used by *Abrir do computador…*, *Importar…* and the Export destination picker, with the editor's own dialog as fallback.
- `stem_fork` modifier: cuts a stem and grows 2–8 co-dominant limbs with continuous pipe-model thickness, repeatable.
- `fronds` foliage node: paired leaflet cards along stems with size/angle curves, droop, tip leaf and atlas variants.
- `lsystem` generator: 3D turtle L-system with `binary_tree`, `fern`, `bush` grammars and custom axiom/rules.
- Presets and samples `fern`, `grass_tuft` and `forked_oak`, with editor layouts and icons for the new nodes.
- Unity package: `AskrWind` source *External* with the static `AskrWind.Publish(...)`, so a scene wind owned by another system drives the vegetation; flutter knee and flutter frequency scale (`_AskrWindFlutter`, off by default) that keep leaf cards from tearing in a storm. Compiles with `scripts/unity_shader_check.py`, 0 messages.

## [1.4.0] - 2026-12-19

### Added

- Documentation site: *Impostors and large forests in Unity*, a step-by-step page in English and Portuguese (bake, import, mipmap streaming, shadows, GPU forest, measuring, troubleshooting). ([impostor-guide](knowledge/changes/2026-12-19/impostor-guide/README.md))
- Unity package 1.3.0, GPU forest: rotation per tree (**Turns**) and up to two closer meshes (**Details**: LOD0, LOD1). ([impostor-guide](knowledge/changes/2026-12-19/impostor-guide/README.md))
- Unity package 1.3.0, URP impostor: **Soft Crown Shading**, which removes hard light and dark speckles far away. ([impostor-guide](knowledge/changes/2026-12-19/impostor-guide/README.md))

### Changed

- Impostor materials get Soft Crown Shading at 0.3, existing ones included. Set it to 0 for the previous look. ([impostor-guide](knowledge/changes/2026-12-19/impostor-guide/README.md))

### Fixed

- GPU forest: every tree showed the same side, and near trees could only use one mesh. ([impostor-guide](knowledge/changes/2026-12-19/impostor-guide/README.md))
- Broken accents in the impostor guide, package README and changelog shipped with 1.2.0 and 1.3.0. ([impostor-guide](knowledge/changes/2026-12-19/impostor-guide/README.md))

## [1.3.0] - 2026-12-19

### Added

- Unity package 1.2.0: optional URP forest renderer with GPU frustum and distance tests, two levels of detail, separate shadow casters and indirect draws for the main and reflection cameras. See engine/unity/README.md. ([gpu-forest](knowledge/changes/2026-12-19/gpu-forest/README.md))

## [1.2.0] - 2026-12-19

### Added

- Padded impostor bakes and Unity 1.1.0 support for streamed mipmaps, coverage preservation and bounded sampling in colour, depth and shadow passes. See engine/unity/IMPOSTORS.md. ([impostor-mips](knowledge/changes/2026-12-19/impostor-mips/README.md))

## [1.1.1] - 2026-12-04

### Added

- `askrgarden-cli` on the PATH: a ticked-by-default option in the Windows installer (removed again on uninstall), `add-to-path.cmd` in the Windows zip, `add-to-path.sh` in the macOS and Linux zips and *Add askrgarden-cli to PATH.command* in the macOS disk image; each is checked by the release workflow. ([cli-name-path-and-download-readme](knowledge/changes/2026-12-04/cli-name-path-and-download-readme/README.md))
- The downloads carry a short user README (`packaging/README.md`, English and Portuguese). ([cli-name-path-and-download-readme](knowledge/changes/2026-12-04/cli-name-path-and-download-readme/README.md))

### Changed

- The command line is called `askrgarden-cli` everywhere: *Copy CLI*, the export dialog, the status bar, help texts, the README, the documentation site and the MCP set-up pages (which now point at the installed program). `treegen.cmd` / `treegen.sh` stay as aliases; project files keep `.treegen.json`. ([cli-name-path-and-download-readme](knowledge/changes/2026-12-04/cli-name-path-and-download-readme/README.md))
- The zips no longer include the repository's README, CHANGELOG and licence. ([cli-name-path-and-download-readme](knowledge/changes/2026-12-04/cli-name-path-and-download-readme/README.md))

### Removed

- The feedback dialog's note naming the API host and the fields sent. ([cli-name-path-and-download-readme](knowledge/changes/2026-12-04/cli-name-path-and-download-readme/README.md))

## [1.1.0] - 2026-12-04

### Added

- **Desktop programs** `askrgarden` (the editor in its own window; one instance; the server stops when the window closes) and `askrgarden-cli` (the command line), built with PyInstaller (`packaging/askrgarden.spec`). Launchers `askrgarden.cmd` / `.sh` and `askrgarden-cli.cmd` / `.sh` run them from a checkout; `treegen` keeps working. ([desktop-release-and-feedback](knowledge/changes/2026-12-04/desktop-release-and-feedback/README.md))
- **Release workflow** (`.github/workflows/release.yml`, run by hand with patch / minor / major): builds the editor, tests, builds and smoke-tests Windows, Linux and macOS, then tags and publishes the GitHub release with SHA-256 sums. ([desktop-release-and-feedback](knowledge/changes/2026-12-04/desktop-release-and-feedback/README.md))
- **Installers**: `askrgarden-<v>-windows-x64-setup.exe` (Inno Setup, `packaging/askrgarden.iss`: per-user install with no administrator, Start menu, uninstaller) and `askrgarden-<v>-macos-arm64.dmg` (`AskrGarden.app` to drag to Applications), next to the zips. The workflow installs each one and checks it before publishing. `scripts/release.py` decides the version and writes it with the CHANGELOG. ([desktop-release-and-feedback](knowledge/changes/2026-12-04/desktop-release-and-feedback/README.md))
- **Help > Leave your feedback**: name, e-mail, kind, 1–5 stars and comments, relayed by the local server to the author's feedback API (`treegen/feedback.py`, `POST /api/feedback`); only the API's fields leave the computer. ([desktop-release-and-feedback](knowledge/changes/2026-12-04/desktop-release-and-feedback/README.md))
- `serve --exit-when-closed`; `POST /api/heartbeat` and `/api/bye`; `/api/settings` reports the name and version. ([desktop-release-and-feedback](knowledge/changes/2026-12-04/desktop-release-and-feedback/README.md))

### Changed

- `--version` prints `AskrGarden <version>`; `serve` without `--root` uses the folder AskrGarden runs from. ([desktop-release-and-feedback](knowledge/changes/2026-12-04/desktop-release-and-feedback/README.md))
- The About dialog says the editor is offline except for feedback. ([desktop-release-and-feedback](knowledge/changes/2026-12-04/desktop-release-and-feedback/README.md))

## [1.0.0] - 2026-12-04

First release. `treegen --version`, the editor's About box, exported files (`generator`) and the Unity and Godot packages say 1.0.0.

### Added

- **Unity package** `com.askrgarden.unity` (`engine/unity`): URP shaders "AskrGarden/Vegetation" (three-layer wind from the exported vertex data, cutout leaves, translucency, packed ORM map, motion vectors) and "AskrGarden/Impostor" (3 views blended with parallax, card cut to the silhouette per view, quality levels, strips slider, shadows); Shader Graph versions of both for URP and HDRP; the `AskrWind` scene component; an importer that builds materials, the impostor card and the LOD Group from `<name>_export.json`. ([engine-shaders-mcp-and-docs](knowledge/changes/2026-12-04/engine-shaders-mcp-and-docs/README.md))
- **Godot 4 addon** (`engine/godot`) and **Unreal 5 materials by script** (`engine/unreal`): wind, leaves and impostor shaders with import helpers, written from the engines' documentation and not yet run in them. ([engine-shaders-mcp-and-docs](knowledge/changes/2026-12-04/engine-shaders-mcp-and-docs/README.md))
- **Install engine support…** in the File menu, `treegen engine-package <unity|godot|unreal> <dest> [--zip] [--list]`, `GET /api/engines`, `POST /api/engine-package` and the MCP tool `install_engine_package`: copy a package into a project or folder, or save it as a deterministic zip. ([engine-shaders-mcp-and-docs](knowledge/changes/2026-12-04/engine-shaders-mcp-and-docs/README.md))
- **MCP server** (`treegen mcp [--root] [--library] [--allow]`): 27 tools, 5 resources and 2 prompts on stdio that mirror the CLI and the editor, confined to the allowed folders. ([engine-shaders-mcp-and-docs](knowledge/changes/2026-12-04/engine-shaders-mcp-and-docs/README.md))
- **Make with PBrokkR…** on the PBR material node: runs the sibling PBRGenerator on a photo, height map or normal map and binds the result (`treegen/pbrgen.py`, `GET /api/pbrgen`, `GET /api/pbrgen/options`, `POST /api/pbrgen/run`, Preferences > Files). ([engine-shaders-mcp-and-docs](knowledge/changes/2026-12-04/engine-shaders-mcp-and-docs/README.md))
- **Impostor card in FBX, OBJ and USDA** (it was GLB only); in FBX it is named `<name>_LOD<n>` so Unity adds it to the LOD Group; `impostor.format_meshes` in the manifest. ([engine-shaders-mcp-and-docs](knowledge/changes/2026-12-04/engine-shaders-mcp-and-docs/README.md))
- Impostor export data for engine shaders: `<name>_Impostor_Strips.png` (per-frame strip bounds and silhouette radius as a texture) and metadata `strip_texture`, `card_uv`. ([engine-shaders-mcp-and-docs](knowledge/changes/2026-12-04/engine-shaders-mcp-and-docs/README.md))
- **Documentation site** (`docs/site`, VitePress): the full manual in English and Brazilian Portuguese, with generated node, CLI and MCP reference pages and MCP set-up guides per AI client. ([engine-shaders-mcp-and-docs](knowledge/changes/2026-12-04/engine-shaders-mcp-and-docs/README.md))
- Research: `knowledge/research/vegetation-shaders.md` (what vegetation and impostor shaders need in Unity, Unreal and Godot, with the first-version cut). ([engine-shaders-mcp-and-docs](knowledge/changes/2026-12-04/engine-shaders-mcp-and-docs/README.md))
- `scripts/unity_shader_check.py`: compiles every pass of the Unity package and renders an export in a batch-mode Unity; `scripts/unity/graphgen` generates the Shader Graph files. ([engine-shaders-mcp-and-docs](knowledge/changes/2026-12-04/engine-shaders-mcp-and-docs/README.md))
- Impostor preview: live debug panels (view dome, active atlas frames, nearest frame with parallax, overlap, card strips and a 3D wireframe of the card), a bake cache with a **Bake impostor again** button, and one explained control per impostor setting on the output node. ([impostor-debug-library-and-layouts](knowledge/changes/2026-12-03/impostor-debug-library-and-layouts/README.md))
- Library folders by kind and category (`trees|bushes|grass/<category>/`, `textures`, `exports`, `layouts`, `thumbnails`), with a save dialog that asks the category. ([impostor-debug-library-and-layouts](knowledge/changes/2026-12-03/impostor-debug-library-and-layouts/README.md))
- Named window layouts saved as JSON in `<library>/layouts`, with import and export; a new default layout (the old one stays as "Classic"). ([impostor-debug-library-and-layouts](knowledge/changes/2026-12-03/impostor-debug-library-and-layouts/README.md))
- Texture packs (`.pbrpack`): `treegen pack-textures`, `treegen import`, `POST /api/texpack` and **Import texture pack…** on the PBR material node. ([impostor-debug-library-and-layouts](knowledge/changes/2026-12-03/impostor-debug-library-and-layouts/README.md))
- **Include impostor** in the export dialog (`impostor` on `POST /api/export` and `api.export`), and a warning when an export leaves the impostor out or a format gets no card. ([impostor-debug-library-and-layouts](knowledge/changes/2026-12-03/impostor-debug-library-and-layouts/README.md))
- Vegetation cards can render their own back side (`--card-back render`). ([impostor-debug-library-and-layouts](knowledge/changes/2026-12-03/impostor-debug-library-and-layouts/README.md))

### Changed

- The impostor card's UV0 is nudged 1/64 of a strip row into its strip, and every strip group stays in the mesh (an empty one as a sliver), so engine shaders can re-cut the card per view from UV0 alone. ([engine-shaders-mcp-and-docs](knowledge/changes/2026-12-04/engine-shaders-mcp-and-docs/README.md))
- The impostor preview is lit like the mesh preview (it was darker and more saturated), and the purple card tint is gone. ([impostor-debug-library-and-layouts](knowledge/changes/2026-12-03/impostor-debug-library-and-layouts/README.md))
- Every sample and species graph uses the editor's automatic layout. ([impostor-debug-library-and-layouts](knowledge/changes/2026-12-03/impostor-debug-library-and-layouts/README.md))
- Dragging a panel border pushes the neighbouring panels; a tab dropped on a window edge takes the whole side. ([impostor-debug-library-and-layouts](knowledge/changes/2026-12-03/impostor-debug-library-and-layouts/README.md))

### Fixed

- A node dragged from the Nodes panel lands under the pointer. ([impostor-debug-library-and-layouts](knowledge/changes/2026-12-03/impostor-debug-library-and-layouts/README.md))
- In a narrow preview the toolbar rows no longer cover each other or the gizmo. ([impostor-debug-library-and-layouts](knowledge/changes/2026-12-03/impostor-debug-library-and-layouts/README.md))

### Added

- Trees are saved, opened and exported anywhere on the computer through the editor's own file dialog; the default folder is `<Documents>/AskrGarden` (Preferences → Files, `treegen serve --library`). Each save writes a thumbnail beside the tree. ([files-viewport-and-export-options](knowledge/changes/2026-12-03/files-viewport-and-export-options/README.md))
- Export options: one texture atlas for all materials (`--atlas`) and crossed vegetation cards of 1 to 4 planes (`--cards N --card-px 512 --cards-only`). ([files-viewport-and-export-options](knowledge/changes/2026-12-03/files-viewport-and-export-options/README.md))
- Leaf card shaping on `leaf_mesher`: subdivisions, fold, curl, cup, twist and per-leaf variation. ([files-viewport-and-export-options](knowledge/changes/2026-12-03/files-viewport-and-export-options/README.md))
- Preview: axis gizmo (click a side, drag to orbit), icon rows for LOD and shading, impostor debug panels; an icon per node type; a foldable minimap. ([files-viewport-and-export-options](knowledge/changes/2026-12-03/files-viewport-and-export-options/README.md))

### Changed

- The app folder only holds the examples (read-only in the gallery); exports default to `<library>/exports/<name>` instead of `out/`. ([files-viewport-and-export-options](knowledge/changes/2026-12-03/files-viewport-and-export-options/README.md))

### Fixed

- "Save as" into another folder keeps the textures: relative texture, manifest and mesh paths are rewritten. ([desktop-editor-ux](knowledge/changes/2026-12-03/desktop-editor-ux/README.md))

### Changed

- Leaf placement is vectorised per stem and stem frames are cached, so the fuller broadleaf preset still builds its skeleton and meshes in about 250 ms (budget 300 ms). ([presets-and-docs](knowledge/changes/2026-12-03/presets-and-docs/README.md))

### Added

- Product name **AskrGarden** ("Plant a graph. Grow a tree.") with the origin of the name in the README and the About dialog, which also shows the creator and the Sims.dev logos; the CLI, package and files keep `treegen`. The logo is the README title, the editor's title bar and About, the favicon and the app icons (`scripts/make_brand_assets.py`, with dark-background versions). ([askrgarden-name](knowledge/changes/2026-12-03/askrgarden-name/README.md))
- Species library: 41 ready-made trees, palms and shrubs in six categories (oak, mango, fig, baobab, jacaranda, ipe, willow, spruce, pines, cypress, sequoia, araucaria, coconut and royal palms, mangrove, topiaries, bamboo, dragon tree, banana…) as presets and as textured projects in `samples/library/`, with 15 seamless PBR bark sets and 22 leaf sprigs made with an image model and PBRGenerator. ([species-library](knowledge/changes/2026-12-03/species-library/README.md))
- Desktop-like editor: menu bar, status bar, command palette, themes, shortcuts; a dock layout where every panel can be dragged, split, tabbed, resized and maximised, with several 3D previews (own view, LOD and options) and presets, all remembered in the browser; a thumbnail gallery to open, search and organise projects and start from templates by category; loading feedback during builds; full graph editing (box and multi selection, copy / paste, ELK auto layout, minimap, context menus, texture thumbnails on nodes); texture upload from the computer (browse or drop, stored as PNG beside the project); an inspector with typed, validated fields, image previews and info popovers; export as a download (file or zip) or to a folder, with or without textures (`export --no-textures`). ([desktop-editor-ux](knowledge/changes/2026-12-03/desktop-editor-ux/README.md))
- Presets and user guide (slice 9): presets `birch` and `bush`, a lighter `conifer` and a fuller `broadleaf`, laid out in two rows; README user guide (presets, step by step, textures, Unity, CLI reference, known limitations) and screenshots; final validation of the first version. ([presets-and-docs](knowledge/changes/2026-12-03/presets-and-docs/README.md))
- Octahedral impostors (slice 8): headless numpy bake of hemi-octahedral impostor atlases (colour + coverage, normal + depth, per-frame strip bounds) as the last LOD, a strip card in GLB/glTF, metadata in `<name>_export.json`, and an "Impostor" view in the editor (3-frame blend, depth parallax, side by side with the mesh). ([impostor-lod](knowledge/changes/2026-12-03/impostor-lod/README.md))
- Engine data and LODs (slice 7): tests that guard the wind channels and the LOD chain (ranges, falling budgets, leaf area kept, per-stem wind data identical across LODs), shadow proxies in FBX, Unity import notes. ([engine-data-and-lods](knowledge/changes/2026-12-03/engine-data-and-lods/README.md))
- OBJ, USD and FBX (slice 6): own binary FBX 7.4 writer (LOD Group in Unity, wind data, texture links), OBJ + MTL and USDA writers (one file per LOD), OBJ and FBX readers for `mesh_input`, `treegen pack` / `unpack` (`.treegenz`), optional `--fbx-via blender`; checked with the three.js loaders and a Unity 6 batch import. ([formats-obj-usd-fbx](knowledge/changes/2026-12-03/formats-obj-usd-fbx/README.md))
- Server and web editor (slice 5): `treegen serve` (local, path-confined) and the React Flow + three.js editor with node library, typed connections, inspector (curves, varying values, textures, colours), live 3D preview (LODs, wireframe, skeleton, vertex data view), undo/redo, save, export dialog and PT/EN; nodes that do not feed the output only warn. UI smoke test through the DevTools protocol. ([web-editor](knowledge/changes/2026-12-03/web-editor/README.md))
- PBR materials (slice 4): `pbr_material` node, PBRGenerator manifest import (standalone and engine profiles), texture packing and normal conversion per export target, own PNG codec; sample PBRGenerator bark set, leaf atlas and `samples/*.treegen.json` projects. ([pbr-materials](knowledge/changes/2026-12-03/pbr-materials/README.md))
- Mesh and GLB (slice 3): bark tubes and leaf cards with engine vertex data, `tree_output`, GLB/glTF writer and reader, `<name>_export.json`; `treegen export -f glb` makes a tree end to end; Khronos validator clean. ([mesh-and-glb](knowledge/changes/2026-12-03/mesh-and-glb/README.md))
- Skeleton generators (slice 2): `trunk`, `branches`, `volume_shape`, `space_colonization`, `bend`, `prune`, `radius_rule`, `wobble`, `leaves`; presets `broadleaf`, `conifer`, `colonized`. ([skeleton-generators](knowledge/changes/2026-12-03/skeleton-generators/README.md))
- Core graph and native format (slice 1): `.treegen.json` load/save/validate/migrate, node registry and bilingual catalog with JSON Schemas, graph evaluator with cache, seeded streams, CLI and launchers. ([core-graph-and-format](knowledge/changes/2026-12-03/core-graph-and-format/README.md))
- Agent docs and knowledge system (`AGENTS.md`, `knowledge/`), research on tree tools, papers, real-time rendering and file formats with sources, and the product design: architecture, native `.treegen.json` format, node catalog, PBR texture binding and PBRGenerator hand-off, export/import routes (own FBX 7.4 writer), engine vertex data, and the implementation roadmap. ([bootstrap-research-and-design](knowledge/changes/2026-12-03/bootstrap-research-and-design/README.md))
