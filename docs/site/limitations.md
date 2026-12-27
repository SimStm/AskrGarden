# Limitations and roadmap

This page lists what it cannot do yet and what is planned. The name in brackets is the short name of the planned work.

## TL;DR

1. **Unity** is the most tested engine. **Godot** was checked in 4.8 with Forward+. The **Unreal** scripts have never been run.
2. The desktop programs are unsigned, so the system warns on the first start.
3. Bones come without animation or physics joints.
4. Before you rely on something, look for it in the lists below.

## Known limitations {#limitations}

### Engines {#engines}

- **Engine packages are not fully validated.** The Unity package is checked by automated compile and render runs on Unity 6000.0, 6000.6 and 6000.7 with URP (Direct3D 12 and Vulkan) and on 6000.6 with HDRP, and used in one real scene; the GLB route and the wind motion are unchecked (`unity-wind-shader`). The Godot add-on is checked in Godot 4.8 with Forward+ only (`godot-shaders`); the Unreal scripts have never been run (`unreal-materials`). No grass mode in the vegetation shader yet. See [Engine shaders](./engines/shaders).
- **The impostor card in FBX, OBJ and USD** is checked in Unity through FBX only (`impostor-other-formats`).
- The impostor is exported only when it is switched on (node, dialog or `--impostor`).
- No AskrGarden export has been checked in Unreal.

### Tree shapes {#shapes}

- No growth-simulation node yet (`growth-sim-node`). [Age](./building/modifiers#age) shows a finished tree when it was younger.
- A few random details of an [imported SpeedTree file](./tutorials/3-import-spm) differ from the original.
- Some species are approximations: kapok buttresses, mangrove and fig roots, the cloud topiary. The bamboo clump and the oak are heavy (90k to 100k triangles) and topiaries take several seconds to build.

### Export {#export}

- [Bones](./export/bones) come without animation or physics joints, and were checked in Unity only.
- A season is its own export; nothing blends from one to the next ([Seasons](./building/seasons)).
- No ray-tracing proxies (`rt-and-shadow-proxies`). [Leaves as instances](./export/variants#instances) come in GLB, glTF and USD only.
- Single atlas: mip levels above about 2 mix neighbouring regions; the impostor stays a separate texture.
- `--fbx-via blender` leaves out the bones and the impostor card.
- Blender opens the normal map of an OBJ as sRGB and the bark looks dark: set the image to *Non-Color*.

### Programs {#programs}

- The [desktop programs](./desktop) are unsigned (the system warns on first start) and have no update check; the Linux and macOS builds are tested by the release workflow but not yet opened on a desktop (`desktop-app`). No public web version (`web-publication`).
- The MCP server for AI agents ([MCP](./mcp/)) passes its own tests but has not been driven by each AI client yet (`mcp-server`).
- Making textures with PBrokkR from the editor is tested with a stand-in program, not yet with the real PBrokkR (`pbrgen-integration`).
- No photo reference yet: a starting graph from tree photos (`photo-reference`), with an optional depth model (`photo-depth-lift`).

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

## Related

- [Engine shaders](engines/shaders.md)
- [Formats compared](export/index.md)
- [The desktop programs](desktop.md)
