# Formats compared

AskrGarden writes four formats with its own writers: nothing else to install. Every export also writes the textures beside the model and an [export manifest](./manifest) (`<name>_export.json`).

## TL;DR

1. Use **FBX** for Unity and Unreal, and **GLB** for Godot, the web and everything else.
2. Press `Ctrl+E`, pick the format and keep **Include textures** on.
3. Keep the textures and `<name>_export.json` beside the model.
4. Avoid **OBJ** when you need wind: it has no place for that data.

## Which one should I use? {#which}

| You want to… | Use |
| --- | --- |
| Unity with glTFast, Godot, three.js, a web viewer, or the most complete file | **GLB** (or glTF) |
| Unity with its default importer, or Unreal | **FBX** |
| A DCC tool or renderer that reads USD | **USD** (`.usda`) |
| A tool that reads nothing else | **OBJ** |

## What each format carries {#comparison}

| | GLB / glTF | FBX | OBJ + MTL | USD (`.usda`) |
| --- | --- | --- | --- | --- |
| Files | one `.glb` (or `.gltf` + `.bin`) | one `.fbx` | one `.obj` per LOD + one `.mtl` | one `.usda` per LOD |
| All LODs | in one file (`<name>_LOD0`, `_LOD1`…) | in one file; Unity builds an **LOD Group** | `<name>.obj`, `<name>_LOD1.obj`… | `<name>.usda`, `<name>_LOD1.usda`… |
| Base colour, alpha | yes | yes | yes | yes |
| Normal map | yes (OpenGL) | yes | yes (`norm`) | yes |
| Roughness / metallic | packed into one map | linked as files | `map_Pr`, `map_Pm` | yes |
| Occlusion | yes | written, not linked | — | yes |
| Height | written, listed in `extras` | written | `disp` | `displacement` |
| Translucency | written, listed in `extras` | written | — | — |
| **Wind data** | `COLOR_0`, `TEXCOORD_1`, `TEXCOORD_2` | vertex colours + UV sets 1–2 | **no** | primvars |
| Impostor atlases | yes | yes | yes | yes |
| Impostor card | yes | yes | yes (*) | yes (*) |
| Extra tree data | `extras.treegen` | — | — | — |

(*) Implemented, not yet checked in an engine (roadmap `impostor-other-formats`). The FBX card is checked in Unity.

All formats are in meters, Y up (FBX: Y up, 1 unit = 1 m). glTF is the reference output: the others are checked against it by reading each file back with independent loaders.

## GLB and glTF {#gltf}

- One mesh per LOD, one primitive per material. Leaves use `alphaMode: MASK`, `alphaCutoff` and `doubleSided`.
- Bark tiling is baked into the UVs, so no texture-transform extension is needed.
- What glTF has no place for (LOD switch sizes, wind channel meanings, height and translucency textures) goes into `extras.treegen`.
- `glb` is one binary file; `gltf` is JSON + `.bin` + textures.

## FBX {#fbx}

- Binary FBX 7.4 from AskrGarden's own writer: no Autodesk SDK, no Blender.
- A root object `<name>` with one model per LOD, `<name>_LOD<n>`: the names Unity turns into an LOD Group.
- Bark and leaves are two materials of one mesh per LOD (two submeshes in Unity).
- Materials link base colour (with alpha for cut-out leaves), normal, roughness and metallic files; the textures sit beside the FBX. The occlusion and translucency maps go there too, for the [Unity](../engines/unity-package) and Unreal packages.
- `--fbx-via blender` makes the FBX with Blender instead, when Blender is installed. Checked with Blender 5.3; bones and the impostor card are left out.

## OBJ {#obj}

A fallback for tools that read nothing else: one `.obj` per LOD sharing one `.mtl` with PBR keywords. OBJ has no vertex colours and no second UV set, so there is **no wind data**.

## USD {#usd}

A text `.usda` per LOD with `UsdPreviewSurface` materials and the wind data as primvars, `upAxis = "Y"`, `metersPerUnit = 1`. No `usd-core` dependency. USDZ is not written.

## What is not exported {#not-exported}

- **Animation clips** and physics joints. The skeleton itself can be: see [Bones](./bones).
- A tree as a base mesh plus instanced leaf clusters (roadmap `assembly-export`).

## Importing meshes {#import}

AskrGarden also **reads** GLB, glTF, OBJ and binary FBX, to bring a mesh into a [Mesh input](../nodes/mesh-input.md) node (a custom leaf card, a fruit, a reference model). An imported tree stays a mesh: it does not become an editable graph.

```powershell
.\askrgarden-cli.cmd import some_mesh.fbx     # what a mesh holds
```

A SpeedTree file (`.spm`, `.stt`) is different: it becomes an editable tree. See [Bring in a SpeedTree file](../tutorials/3-import-spm).

## Troubleshooting

| What you see | Why | Fix |
| --- | --- | --- |
| The bark of an OBJ is dark in Blender | Blender reads its normal map as sRGB | Set that image to *Non-Color* |
| There is no wind | The format is OBJ | Export GLB, FBX or USD |
| No occlusion or translucency in an FBX | The format has no place for them; the files are beside it | Assign them by hand, or use the package of the engine |
| Bones or the impostor card are missing | `--fbx-via blender` leaves them out | Use the FBX of AskrGarden |

## Related

- [The export dialog](dialog.md)
- [The export manifest](manifest.md)
- [Unity](../engines/unity.md)
- [Godot](../engines/godot.md)
- [Unreal Engine](../engines/unreal.md)
