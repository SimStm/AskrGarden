<h1 align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/brand/askrgarden-logo-dark.png" />
    <img src="docs/brand/askrgarden-logo.png" alt="AskrGarden" width="720" />
  </picture>
</h1>

<p align="center"><strong>Plant a graph. Grow a tree.</strong></p>

A node-based tree generator for game engines and render: a command line and a local web editor with a live 3D
preview. The command line is `askrgarden-cli`; the Python package and the project files keep the short name
`treegen` (`oak.askrgarden`).

> Status (2026-12-24): version 1. Working: the core, the CLI, the web editor, PBR textures, export to GLB/glTF,
> FBX, OBJ and USD, import of GLB/glTF/OBJ/FBX meshes and SpeedTree `.spm`/`.stt` files (with textures, materials,
> embedded card meshes and every geometry generator), writing `.spm` back (patch the original or synthesize a new
> project), LODs with wind data, octahedral impostors drawn by the graphics card (or by the processor without one), seasons,
> growth stages, branches edited by hand, bones for physics, the species library, engine packages for Unity, Godot and
> Unreal, an MCP server, and programs for Windows, macOS and Linux.
> Planned next: [Known limitations](#known-limitations).

A tree is a graph of nodes: a trunk, levels of branches, leaves, bark and leaf meshers, PBR materials and an output.
The graph is saved as one readable JSON file (`.askrgarden`). The same file always builds the same tree, from the
command line or from the editor, and exports to GLB/glTF, FBX, OBJ and USD with its textures (albedo, normal,
roughness, AO, height, opacity, translucency) and engine data (wind vertex data, LODs).

Works with **PBRGenerator**: point a material at a PBRGenerator `<prefix>_manifest.json` and every texture slot is
filled, with the right colour space and normal convention.

## Download

Each [release](https://github.com/SimStm/AskrGarden/releases) has installers for Windows
(`askrgarden-<v>-windows-x64-setup.exe`: Start menu entry, uninstaller, no administrator needed, `askrgarden-cli` on
the PATH) and macOS (`askrgarden-<v>-macos-arm64.dmg`: drag AskrGarden to Applications), plus a zip per system
(Windows x64, Linux x64, macOS Apple Silicon) to unzip anywhere, with `SHA256SUMS.txt`. No Python or Node needed.
The zips and the disk image carry an `add-to-path` script that puts `askrgarden-cli` on the PATH, and the zips a
short user README (`packaging/README.md`).

| Program | What it does |
| --- | --- |
| `askrgarden` (`askrgarden.exe`) | the editor in its own window (Edge or Chrome in app mode, else your browser); closing the window stops it |
| `askrgarden-cli` (`askrgarden-cli.exe`) | the command line: everything under [Command line](#command-line) |

The programs are not signed yet: Windows SmartScreen asks once (**More info > Run anyway**), and macOS needs a right
click > **Open** the first time. Trees, exports and settings live outside the program folder, so a new version can
replace the old folder.

## Quick start (from source)

Needs Python 3.12+ and, for the editor build, Node 24+. Everything installs inside the repository folder.

```powershell
py -3.13 -m venv .venv
.venv\Scripts\python -m pip install -r requirements.txt
.venv\Scripts\python -m pip install -r requirements-gpu.txt               # optional: impostors drawn by the graphics card
cd web; npm install; npm run build; cd ..
.\askrgarden-cli.cmd serve --open                                       # editor on http://127.0.0.1:8770
.\askrgarden-cli.cmd export samples\broadleaf.askrgarden -f glb -o out\oak   # or from the command line
.\askrgarden.cmd                                                 # the editor in its own window, as the released program
```

`askrgarden.cmd` / `askrgarden.sh` and `askrgarden-cli.cmd` / `askrgarden-cli.sh` run the same entry points as the
released programs. `treegen.cmd` / `treegen.sh` are old aliases of `askrgarden-cli`, kept for existing scripts.

## The editor

![The AskrGarden editor](docs/images/editor.png)

It looks and works like a desktop program, inside the browser (`serve --app` opens it in its own window, without
the browser's bars).

- **Menu bar and shortcuts:** File, Edit, View, Graph, Help. `Ctrl+K` opens the **command palette**: type what you
  want (a command, a panel, a recent file). `F1` lists every shortcut.
- **Welcome window:** a new tree, open, import or continue; ready trees and your recent projects. An automatic draft brings
  back a tree you had not saved.
- **Three workspaces**, on the keys `1`, `2` and `3`: **Model** (nodes and graph), **Materials** (maps, leaf cutouts, seasons)
  and **Wind** (conditions, gusts, the wind numbers of the tree, its skeleton). Each keeps its own panels.
- **Panels you arrange yourself:** Nodes (library), Graph, Preview, Properties, Problems. Drag a panel's tab to
  another place to split the screen or stack panels as tabs; drag the borders to resize; double-click a tab to
  maximise it. Dragging a border pushes the panels beside it instead of squeezing the nearest one; a
  tab dropped on the edge of the window takes that whole side. View → Layout has ready arrangements (default,
  large graph, classic, large preview, side by side, four previews), **Save
  layout as…** keeps your own under a name (a JSON file in `Documents/AskrGarden/layouts`, which you can also
  import and export), and
  **Add preview** opens another 3D view with its own angle, LOD and options. Your arrangement, theme and
  preferences are remembered in the browser.
- **Your trees live in your own folder:** by default `Documents/AskrGarden` (change it in Preferences → Files).
  **Save** asks the name, the kind (tree, bush, grass) and a **category** the first time (pick one or type a new
  one: it becomes a folder, as in `trees/tropical/`), then writes straight to that file; **Save as** and **Open from computer**
  reach any folder. Each save also adds a small picture to the file, which the gallery shows. The
  trees that come with the program are **Examples**: open one, change it, and Save makes your own copy (with its
  textures) in your folder.
- **Nodes:** drag a node to the graph, double-click it or press `+`. Each kind of node has its own icon, also in
  the right-click menu.
- **Graph:** ports are coloured by what they carry; a wrong link is refused. `Shift` + drag selects several nodes,
  which move, copy (`Ctrl+C` / `Ctrl+V`) and delete together. `L` arranges the graph automatically. A material node
  shows its texture. A node that does not reach the output only gets a yellow dashed border, so you can build a new
  part without breaking the tree.
- **Preview:** orbit with the mouse, or use the **axis gizmo** at the top right: click X, Y or Z to look from that
  side, drag it to turn. The default **Scene** look renders a ground surface, sun light and shadows under a sky
  gradient; the tree moves with the wind data exported for the engines. The bar over the
  view has menus for light, wind, season, what is shown and LOD. The sun and the wind can also be dragged in the scene. A
  human figure and a height ruler beside the tree show how tall it is. **Show** also draws one part of the surface at a time
  (color, normals, occlusion, UV, parts) or one wind channel the engine reads.
  The last LOD button is the **Impostor**: it bakes
  and shows the impostor (a few seconds), alone or side by side with the mesh; **Debug** adds small panels that follow the camera
  live: the dome of views with the camera on it, the atlas frames being blended, the nearest frame with its
  parallax shift, the overlap of the blended frames and the card's strips (also drawn as a wireframe in 3D). The
  bake is kept on disk: after an edit the old impostor stays on screen and **Bake impostor again** lights up.
- **Single branches by hand:** the **Branch** tool bends, turns, lengthens or hides one branch; **Draw** pulls a new one out of
  the bark. The rest of the tree stays procedural.
- **Properties:** the selected node, with a small info button beside each field that explains it, in Portuguese or
  English. Numbers can be constant, vary randomly (±) or follow a curve along the branch. Wrong values are flagged
  under the field. Texture fields show the image; **Browse** or drop a file from your computer (JPEG, PNG, WebP…),
  or pick one already in the project. **Import texture pack…** on a PBR material reads a `.pbrpack` (or
  a zip of a PBRGenerator set) and fills the whole node.
- **Open / New (`Ctrl+O`):** a gallery with a thumbnail of every saved tree, folders on the left, search by name;
  rename, duplicate, move and delete from there. The **Templates** tab starts a new tree from a preset or from the
  species library. **File → Abrir do computador…** (`Ctrl+Shift+O`) picks a `.askrgarden` with the operating
  system's own file dialog. **File → Importar…** opens the import dialog: **SpeedTree Modeler (.spm, .stt)** reads a
  SpeedTree Modeler project or `.stt` template with the system's file dialog, converts it with its materials,
  textures and embedded card meshes, and loads it as an editable tree (staged under `Imported/<name>/` in your
  library; the original file is not modified) with a notice of mapped and skipped generators
  (`knowledge/product/spm-import.md`).
- **Export (`Ctrl+E`):** choose the formats, with or without textures, and whether to **download** (one file, or a
  zip) or write to a folder you choose (default `Documents/AskrGarden/exports/<name>`); the folder picker uses the
  system's own dialog. Textures can go out as separate files or as **one atlas**; **vegetation cards** add a 1 to 4
  plane version of the plant; **SPM** writes a `.spm` project (a patched copy of the original when the tree
  came from a `.spm`, else a newly synthesized project), with **Update the original file** to overwrite the source
  `.spm` on purpose. *Copy CLI* gives the same export as a command.
- A thin bar under the title and a spinner in the status bar show when the tree is being rebuilt.

![Four previews at once](docs/images/editor-layout.png)

![The gallery](docs/images/gallery.png)

The editor and the command line share one pipeline: an export from the editor is byte-for-byte the CLI's.

## Export formats

| Format | What you get |
| --- | --- |
| `glb` / `gltf` | all LODs in one file (`<name>_LOD0`, `_LOD1`…), PBR textures, wind data; the reference output |
| `fbx` | binary FBX 7.4 from our own writer: all LODs (Unity builds an LOD Group from the `_LOD<n>` names), materials with texture links, wind data in vertex colours and UV sets 1–2 |
| `obj` | one `.obj` per LOD plus a `.mtl` (PBR keywords); no wind data |
| `usda` | one USD text file per LOD with `UsdPreviewSurface` materials; wind data as primvars |
| `spm` | `.spm` tree project: a patched copy of the original `.spm` when the tree was imported from one, else a newly synthesized project (experimental; `knowledge/product/spm-export.md`) |

**Impostor.** Turn on `impostor` in the Tree output node (`{"enabled": true}`) and the export adds an octahedral
impostor as the last LOD: `<name>_Impostor_BaseColor.png` and `<name>_Impostor_NormalDepth.png` atlases (8 × 8
views by default) and, in GLB/glTF, a 16-triangle card `<name>_LOD<n>_Impostor`. Far away, an engine shader
blends the three nearest views; plain viewers show one view. The bake runs on the CPU (about 10–25 s).
Details: [`knowledge/product/impostors.md`](knowledge/product/impostors.md).

![Mesh (left) and its impostor (right) in the editor](docs/images/impostor.png)

**One atlas.** `--atlas` (or "Single atlas" in the Export dialog) packs the maps of every material into one
texture set and remaps the UVs, so the tree needs one material and one draw call. Bark still tiles along the
stem. **Vegetation cards.** `--cards N` (1 to 4) also writes the plant drawn on crossed planes, with colour and
normal maps and a tiny mesh: one plane for a terrain detail texture or billboard, two for an X, three or four for
a star. Use it for grass, ground plants and far foliage in Unity, Unreal or Godot; `--cards-only` writes just
that. Details and limits: [`knowledge/product/export-options.md`](knowledge/product/export-options.md).

**Several trees.** `--variants sapling:1,young:2,mature:3,dead:1` (or "Several trees" in the Export dialog) writes several trees
of the project, each with its own seed, in size classes, and a `<name>_variants.json` with how much of each a forest needs
inside and at its edge. Details: [`knowledge/product/variants.md`](knowledge/product/variants.md). **Leaves as instances** (on
the tree output node) keeps each leaf shape once in GLB, glTF and USD:
[`knowledge/product/leaf-instances.md`](knowledge/product/leaf-instances.md).

Every export also writes `<name>_export.json` (files, LODs, materials, what each vertex channel means). Textures
are written beside the model, converted for the target (packed metallic/roughness for glTF, OpenGL normals).

```powershell
.\askrgarden-cli.cmd export my.askrgarden -f glb,fbx -o out\my       # several formats at once
.\askrgarden-cli.cmd import some_mesh.fbx                              # what a mesh or PBRGenerator manifest holds
.\askrgarden-cli.cmd import tree.spm -o out\tree.askrgarden          # SpeedTree .spm/.stt -> editable project
.\askrgarden-cli.cmd export out\tree.askrgarden -f spm -o out\tree   # .spm back (patched copy or new)
.\askrgarden-cli.cmd export out\tree.askrgarden -f spm --spm-write-back   # overwrite the original .spm
.\askrgarden-cli.cmd spm-patch tree.spm out\tree.askrgarden -o out\tree_edited.spm # edits back into a .spm
.\askrgarden-cli.cmd pack my.askrgarden                              # my.treegenz: the project + every file it uses
.\askrgarden-cli.cmd unpack my.treegenz -o shared\my                   # back to a folder
```

Plain viewers multiply the base colour by the vertex colours, where the wind data lives; turn `wind_data` off in
the Tree output node for a render or a viewer. `--fbx-via blender` makes the FBX with Blender instead, when it is
installed (not needed normally).

## Presets and the species library

`askrgarden-cli new out\my.askrgarden --preset <name>` (or the **Templates** tab of the gallery) starts from one of our
own sample trees; `samples\` holds each as a project, plus `broadleaf_textured` with real textures.

| Preset | What it is | LOD0 triangles |
| --- | --- | --- |
| `broadleaf` | deciduous tree, about 9 m, open crown | about 12k |
| `conifer` | spruce-like, whorled boughs, cross-card needles, about 13 m | about 17.5k |
| `birch` | slender, pale bark, light crown with hanging twigs, about 10.5 m | about 12.5k |
| `bush` | six stems from the ground, dense small leaves, about 2 m | about 5k |
| `colonized` | crown grown by space colonization inside an ellipsoid | about 18k |
| `fern` | L-system fern, paired leaflet cards (`fronds`) along every stem, about 1.2 m | about 5k |
| `grass_tuft` | six blades from the ground, paired leaflet cards along each blade, about 0.65 m | about 1k |
| `forked_oak` | oak-like tree: trunk divides into co-dominant limbs (`stem_fork`) before boughs and twigs, about 6.3 m | about 48k |

**Species library.** 41 more trees, each built only from the same nodes you can edit, sized from botanical
references. As presets they come with plain colours; `samples\library\<category>\` holds the same trees as projects
with PBR bark and leaf textures (open them from the gallery).

![The species library](docs/images/species.jpg)

| Category | Species (preset ids) |
| --- | --- |
| Broadleaf | `english_oak`, `mango`, `strangler_fig`, `baobab`, `jacaranda`, `yellow_ipe`, `acacia_umbrella`, `maple_autumn`, `cherry_blossom`, `weeping_willow`, `lombardy_poplar`, `silver_birch`, `olive`, `beech`, `rubber_tree_kapok`, `embauba`, `jabuticaba`, `eucalyptus` |
| Conifers | `norway_spruce`, `scots_pine`, `italian_stone_pine`, `italian_cypress`, `giant_sequoia`, `araucaria`, `cedar_of_lebanon`, `larch` |
| Palms | `coconut_palm`, `royal_palm`, `date_palm_small` |
| Swamp and dead | `bald_cypress`, `mangrove`, `dead_snag` |
| Shrubs and topiary | `round_boxwood_ball`, `square_hedge_block`, `cone_topiary`, `spiral_or_cloud_topiary`, `wild_bush`, `bamboo_clump` |
| Exotic shapes | `dragon_tree`, `banana_plant`, `joshua_tree` |

They range from a 1 m boxwood ball to a 75 m sequoia, 5k to 100k triangles at LOD0. The textures were generated
with an image model and turned into PBR sets with PBRGenerator (`scripts/make_library_textures.py`). Details and
the compromises of each species: [`knowledge/product/species-library.md`](knowledge/product/species-library.md).

## Build a tree, step by step

1. **Start** from a template (`Ctrl+O`, **Templates** tab), or open `samples\broadleaf.askrgarden`.
2. **Shape the trunk**: select the *Trunk* node; change length, base radius, lean and wobble. Set *Count* above 1
   for several stems (a bush).
3. **Add branch levels**: each *Branches* node grows on the stems of the node before it. Count, angle and length
   can be a constant, a constant ± variance, or a **curve** along the parent (longer at the base, shorter at the
   top gives a cone). For a crown that fills a shape, use *Volume* + *Space colonization* instead. *Stem fork*
   cuts a trunk or branch and grows several co-dominant limbs with continuous thickness (oaks, figs, acacias);
   *L-system* grows rule-based shapes (ferns, bushes, branching trees).
4. **Thickness**: *Radius rule* makes children thinner than parents (pipe model) and flares the base.
5. **Leaves**: *Leaves* places cards on the newest level (count, size, facing, clusters at the tips). *Fronds*
   places paired leaflet cards along stems for palms, ferns and grass blades (size and angle can follow a curve
   along the stem). In *Leaf mesher*, **Leaf shape** subdivides each card and folds it along the midrib, curls the
   tip, cups or twists it, with a little variation per leaf, so leaves stop looking like flat paper.
6. **Materials**: *PBR material* for bark and leaves; pick texture files or one PBRGenerator manifest (next
   section). *Bark mesher* and *Leaf mesher* turn the skeleton into meshes; both feed *Tree output*.
7. **Engine settings** in *Tree output*: LOD fractions (`[1, 0.5, 0.2]`), wind data, shadow proxies, impostor.
8. **Check** in the viewport: LODs, wireframe, skeleton, wind channels, **Impostor**. Change the seed (or re-roll a
   node) for a sibling tree with the same character.
9. **Save** (`Ctrl+S`) and **Export**; **Copy CLI** gives the same export as a command for build scripts.

## Textures and PBRGenerator

A *PBR material* node has one slot per map: base colour, opacity, normal, roughness, metallic, occlusion, height,
translucency, tint mask, emissive. Each slot records its colour space, channel and, for normals, the convention
(OpenGL or DirectX); nothing is guessed. Easiest route: point **PBRGenerator manifest** at a
`<prefix>_manifest.json` from the sibling PBRGenerator tool and every slot fills itself, with the tile size in
meters. Leaves use an **atlas** (several leaves in one texture); set the atlas cells in the leaf material and the
mix in *Leaves → atlas variants*. On export, maps are converted for the target (packed metallic/roughness for glTF,
OpenGL normals) and written beside the model. Details:
[`knowledge/product/textures-and-materials.md`](knowledge/product/textures-and-materials.md).

**Texture packs.** A `.pbrpack` is one file holding a PBRGenerator manifest, its maps and the material settings
(tile size, cutout, two-sided). Import it on a PBR material node (button, or drop the file on the node) and every
field is filled. `askrgarden-cli pack-textures <manifest>` makes one from an existing set; PBRGenerator will export them
directly (planned there).

**Make textures from the editor.** When PBrokkR is on this machine (the installed program or the PBRGenerator
checkout), the PBR material node has **Make with PBrokkR…**: pick a photo, height map or normal map, and the set is
generated and bound to the node. PBrokkR is found by itself (every PBrokkR 1.1.1+ run registers where it is, then the
PATH, the install folders and a sibling `PBRGenerator` folder); Preferences > Files or the `TREEGEN_PBRGEN` variable
may name the program folder or the source folder instead. Details:
[`knowledge/product/pbrokkr-integration.md`](knowledge/product/pbrokkr-integration.md).

## Engines: Unity, Godot, Unreal

AskrGarden ships a support package per engine in [`engine/`](engine/): shaders that read the exported wind data and
show the octahedral impostor, a scene wind control, and an importer that sets an exported tree up. Install one with
**File > Install engine support…** in the editor, or `askrgarden-cli engine-package <unity|godot|unreal> <folder>`
(`--zip` saves a zip instead). Details: [`knowledge/product/engine-packages.md`](knowledge/product/engine-packages.md).

### Unity

- Package `br.dev.sims.askrgarden.forest` ([`engine/unity`](engine/unity/README.md)), Unity 6 or newer:
  - **URP**: hand-written shaders "AskrGarden/Vegetation" (wind, cutout leaves, translucency, ORM map) and
    "AskrGarden/Impostor" (3 views blended with parallax, card cut to the silhouette, shadows);
  - **URP and HDRP**: Shader Graph versions of both ("AskrGarden/Graph/…"); used in a real scene
    with URP 17.6 and HDRP 17.6;
  - the **AskrWind** component (`GameObject > AskrGarden > Wind`): direction, strength, gusts, or a Wind Zone;
  - the importer: copy an export folder (model, `<name>_export.json`, textures) into `Assets/` and you get
    materials, the LOD Group with the impostor as the last level, and `<name>_Tree.prefab`.
- Export for Unity with **FBX** and the impostor: `askrgarden-cli export oak.askrgarden -f fbx -o out\oak --impostor`.
  GLB also works with glTFast (less checked).
- Without the package: FBX still imports with an LOD Group and base colour / normal maps; switch the leaf material
  to **Cutout**, enable **Mip Maps Preserve Coverage** on the leaf atlas, and the wind data waits for a shader.
- More: [`knowledge/product/unity-shaders.md`](knowledge/product/unity-shaders.md),
  [`knowledge/product/engine-data.md`](knowledge/product/engine-data.md).

### Godot 4 and Unreal 5

- Godot: addon [`engine/godot/addons/askrgarden`](engine/godot/README.md) (shaders, `AskrWind` node, GLB import
  script). Unreal: [`engine/unreal`](engine/unreal/README.md), a Python script that builds the materials from
  Custom-node HLSL.
- Both were written from the engines' documentation and **have not been run in the engines yet**; each README lists
  what to check.

## AI agents (MCP)

`askrgarden-cli mcp` starts a Model Context Protocol server on stdio, so an AI agent (Claude, Codex, Cursor, OpenCode,
Antigravity…) can do what the CLI and the editor do: create and edit graphs, validate, build, export, bake
impostors, convert SpeedTree `.spm`/`.stt` files, write `.spm` projects back, manage the library, install engine
packages. It only touches the
folders you allow (`--root`, `--library`, `--allow`). Client set-up for each harness is in the documentation site;
the tools are described in [`knowledge/product/mcp-server.md`](knowledge/product/mcp-server.md).

## Documentation site

The full manual (English and Portuguese, with pictures) is an Astro Starlight site in [`docs/site`](docs/site/README.md):

```powershell
cd docs/site; npm install --cache ../../.cache/npm; npm run docs:dev
```

## Command line

```powershell
.\askrgarden-cli.cmd new out\oak.askrgarden --preset broadleaf --seed 7   # a new project from a preset
.\askrgarden-cli.cmd validate out\oak.askrgarden                         # errors and warnings (--json for tools)
.\askrgarden-cli.cmd build out\oak.askrgarden                            # build and print stats, writes nothing
.\askrgarden-cli.cmd export out\oak.askrgarden -f glb,fbx -o out\oak     # glb, gltf, fbx, obj, usda; --all-formats
.\askrgarden-cli.cmd export out\oak.askrgarden --impostor                # also bake the impostor
.\askrgarden-cli.cmd export out\oak.askrgarden --no-textures             # geometry and plain materials only
.\askrgarden-cli.cmd export out\oak.askrgarden --atlas                   # one texture set for all materials
.\askrgarden-cli.cmd export out\oak.askrgarden --cards 2 --card-px 512   # plus crossed vegetation cards (--cards-only)
.\askrgarden-cli.cmd export out\oak.askrgarden --variants young:2,mature:3   # several trees in size classes
.\askrgarden-cli.cmd nodes                                                 # node types (--json: catalog with schemas)
.\askrgarden-cli.cmd import bark_manifest.json                             # what a mesh or PBRGenerator manifest holds
.\askrgarden-cli.cmd import bark.pbrpack --extract textures\bark           # what a texture pack holds; unpack it
.\askrgarden-cli.cmd import tree.spm -o out\tree.askrgarden              # SpeedTree .spm/.stt -> native project
.\askrgarden-cli.cmd import tree.spm --scale 0.3048                       # only print the conversion report
.\askrgarden-cli.cmd export out\tree.askrgarden -f spm --spm-write-back  # write edits back into the original .spm
.\askrgarden-cli.cmd spm-patch tree.spm out\tree.askrgarden -o out\edited.spm  # or a copy (--in-place overwrites)
.\askrgarden-cli.cmd pack-textures bark_manifest.json --kind bark          # make a .pbrpack from a texture set
.\askrgarden-cli.cmd export out\oak.askrgarden --cards 2 --card-back render   # cards with their own back picture
.\askrgarden-cli.cmd pack out\oak.askrgarden                             # .treegenz with every file it uses
.\askrgarden-cli.cmd unpack oak.treegenz -o shared\oak
.\askrgarden-cli.cmd serve --open                                          # the editor (--port, --root, --app, --library, --exit-when-closed)
.\askrgarden-cli.cmd engine-package unity D:\MyGame                        # install the Unity package (godot, unreal; --zip, --list)
.\askrgarden-cli.cmd mcp --root D:\trees                                   # MCP server for AI agents (--library, --allow)
.\askrgarden-cli.cmd pbrgen                                                # where PBrokkR is found (installed or source)
.\askrgarden-cli.cmd manifest                                              # Forge app contract: every tool as a feature
.\askrgarden-cli.cmd call list_presets --args "{}"                         # run one MCP tool, JSON in and out (@file.json)
```

On macOS / Linux use `./askrgarden-cli.sh` the same way. The released `askrgarden-cli` takes the same commands.

## Feedback

**Help > Leave your feedback** sends a note to the author: kind (bug, feature, …), 1 to 5 stars and comments, with
your name and e-mail. It is the only time AskrGarden talks to the internet, and only when you press **Send**
([details](knowledge/product/feedback.md)).

## Known limitations

- Engine packages: the Unity package is checked by automated compile and render runs on Unity 6000.0, 6000.6 and
  6000.7 with URP (Direct3D 12 and Vulkan) and on 6000.6 with HDRP, and used in one real scene; the GLB route and the wind motion are
  unchecked (`unity-wind-shader`). The Godot add-on is checked in Godot 4.8 with Forward+ only (`godot-shaders`); the
  Unreal scripts have never been run (`unreal-materials`). No grass mode in the vegetation shader yet.
- Unity: the forest renderer of the package (`AskrGpuForest`) works in URP with the hand-written shaders only, and
  changes meshes without a crossfade. LODs that dissolve instead of popping and a leaf flutter that holds in a storm
  exist only in the first game scene (`unity-forest-rendering`).
- The impostor card in FBX, OBJ and USD is checked in Unity through FBX only (`impostor-other-formats`).
- The impostor is exported only when **Export the impostor** is on in the tree output node or **Include
  impostor** is on in the export dialog (`--impostor` on the command line); the export says so when it is left
  out.
- The MCP server passes its own tests but has not been driven by each AI client yet (`mcp-server`). There is no
  public web version (`web-publication`). The programs are unsigned (the system warns on first start), have no
  update check, and the Linux and macOS builds are only tested by the release workflow, not opened on a desktop
  (`desktop-app`).
- SpeedTree files (`.spm` / `.stt`): the import keeps places, materials, textures, seasons, wind, LODs and collision capsules.
  Zone, Vine, Stitch and template helpers are skipped and reported, and a few random details differ. A new `.spm` is grown
  again by the program that opens it: the same recipe, not the same branches. Runtime exports (`.st`, `.st9`, `.stsdk`) are not
  read.
- Native operating-system file dialogs (open, import, export folder) are unit-tested on their helpers but have not
  been exercised from the packaged Windows/macOS/Linux program windows yet; when a dialog is unavailable the editor
  falls back to its own file dialog.
- Atlas export: mip levels above 2 mix neighbouring regions; the impostor stays a separate texture.
- Species library: some shapes are approximations (kapok buttresses, mangrove and fig roots, the cloud
  topiary is stacked pads, not a spiral); the bamboo clump and the oak are heavy (90k to 100k triangles) and topiaries take
  6 to 15 s to build.
- Bones are exported without joints, colliders or animation, and were checked in Unity only (`bone-export`). A season is
  one export; nothing blends between seasons in the engine (`seasons`).
- Generators: no growth simulation node yet (`growth-sim-node`); no variant batches (`variants-batch`), ray-tracing proxies (`rt-and-shadow-proxies`) or instanced
  assembly export (`assembly-export`).
- No photo reference yet: building a starting graph from tree photos and traced branches (`photo-reference`), with
  an optional CPU depth model for 3D limb directions (`photo-depth-lift`).
- Making textures with PBrokkR from the editor is tested with a stand-in program, not yet with the real PBrokkR
  (`pbrgen-integration`).
- `--fbx-via blender` is written but untested (Blender is not installed on the development machine).

## About the name

<img src="docs/brand/askrgarden-icon.png" alt="" width="128" align="right" />

In Norse myth, **Askr** was the first man, shaped by the gods from an ash tree found on the shore. **Garðr**, the
Old Norse word for an enclosed yard, gave us both *Asgard*, the home of the gods, and the English word *garden*.

AskrGarden is a garden where trees take shape: each species is grown from a graph of nodes, one decision at a time,
from the trunk to the last leaf.

Created by **Lucas Sims** ([sims.dev.br](https://sims.dev.br) · [github.com/simstm](https://github.com/simstm)).

The logo files live in [`docs/brand/`](docs/brand/): the tree icon, the wordmark and the full logo, each with a
`-dark` version (a thin light outline) for dark backgrounds. The originals are in `docs/brand/source/`;
`scripts/make_brand_assets.py` makes every size the editor uses (favicon, app icons, title bar, About).

## Read more

- How it works: [`knowledge/product/architecture.md`](knowledge/product/architecture.md)
- File format: [`knowledge/product/file-format.md`](knowledge/product/file-format.md)
- Nodes: [`knowledge/product/node-catalog.md`](knowledge/product/node-catalog.md)
- Textures and PBR: [`knowledge/product/textures-and-materials.md`](knowledge/product/textures-and-materials.md)
- Export and import: [`knowledge/product/export-and-import.md`](knowledge/product/export-and-import.md)
- Editor and its local server: [`knowledge/product/web-editor.md`](knowledge/product/web-editor.md)
- Engine data and Unity: [`knowledge/product/engine-data.md`](knowledge/product/engine-data.md)
- Engine packages: [`unity-shaders.md`](knowledge/product/unity-shaders.md),
  [`godot-shaders.md`](knowledge/product/godot-shaders.md),
  [`unreal-materials.md`](knowledge/product/unreal-materials.md),
  [`engine-packages.md`](knowledge/product/engine-packages.md)
- MCP server: [`knowledge/product/mcp-server.md`](knowledge/product/mcp-server.md)
- `.spm` files, import and export: [`knowledge/product/spm-import.md`](knowledge/product/spm-import.md) and
  [`knowledge/product/spm-export.md`](knowledge/product/spm-export.md)
- Impostors: [`knowledge/product/impostors.md`](knowledge/product/impostors.md)
- Species library: [`knowledge/product/species-library.md`](knowledge/product/species-library.md)

## Building and releasing

Build the programs locally (PyInstaller is a build-time dependency in `requirements-build.txt`; everything stays in
`.cache`):

```powershell
.venv\Scripts\python -m pip install -r requirements-build.txt
cd web; npm ci; npm run build; cd ..
$env:PYINSTALLER_CONFIG_DIR = "$PWD\.cache\pyinstaller"
.venv\Scripts\python -m PyInstaller --noconfirm --clean --distpath .cache\pyi-dist --workpath .cache\pyi-build packaging\askrgarden.spec
```

A release is made by GitHub Actions: **Actions > Release > Run workflow**, pick `patch`, `minor` or `major`. The
workflow decides the version from the tags, builds and tests on Windows, Linux and macOS, and only then commits
`Release vX.Y.Z`, tags it and publishes the installers (Inno Setup `.exe` from `packaging/askrgarden.iss`,
macOS `.dmg` of `AskrGarden.app`) and the zips with the CHANGELOG notes. Each installer is installed and checked on
its runner first. From a terminal:

```powershell
gh workflow run release.yml -f bump=minor
```

Details: [knowledge/product/desktop-release.md](knowledge/product/desktop-release.md).

## For contributors and agents

Start with [`AGENTS.md`](AGENTS.md). See [engine installation](engine/INSTALL.md).

See [contribution guidelines](CONTRIBUTING.md) and [private security reporting](SECURITY.md).

## License

Copyright © Lucas Sims. Licensed under [GNU GPL version 3 only](LICENSE).

The engine integrations under `engine/` are separately licensed under MIT. Keep the copyright and license notice with copies. See [engine/LICENSE.md](engine/LICENSE.md).
