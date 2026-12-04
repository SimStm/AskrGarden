# AskrGarden for Unreal Engine 5

Wind, two-sided translucent leaves and the octahedral impostor for trees exported by `treegen`. Unreal materials are
binary assets, so this folder ships **text**: HLSL for Custom nodes and a Python editor script that builds the
materials. **Nothing here has been run in Unreal.** Read "Not validated" before relying on it.

```
engine/unreal/
  AskrVegetation.ush        wind (formula set B4), pivot decode, albedo/AO/subsurface helpers
  AskrImpostor.ush          impostor: grid maths, card placement (vertex), frame blend + parallax (pixel)
  askr_build_materials.py   builds MPC_AskrWind, M_AskrBark, M_AskrLeaves, M_AskrImpostor, and per-tree instances
  askr_wind_controller.py   sets the wind Material Parameter Collection from Python (editor)
```

## Install and run

1. Export the tree: `askrgarden-cli export oak.treegen.json -f fbx -o out/oak --impostor` (FBX is the checked route: Unity
   imports it with LODs; the card becomes the last `_LOD<n>`). Keep `oak_export.json`, the textures and the
   `oak_Impostor_*.png` files together.
2. Enable **Python Editor Script Plugin** (Edit > Plugins), restart if asked.
3. Run the script from the editor's Output Log (Cmd): `py "<repo>/engine/unreal/askr_build_materials.py"`.
   It copies the two `.ush` files to `<Project>/Shaders/`, creates `/Game/AskrGarden/MPC_AskrWind`, `M_AskrBark`,
   `M_AskrLeaves`, `M_AskrImpostor`. **Restart the editor once** after the first run: the Custom nodes include
   `/Project/AskrVegetation.ush`, and Unreal maps the project's `Shaders` folder only at startup (a forum report for 5.6
   says no C++ module is needed; with an older engine you may need a small module that calls
   `AddShaderSourceDirectoryMapping("/Project", ...)`). Materials show shader compile errors until then.
4. Import the mesh: drag `oak.fbx` into `/Game/AskrGarden/Trees/oak/`. Import options: **Import Mesh LODs** on,
   **Vertex Color Import Option: Replace** (keep the file's colours), **Normal Import Method: Import Normals**, *Build
   Nanite* off, **Convert Scene** and **Convert Scene Unit** on (metres to centimetres). Then in the Static Mesh editor,
   Build Settings: **Use Full Precision UVs** on (pivots are metres in UV channels; half-float UVs lose them).
5. Run the script again for the tree:
   `py "<repo>/engine/unreal/askr_build_materials.py" --sidecar "D:/out/oak/oak_export.json" --source fbx`
   It imports the textures next to the sidecar, makes `MI_oak_bark`, `MI_oak_leaves`, `MI_oak_Impostor`, sets the
   parameters from the sidecar (tree height, cutoff, translucency, roughness, impostor grid, centre, radius, strips),
   and, if the static mesh is at `/Game/AskrGarden/Trees/oak/oak`, sets the material slots by name and the LOD screen
   sizes. The atlases and strips image get no mips, lossless compression, linear colour; the strips image uses a point
   filter.

## Wind

The materials read the collection `MPC_AskrWind` (metres, same names as Unity and Godot):
`WindDir` (vector, x/y on the ground plane), `WindStrength` 0.5, `GustScale` 40, `GustSpeed` 6, `GustAmount` 0.5,
`FadeStart` 60, `FadeEnd` 120. Per material: `SwayAmp` 3 deg, `SwayFreq` 0.25, `BranchAmp` 12 deg, `BranchFreq` 0.6,
`FlutterAmp` 0.03 m, `FlutterFreq` 2.5, `TreeHeight` (sidecar `height_m`). Set `FadeEnd` to the impostor switch
distance so the impostor never pops. Layers are switched off by setting their amplitude to 0.

- Editor: `import askr_wind_controller as w; w.set_wind(direction_deg=20, strength=0.6)` (Python console).
- Game: a Blueprint recipe. Create `BP_AskrWind` (Actor), variables `DirectionDeg`, `Strength`, `GustScale`,
  `GustSpeed`, `GustAmount`, `FadeStart`, `FadeEnd`. Event Tick: `Set Scalar Parameter Value` (Collection =
  `MPC_AskrWind`, one node per scalar name above) and `Set Vector Parameter Value` for `WindDir` with
  `(Cos(DirectionDeg), Sin(DirectionDeg), 0, 0)` (degrees converted with `Degrees To Radians`). Place one in the level.
  Optional pulse: `Strength * (1 + Pulse * Sin(2 pi * Hz * GameTime))`, clamped 0..1.

The wind is World Position Offset only: normals are not rotated, no wind velocity is written, there are no debug
views. On the static mesh component, `world_position_offset_disable_distance` can stop the evaluation far away; set
the material's **Max World Position Offset Displacement** if the tree gets culled while swaying.

## Materials

- `M_AskrBark`: opaque, BaseColor / Normal / RoughnessMap (R channel) / Tint / Roughness / Specular / vertex AO.
- `M_AskrLeaves`: **Two Sided Foliage**, Masked (clip 0.5, overridden per instance from the sidecar), Dithered LOD
  Transition on, Subsurface Color from albedo x translucency map x `Translucency`. Colour variation per instance
  (`InstanceVariation`, a PerInstanceRandom node) and `Tint`.
- AO: the baked crown AO of `COLOR_0.a` into the AO input (`AOStrength`). With **Nanite** the voxel path overwrites vertex
  alpha, so keep Nanite off for these meshes.
- `M_AskrImpostor`: Masked, two sided, a world-space normal output (Tangent Space Normal off). Parameters: the three
  atlas textures, `Grid`, `HemiFlag`, `FramePx`, `Centre`, `Radius`, `CardStrips`, `Strips` (8/4/2/1), `Quality` (0 = 3
  frames + parallax, 1 = 3 frames, 2 = nearest), `CardMargin`, `Roughness`. The maths is a port of
  `web/src/impostor.ts` (frame order k = j * grid + i, three-frame weights, virtual projection with the 0.05 clamp,
  one parallax step, coverage-weighted blend) with the strip cut of the Godot port done in World Position Offset.

## Axis, units and UV channels

- The tree is baked **Y up, metres, right-handed**. Unreal is **Z up, centimetres, left-handed**. The FBX importer
  converts positions and normals, but **UV channels are not converted**: the pivots (`UV1.xy` = pivot x, y; `UV2.x` =
  pivot z; `UV2.y` = level) stay in tree axes and metres. The materials therefore carry `AxisX/Y/Z` (the Unreal local
  direction of each tree axis) and `UnitScale` (local units per metre, 100 after a centimetre import), set on every
  instance by the script from `AXES` (`--source fbx|gltf`). The values are **guesses** (below).
- UV channels: Unreal numbers them from 0, so FBX UV set 2 and 3 of Unity's naming are `TexCoord[1]` and `TexCoord[2]`
  here; glTF `TEXCOORD_1` and `TEXCOORD_2` are the same indices. `COLOR_0` becomes the vertex colour (`COLOR_0.a` = AO).
- Impostor card: `TexCoord[0]` = atlas cell (0,0) with the v nudge, `TexCoord[1]` = card-local (u, v from the top). Keep
  UV channel 1 on the card (FBX UV set `treegen_card_uv`).
- Object scale: uniform only. World positions are single precision in the Custom nodes: far from the world origin the
  wind jitters (large worlds / LWC are not handled).
- glTF/GLB route: Interchange's glTF importer is **not** checked (does it keep `COLOR_0` and UV channels 1 and 2? does it
  build LODs from the node names?). Prefer FBX.

## What was taken from documentation and not run

Material API (UE 5.x Python): `MaterialEditingLibrary.create_material_expression`, `connect_material_expressions`,
`connect_material_property`, `layout_material_expressions`, `recompile_material`,
`set_material_instance_scalar/vector/texture_parameter_value`, `update_material_instance` (signatures read in the 5.6
Python API page); `MaterialExpressionCustom` properties `code`, `output_type`, `inputs`, `additional_outputs`,
`include_file_paths`, `description` (listed on the 5.6 page; the `CustomInput.input_name` and `CustomOutput` field
names and the enum values are from memory). Everything else (`AssetToolsHelpers.create_asset`, factories,
`MaterialExpression*` class and property names, `MaterialParameterCollection` structs, `AssetImportTask`,
`StaticMeshEditorSubsystem.set_lod_screen_sizes`, `StaticMesh.static_materials`, `KismetMaterialLibrary` calls) is from
memory of the API.

## Not validated

Nothing was seen running. Check, in this order:

1. **Script runs.** Look at the Output Log for Python tracebacks and `AskrGarden:` warnings; each unverified call
   prints a warning and the script continues. Likely failures: enum names (`MaterialVectorCoordTransformSource`,
   `MaterialShadingModel.MSM_TWO_SIDED_FOLIAGE`, `CustomMaterialOutputType.CMOT_FLOAT3`), struct classes
   (`CustomInput`, `CustomOutput`, `CollectionScalarParameter`), the Transform node's input pin name `Input`, the main
   output name of a Custom node with additional outputs (`""` assumed), the VertexColor outputs (`""` = RGB, `"A"`), and
   the engine texture paths used as defaults (`/Engine/EngineResources/WhiteSquareTexture`,
   `/Engine/EngineMaterials/DefaultNormal`).
2. **Includes.** Open `M_AskrLeaves`: no `Can't open include file "/Project/AskrVegetation.ush"`. If it appears, the
   `Shaders` folder is not mapped (restart; or add the mapping module; or paste the `.ush` functions into the Custom
   nodes by hand: the nodes' bodies are one `return Askr...(...)` call).
3. **Pivot axes.** Show `PivotRel` (or temporarily drive Base Color with `AskrPivotLocal`): a branch must rotate about its
   own base. If branches swing about the wrong point, edit `AxisX/Y/Z` and `UnitScale` on the instance (they are plain
   vector and scalar parameters). `AXES["fbx"]` assumes the importer maps (x, y, z) to (x, z, y); `AXES["gltf"]` is a pure
   guess. Also confirm 1 m became 100 uu.
4. **Wind direction, fade, scale.** Rotation direction (Up x Wind), `ScaleRef`, fade at `FadeEnd`, behaviour at object
   scale other than 1, jitter far from the origin, shadows moving.
5. **Leaves.** Two Sided Foliage with the subsurface colour, masked cutoff, dithered LOD transition with TAA, the
   alpha cutoff instance override.
6. **Impostor.** Compare with the editor: frame order, parallax direction, strip cut (also with `Strips` 4/2/1 and the
   qualities), the `Load` of the strips texture in a vertex-stage Custom node, whether `<Name>Sampler` exists for the
   texture-object inputs, the world-space normal, mask edges; textures lossless with the point filter on the strips image.
   Card tangent winding does not matter (two sided).
7. **Mesh assignment.** Slot names (the FBX material names), LOD screen sizes (Unity's `screen_size` is where a LOD
   ends; Unreal's list is where each starts and is relative to the bounds, so the numbers are only a starting point) and
   that the FBX card really imported as the last LOD.
8. **Performance** and `Nanite` are not looked at.

## Known gaps

No Pivot Painter data, no Nanite foliage profile, no motion-vector handling for wind beyond Unreal's default, no
normal rotation, no interaction, no hashed alpha, no parent-attachment term of B4 (check for separating branches at
large amplitudes), the impostor has no translucency and casts a shadow as a plain card.
