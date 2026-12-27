# Godot

AskrGarden has an add-on for Godot 4.3 or newer: it makes the materials, sets the LOD distances and moves the tree with the wind.

## TL;DR

1. Export the tree as **GLB** with the impostor on.
2. Install the add-on with **File > Install engine support…** and enable it in **Project Settings > Plugins**.
3. Copy the GLB, `<name>_export.json` and the impostor pictures into the project.
4. Set **Import Script > Path** to `res://addons/askrgarden/askr_import.gd` and click **Reimport**.
5. Add an **AskrWind** node to the level.

## Get the add-on {#get}

[Install from GitHub and update by version](https://github.com/SimStm/AskrGarden/blob/main/engine/INSTALL.md)

For releases with separate packages, get `AskrGarden-Godot-X.Y.Z.zip` matching the exporter version. The integration uses the MIT license.

::: tip Checked in Godot 4.8
Run on 2026-12-23 with the Forward+ renderer on Windows: plugin, import script, shaders, LOD switches, impostor, wind and bones. Not checked: the Mobile and Compatibility renderers, MultiMesh and performance. Under a strong sun the impostor is lighter than the last mesh. The list is in `engine/godot/README.md`.
:::

## Which format {#format}

Use **GLB**. Godot 4 imports glTF natively: every LOD as a child mesh, PBR materials, cut-out leaves (`MASK`) and two-sided leaf materials. glTF and Godot are both +Y up, metres and right-handed, so positions and wind pivots need no conversion. FBX through Godot's importer is not recommended.

## The AskrGarden add-on {#addon}

`engine/godot/addons/askrgarden/` holds, for Godot 4.3 or newer:

| File | Does |
| --- | --- |
| `askr_vegetation.gdshader` | leaves: alpha scissor, two-sided, backlight translucency, wind |
| `askr_vegetation_a2c.gdshader` | the same with alpha-to-coverage (needs MSAA) |
| `askr_bark.gdshader` | bark: opaque, same wind |
| `askr_impostor.gdshader` | the octahedral impostor as the last LOD |
| `askr_wind.gd` | the `AskrWind` node: sets the global wind values |
| `plugin.cfg`, `plugin.gd` | the editor plugin: creates the wind Shader Globals, keeps the impostor images lossless |
| `askr_import.gd` | the import script: materials, LOD visibility ranges and the impostor card, from `<name>_export.json` |
| `askr_fix_scene.gd` | the same as an EditorScript, for a scene that is already imported |

## Install {#install}

1. Export the tree as GLB with its impostor:

   ```sh
   askrgarden-cli export oak.askrgarden -f glb -o out/oak --impostor
   ```

   Keep `oak_export.json` and the `oak_Impostor_*.png` files next to `oak.glb`.
2. Install the add-on into your Godot project (the folder with `project.godot`): in the editor, **File > Install engine support…** and choose Godot, or `askrgarden-cli engine-package godot D:/Projects/MyGame`. It lands in `res://addons/askrgarden/`. Copying `engine/godot/addons/askrgarden/` there by hand does the same.
3. **Project Settings > Plugins**: enable **AskrGarden**. It adds the wind Shader Globals ([names and defaults](./shaders#wind-globals)) to the project settings.
4. Copy the GLB, the sidecar and the impostor PNGs into the project. In the Import dock select `oak.glb`, set **Import Script > Path** to `res://addons/askrgarden/askr_import.gd` and click **Reimport**. The Output panel says `AskrGarden: processed N mesh nodes of oak.`
5. Add an **AskrWind** node to the level. Set its `fade_end` to the distance where the impostor takes over.

## What the import script sets {#import}

- Each surface gets a `ShaderMaterial`: `bark`, `leaves` (cutoff and translucency from the sidecar) or the impostor material (atlases, strips image, grid, frame size, centre, radius).
- `_LOD<n>` nodes get visibility ranges computed from the suggested screen sizes in the sidecar (75° vertical field of view assumed). Godot has no dithered LOD cross-fade: levels switch with a margin, so the wind fades to zero before the switch.
- Shadow proxies become shadow-only meshes.
- The impostor images are re-imported lossless and without mipmaps: they are data, not pictures.

## Things to know {#notes}

- **Normals.** AskrGarden writes OpenGL normal maps (+Y), which is Godot's convention: nothing to flip.
- **Uniform scale.** The wind is computed in world space and brought back to the object, so scale each tree uniformly. MultiMesh instancing works.
- **Vertex colours** are wind data, never colour. The add-on's materials read them as data; a standard material that uses vertex colour as albedo would tint the tree.
- **Time rollover.** Godot's `TIME` wraps every 3600 s by default, so the wind phase jumps once an hour. Raise the rollover in Project Settings > Rendering > Limits > Time for long sessions.
- **Grass and small plants.** [Vegetation cards](../export/atlas-and-cards#cards) are a light alternative to a full mesh in a `MultiMeshInstance3D`.

## Known gaps {#gaps}

No dithered cross-fade, no interaction with characters, no hashed alpha, no depth write for the impostor, and the Compatibility renderer is not checked.

## Troubleshooting

| What you see | Why | Fix |
| --- | --- | --- |
| The tree is tinted | A standard material uses the wind data as a colour | Import it with the script of the add-on |
| The tree does not move | There is no **AskrWind** node, or the plugin is off | Add the node and enable **AskrGarden** in the plugins |
| The wind stops when the impostor appears | The wind fades out before the switch | Set `fade_end` to the distance of the impostor |
| The wind jumps once an hour | `TIME` starts again every 3600 s | Raise the rollover in **Project Settings > Rendering > Limits > Time** |

## Related

- [Engine shaders](shaders.md)
- [Impostors](../building/impostors.md)
- [Formats compared](../export/index.md)
