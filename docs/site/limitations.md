# Limitations and roadmap

AskrGarden is at its first version (December 2026). This page lists what it cannot do yet and what is planned. Each
item names its roadmap entry in the repository (`knowledge/roadmap/`).

## Known limitations {#limitations}

### Engines {#engines}

- **Engine packages are not fully validated.** The Unity package is checked by automated compile and render runs on
  Unity 6000.6 / URP 17.6, not yet in a real project; its HDRP target is only compiled, and the GLB route and the
  wind motion are unchecked (`unity-impostor-shader`, `unity-wind-shader`). The Godot add-on and the Unreal scripts
  have never been run in those engines (`godot-shaders`, `unreal-materials`). No grass mode in the vegetation shader
  yet. See [Engine shaders](./engines/shaders).
- **The impostor card in FBX, OBJ and USD** is checked in Unity through FBX only (`impostor-other-formats`).
- The impostor is exported only when it is switched on (node, dialog or `--impostor`).
- No AskrGarden export has been checked in Unreal or Godot.

### Tree shapes {#shapes}

- A stem cannot fork into several equal limbs yet (`stem-fork`); wide crowns use several branch levels instead.
- A branch cannot be reshaped by dragging it in the 3D preview (`stem-hand-edit`); shape comes from the nodes.
- No L-system or growth-simulation nodes yet (`lsystem-node`, `growth-sim-node`).
- Some species are approximations: araucaria, kapok buttresses, mangrove and fig roots, the cloud topiary. The weeping
  willow is heavy (about 100k triangles) and topiaries take several seconds to build.

### Export {#export}

- No bones export (`bone-export`), seasons (`seasons`), variant batches (`variants-batch`), ray-tracing proxies
  (`rt-and-shadow-proxies`) or instanced assembly export (`assembly-export`).
- Single atlas: mip levels above about 2 mix neighbouring regions; the impostor stays a separate texture.
- `--fbx-via blender` is written but untested.

### Programs {#programs}

- The [desktop programs](./desktop) are unsigned (the system warns on first start) and have no update check; the
  Linux and macOS builds are tested by the release workflow but not yet opened on a desktop (`desktop-app`). No public web version
  (`web-publication`).
- The MCP server for AI agents ([MCP](./mcp/)) passes its own tests but has not been driven by each AI client yet
  (`mcp-server`).
- Making textures with PBrokkR from the editor is tested with a stand-in program, not yet with the real PBrokkR
  (`pbrgen-integration`).
- No photo reference yet: a starting graph from tree photos (`photo-reference`), with an optional depth model
  (`photo-depth-lift`).

## Done in the first version {#done}

| Roadmap item | What it gave |
| --- | --- |
| `core-graph-and-format` | the project file, the node registry, the graph evaluator, the command line |
| `skeleton-generators` | trunk, branches, space colonization, volumes, modifiers |
| `mesh-and-glb` | bark and leaf meshes, GLB/glTF |
| `pbr-materials` | the PBR material node and the PBRGenerator hand-off |
| `web-editor` | the local server and the editor |
| `formats-obj-usd-fbx` | OBJ, USD and FBX export; glTF, OBJ and FBX import |
| `engine-data-and-lods` | wind data, the LOD chain, crown normals and AO |
| `impostor-lod` | the octahedral impostor |
| `presets-and-docs` | sample trees and the first user guide |
| `vegetation-shader-research` | the shared wind and impostor formulas of the engine shaders |
