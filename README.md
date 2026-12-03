# TreeGenerator (treegen)

**Node-based tree generator for game engines and render: a command line and a local web editor with a live 3D
preview.**

> Status (2026-12-03): first version. Working: the core, the CLI, the web editor, PBR textures, export to GLB/glTF,
> FBX, OBJ and USD, import of GLB/glTF/OBJ/FBX meshes, LODs with wind data, octahedral impostors, five presets.
> Planned next: [Known limitations](#known-limitations) and `knowledge/roadmap/README.md`.

A tree is a graph of nodes: a trunk, levels of branches, leaves, bark and leaf meshers, PBR materials and an output.
The graph is saved as one readable JSON file (`.treegen.json`). The same file always builds the same tree, from the
command line or from the editor, and exports to GLB/glTF, FBX, OBJ and USD with its textures (albedo, normal,
roughness, AO, height, opacity, translucency) and engine data (wind vertex data, LODs).

Works with **PBRGenerator**: point a material at a PBRGenerator `<prefix>_manifest.json` and every texture slot is
filled, with the right colour space and normal convention.

## Quick start

Needs Python 3.12+ and, for the editor build, Node 22+. Everything installs inside the repository folder.

```powershell
py -3.13 -m venv .venv
.venv\Scripts\python -m pip install -r requirements.txt
cd web; npm install; npm run build; cd ..
.\treegen.cmd serve --open                                       # editor on http://127.0.0.1:8770
.\treegen.cmd export samples\broadleaf.treegen.json -f glb -o out\oak   # or from the command line
```

## The editor

![The TreeGenerator editor](docs/images/editor.png)

- **Left:** the node library. Drag a node to the graph, double-click it or press `+`.
- **Centre:** the graph. Ports are coloured by what they carry; a wrong link is refused. A node that does not reach
  the output only gets a yellow dashed border, so you can build a new part without breaking the tree.
- **Right, top:** the live preview. Orbit with the mouse; switch LOD, wireframe, skeleton, or the vertex data view
  (shows the wind channels the engine reads). Pick **Impostor** in the LOD list to bake and view the impostor
  (a few seconds), alone or side by side with the mesh.
- **Right, bottom:** the inspector of the selected node, with help in Portuguese or English (`PT/EN` button).
  Numbers can be constant, vary randomly (±) or follow a curve along the branch.
- **Top bar:** open a project or start from a preset, Save (Ctrl+S), Save as, undo/redo (Ctrl+Z / Ctrl+Y), seed and
  re-roll, Export (GLB, glTF, FBX, OBJ, USD), Copy CLI (the same export as a command).

The editor and the command line share one pipeline: an export from the editor is byte-for-byte the CLI's.

## Export formats

| Format | What you get |
| --- | --- |
| `glb` / `gltf` | all LODs in one file (`<name>_LOD0`, `_LOD1`…), PBR textures, wind data; the reference output |
| `fbx` | binary FBX 7.4 from our own writer: all LODs (Unity builds an LOD Group from the `_LOD<n>` names), materials with texture links, wind data in vertex colours and UV sets 1–2 |
| `obj` | one `.obj` per LOD plus a `.mtl` (PBR keywords); no wind data |
| `usda` | one USD text file per LOD with `UsdPreviewSurface` materials; wind data as primvars |

**Impostor.** Turn on `impostor` in the Tree output node (`{"enabled": true}`) and the export adds an octahedral
impostor as the last LOD: `<name>_Impostor_BaseColor.png` and `<name>_Impostor_NormalDepth.png` atlases (8 × 8
views by default) and, in GLB/glTF, a 16-triangle card `<name>_LOD<n>_Impostor`. Far away, an engine shader
blends the three nearest views; plain viewers show one view. The bake runs on the CPU (about 10–25 s).
Details: [`knowledge/product/impostors.md`](knowledge/product/impostors.md).

![Mesh (left) and its impostor (right) in the editor](docs/images/impostor.png)

Every export also writes `<name>_export.json` (files, LODs, materials, what each vertex channel means). Textures
are written beside the model, converted for the target (packed metallic/roughness for glTF, OpenGL normals).

```powershell
.\treegen.cmd export my.treegen.json -f glb,fbx -o out\my       # several formats at once
.\treegen.cmd import some_mesh.fbx                              # what a mesh or PBRGenerator manifest holds
.\treegen.cmd pack my.treegen.json                              # my.treegenz: the project + every file it uses
.\treegen.cmd unpack my.treegenz -o shared\my                   # back to a folder
```

Plain viewers multiply the base colour by the vertex colours, where the wind data lives; turn `wind_data` off in
the Tree output node for a render or a viewer. `--fbx-via blender` makes the FBX with Blender instead, when it is
installed (not needed normally).

## Presets

`treegen new out\my.treegen.json --preset <name>` (or **New** in the editor) starts from one of our own sample trees;
`samples\` holds each as a project, plus `broadleaf_textured` with real textures.

| Preset | What it is | LOD0 triangles |
| --- | --- | --- |
| `broadleaf` | deciduous tree, about 9 m, open crown | about 12k |
| `conifer` | spruce-like, whorled boughs, cross-card needles, about 13 m | about 17.5k |
| `birch` | slender, pale bark, light crown with hanging twigs, about 10.5 m | about 12.5k |
| `bush` | six stems from the ground, dense small leaves, about 2 m | about 5k |
| `colonized` | crown grown by space colonization inside an ellipsoid | about 18k |

## Build a tree, step by step

1. **Start** from a preset (top bar, **New**), or open `samples\broadleaf.treegen.json`.
2. **Shape the trunk**: select the *Trunk* node; change length, base radius, lean and wobble. Set *Count* above 1
   for several stems (a bush).
3. **Add branch levels**: each *Branches* node grows on the stems of the node before it. Count, angle and length
   can be a constant, a constant ± variance, or a **curve** along the parent (longer at the base, shorter at the
   top gives a cone). For a crown that fills a shape, use *Volume* + *Space colonization* instead.
4. **Thickness**: *Radius rule* makes children thinner than parents (pipe model) and flares the base.
5. **Leaves**: *Leaves* places cards on the newest level (count, size, facing, clusters at the tips).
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

## Unity

- **FBX** (default importer): file scale 1, an LOD Group from the `_LOD<n>` names, bark and leaves as two
  submeshes, base colour and normal maps linked. Switch the leaf material to **Cutout** (alpha cutoff = the leaf
  `alpha_cutoff`) or use a foliage shader; assign roughness/AO yourself.
- **GLB** with glTFast: the same LODs as children, full PBR, wind data in `color`, `uv1`, `uv2`.
- Leaf atlas texture: enable **Mip Maps Preserve Coverage** with the alpha cutoff, so leaves do not thin out far
  away.
- Wind data needs a shader that reads it (reference URP shader planned, roadmap `unity-wind-shader`); the impostor
  atlases need an impostor shader (same item).
- More: [`knowledge/product/engine-data.md`](knowledge/product/engine-data.md).

## Command line

```powershell
.\treegen.cmd new out\oak.treegen.json --preset broadleaf --seed 7   # a new project from a preset
.\treegen.cmd validate out\oak.treegen.json                         # errors and warnings (--json for tools)
.\treegen.cmd build out\oak.treegen.json                            # build and print stats, writes nothing
.\treegen.cmd export out\oak.treegen.json -f glb,fbx -o out\oak     # glb, gltf, fbx, obj, usda; --all-formats
.\treegen.cmd export out\oak.treegen.json --impostor                # also bake the impostor
.\treegen.cmd nodes                                                 # node types (--json: catalog with schemas)
.\treegen.cmd import bark_manifest.json                             # what a mesh or PBRGenerator manifest holds
.\treegen.cmd pack out\oak.treegen.json                             # .treegenz with every file it uses
.\treegen.cmd unpack oak.treegenz -o shared\oak
.\treegen.cmd serve --open                                          # the editor (--port, --root)
```

On macOS / Linux use `./treegen.sh` the same way.

## Known limitations

- The impostor card is in GLB/glTF only; FBX, OBJ and USD get its atlases but no card yet
  (roadmap `impostor-other-formats`).
- No Unity shader ships yet for the wind data and the impostor (`unity-wind-shader`).
- No MCP server, desktop app or public web version yet (`mcp-server`, `desktop-app`, `web-publication`).
- Generators: no L-system or growth simulation nodes yet (`lsystem-node`, `growth-sim-node`); no bones export
  (`bone-export`), seasons (`seasons`), variant batches (`variants-batch`), ray-tracing proxies
  (`rt-and-shadow-proxies`) or instanced assembly export (`assembly-export`).
- No photo reference yet: building a starting graph from tree photos and traced branches (`photo-reference`), with
  an optional CPU depth model for 3D limb directions (`photo-depth-lift`).
- PBRGenerator is not called from the editor; make the textures there and point a material at the manifest
  (`pbrgen-integration`).
- `--fbx-via blender` is written but untested (Blender is not installed on the development machine).

## Read more

- How it works: [`knowledge/product/architecture.md`](knowledge/product/architecture.md)
- File format: [`knowledge/product/file-format.md`](knowledge/product/file-format.md)
- Nodes: [`knowledge/product/node-catalog.md`](knowledge/product/node-catalog.md)
- Textures and PBR: [`knowledge/product/textures-and-materials.md`](knowledge/product/textures-and-materials.md)
- Export and import: [`knowledge/product/export-and-import.md`](knowledge/product/export-and-import.md)
- Editor and its local server: [`knowledge/product/web-editor.md`](knowledge/product/web-editor.md)
- Engine data and Unity: [`knowledge/product/engine-data.md`](knowledge/product/engine-data.md)
- Impostors: [`knowledge/product/impostors.md`](knowledge/product/impostors.md)
- Research and sources: [`knowledge/research/`](knowledge/research/README.md)

## For contributors and agents

Start with [`AGENTS.md`](AGENTS.md).
