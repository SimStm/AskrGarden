# AskrGarden for Godot 4

Shaders, a wind node and an import helper for trees exported by `treegen`: wind from the vertex data, two-sided
translucent leaves, and the octahedral impostor as the last LOD. Written for Godot 4.3 or newer (4.7 docs were
used). **Nothing here has been run in Godot**: read "Not validated" before relying on it.

## What is in the box

```
engine/godot/addons/askrgarden/
  plugin.cfg, plugin.gd            editor plugin: creates the wind Shader Globals, fixes impostor texture import
  askr_wind.gdshaderinc            the wind maths (formula set B4 of knowledge/research/vegetation-shaders.md)
  askr_vegetation_body.gdshaderinc shared body of the three vegetation shaders
  askr_vegetation.gdshader         leaves: alpha scissor, two-sided, backlight, wind
  askr_vegetation_a2c.gdshader     the same with alpha-to-coverage (needs MSAA)
  askr_bark.gdshader               bark / wood: opaque, wind
  askr_impostor.gdshader           octahedral impostor (3 frames + parallax, per-view strips)
  askr_wind.gd                     node: sets the global wind parameters (artificial wind)
  askr_import.gd                   EditorScenePostImport: materials, LOD visibility ranges, impostor card
  askr_builder.gd                  shared code of the import helper
  askr_fix_scene.gd                EditorScript fallback for an already imported scene
```

## Install

1. Export a tree with the impostor and wind data, as a GLB:
   `askrgarden-cli export oak.treegen.json -f glb -o out/oak --impostor`. Keep `oak_export.json` and the
   `oak_Impostor_*.png` files next to `oak.glb`.
2. Copy `engine/godot/addons/askrgarden/` into your project as `res://addons/askrgarden/`.
3. Project Settings > Plugins: enable **AskrGarden**. It adds the Shader Globals below to the project settings (it
   saves `project.godot`). If you prefer to do it by hand: Project Settings > Shader Globals, add exactly these names
   and types (names are case-sensitive; the shaders fail to compile without them):

   | Name | Type | Default |
   | --- | --- | --- |
   | `askr_wind_dir` | vec2 | (1, 0) |
   | `askr_wind_strength` | float | 0.5 |
   | `askr_gust_scale` | float | 40 |
   | `askr_gust_speed` | float | 6 |
   | `askr_gust_amount` | float | 0.5 |
   | `askr_fade_start` | float | 60 |
   | `askr_fade_end` | float | 120 |

   The Unity and Unreal ports use the same set (`_WindDir`, `_WindStrength`, ... and the Unreal Material Parameter
   Collection `MPC_AskrWind`).
4. Copy the GLB, the sidecar and the three impostor PNGs into the project. In the import dock select `oak.glb`, set
   **Import Script > Path** to `res://addons/askrgarden/askr_import.gd`, and **Reimport**.
   Output panel: `AskrGarden: processed N mesh nodes of oak.`
5. Add an `AskrWind` node to the level (Add Node > AskrWind). In the editor it also drives the viewport. Set
   `fade_end` to the distance where the impostor takes over.

Nothing else is needed per tree: the helper reads the sidecar and sets everything below.

## What the import helper does

- Replaces each surface material by a `ShaderMaterial`: `bark` (opaque shaders), `leaves` (the leaf shader, cutoff and
  translucency from the sidecar), the impostor material (atlases, strips texture, grid, hemi/full, frame size, centre,
  radius, card strips). Textures come from the importer's own material, and then from the files listed in the
  sidecar `textures` (translucency, tint mask, roughness) when they sit beside the GLB.
- Reads `_LOD<n>` from the node names and sets `visibility_range_begin/end` (and 8% margins, fade mode Disabled).
  Distances come from the suggested screen sizes in the sidecar: `d = height_m / (2 * screen * tan(fov / 2))` with
  a 75 degree vertical FOV (`FOV_DEG` in `askr_builder.gd`). The impostor is the last level, switched off at its own
  `screen_size`. Godot has **no dithered LOD cross-fade**: levels switch with hysteresis, so the wind fades to zero
  before the switch (set `fade_end`).
- Shadow proxies (`_LOD<n>_Shadow...`) become shadows-only; the LOD meshes of that level stop casting.
- The impostor card gets `extra_cull_margin` and a `custom_aabb` (its vertex shader moves it).
- The plugin edits the `.import` files of `*_Impostor_*.png` (lossless, no mip maps, no alpha-border fix, no VRAM
  switch) and re-imports them. They are data: strip bounds, normals and depth.

## Vegetation shaders

Material parameters (groups in the inspector): surface (base colour, textures, roughness, specular, `ao_strength`),
leaves (`alpha_cutoff`, `face_camera_normal`, translucency texture and strength, tint mask, per-tree value variation),
wind (layer switches, `tree_height`, `sway_amp` 3 deg, `sway_freq` 0.25 Hz, `branch_amp` 12 deg, `branch_freq`
0.6 Hz, `flutter_amp` 0.03 m, `flutter_freq` 2.5 Hz, `rotate_normals`), debug (flutter weight, phase, bend weight,
level, vertex AO). Defaults are the B4 values.

- Vertex data as Godot receives it from a GLB: `COLOR` = COLOR_0 (r flutter, g phase, b bend, a AO), `UV2` =
  TEXCOORD_1 (pivot x, y), `CUSTOM0.xy` = TEXCOORD_2 (pivot z, level). `CUSTOM0` is read in `vertex()` only.
- Layers, in this order: flutter (displacement along the normal), branch bend (rotation about the pivot), main sway
  (rotation about the tree base). Fade: sway and bend fade between `askr_fade_start` and `askr_fade_end`, flutter over
  half that range, measured from the object origin to the camera.
- Everything is computed in world space and brought back to model space with `transpose(mat3(MODEL_MATRIX)) / s^2`,
  so the tree object must have a **uniform scale**. Instancing (MultiMesh) works: the origin is `MODEL_MATRIX[3]`.
- AO from `COLOR.a` goes into ambient light only (`AO`, `AO_LIGHT_AFFECT = 0`). Leaves use `BACKLIGHT` for
  translucency (Godot's cheap subsurface stand-in), tinted by albedo and the translucency map.
- Alpha: scissor by default. `askr_vegetation_a2c.gdshader` uses `alpha_to_coverage` with `ALPHA_ANTIALIASING_EDGE`;
  swap the shader on the leaf material if the project uses MSAA. Use coverage-preserving mips: in the import dock the
  albedo texture needs Mipmaps > Generate; Godot has no coverage-preservation option, so far leaves can thin out.

## Impostor shader

Port of `web/src/impostor.ts`: `askr_grid_dir`, `askr_encode_dir`, three-frame weights `1 - max(t)`, `|t.x - t.y|`,
`min(t)`, virtual projection with the 0.05 divisor clamp, one parallax step `uv += off * (0.5 - depth)`, coverage
weighted blend, alpha test 0.5, same frame order (frame k = j * grid + i, cell column i and row j from the top).
It lights the blended baked normal with the scene's lights (`NORMAL`, `ALBEDO`, `BACKLIGHT`), so it receives
shadows and reacts to the sun. The card is a billboard in model space; in the vertex stage each strip edge moves to
the union of the strip bounds of the three frames that can show (`texelFetch` of `*_Impostor_Strips.png`), widened by
1/32 and by half the sine of their roll (full width above about 14 degrees), cut by the silhouette circle. Parameters:

- `quality`: 0 = 3 frames + parallax, 1 = 3 frames, 2 = nearest frame (the strip cut follows).
- `strips`: 8, 4, 2 or 1; merges neighbouring rows (collapses the others to zero height). It is only a vertex-side
  saving (see the research brief: negligible gain); it exists as requested.
- `card_margin` (1.15): card size relative to the capture sphere; `roughness`, `backlight`, `show_frames` (debug).

Per tier, use the material per LOD distance yourself if wanted (e.g. quality 2 on a second material for far trees).

## Axis, units, UV and channel conventions

- glTF and Godot are both +Y up, metres, right-handed: no conversion of positions or pivots.
- glTF UV origin is the top left and Godot's too: no V flip (the strip row maths relies on v from the top).
- glTF channel mapping (from `gltf_document.cpp`, read on master): `TEXCOORD_0` to `UV`, `TEXCOORD_1` to `UV2`,
  `COLOR_0` to `COLOR`, `TEXCOORD_2` to `CUSTOM0.xy`.
- Normal maps: OpenGL convention (+Y up), which is also Godot's. A texture recorded as `directx` in the sidecar is not
  flipped by this helper.
- `COLOR_0` is used as data, never as albedo. The importer's vertex-colour tint is gone because the `ShaderMaterial`
  replaces its material.
- `TIME` rolls over every 3600 s by default (Project Settings > Rendering > Limits > Time): the wind phase jumps once
  then. Raise the rollover for long sessions.

## Not validated

Not one of these files has been run, compiled or even opened in Godot (not installed here). Syntax was checked
against the 4.x docs only. First checks, in order:

1. **Shaders compile.** Open `askr_vegetation.gdshader`, `askr_bark.gdshader`, `askr_vegetation_a2c.gdshader` and
   `askr_impostor.gdshader` and read the shader editor errors. Highest risk: the shared body is an `#include`d
   `.gdshaderinc` that holds `vertex()` and `fragment()` and uniforms (the docs only show helper functions; the
   preprocessor is textual, so it should work). Fallback: paste the body into the `.gdshader` files. Also check
   `global uniform` inside an include, `varying flat`, `textureSize` in A2C, `group_uniforms` with `hint_enum`.
2. **Shader Globals** exist after enabling the plugin (the `project.godot` entry format
   `shader_globals/<name>={"type": ..., "value": ...}` is from memory) and `RenderingServer.global_shader_parameter_get_list`
   / `_add` signatures.
3. **Vertex data arrives intact.** Debug view "Flutter weight", "Bend weight", "Level" show gradients; "Phase" varies
   per stem. Check that `CUSTOM0` is filled (the Compatibility renderer is unchecked), that mesh compression does not
   quantise pivots in `UV2` (metre-sized values; if branches jitter or jump, disable compression for the mesh), whether
   `COLOR` is stored linear or converted to sRGB (a forum claim says converted; the code read did not show it), and
   that tangents exist for the normal map.
4. **Wind looks right.** Branch rotation direction, whether children separate from their parent at larger amplitudes
   (the parent-attachment term of B4 is not implemented), the fade at `askr_fade_end`, and that shadows move too.
   `CAMERA_POSITION_WORLD` in the shadow pass may be the light, making the fade differ there.
5. **Import helper.** The post-import script runs on `ImporterMeshInstance3D`; that class having
   `visibility_range_*`, `cast_shadow`, `extra_cull_margin` and `custom_aabb` is unverified. Missing ones are skipped
   with a message; run `askr_fix_scene.gd` on the finished scene then. Check the node names really carry `_LOD<n>`,
   the material names are `bark` / `leaves`, and the impostor `lod` key and `screen_size` in the sidecar.
   `EditorInterface.get_resource_filesystem().resources_reimported` and the `.import` parameter names are from memory.
6. **Impostor.** Compare with the editor viewport: frame order and orientation, parallax direction, the strip cut
   (turn `strips` and `quality` and look for clipped edges, especially close up: the cut uses the frames of the view
   from the card centre while the fragment picks frames per pixel), v-from-top assumption of the card UV nudge
   (`row = floor(v * grid * 8)`), 8-bit rounding of the strips PNG (decoded with `round(x * 32) / 32`), the
   `inverse(MODEL_MATRIX)` in the vertex stage, billboarding in the shadow pass, and that the atlases are lossless
   after the plugin edited their `.import` files.
7. **Performance** (vertex texture fetches, instancing with a MultiMesh) is not measured.

## Known gaps

No dithered cross-fade, no interaction (pushers), no hashed alpha, no depth write for the impostor (as decided in the
research brief), no Compatibility-renderer check, no FBX path test (FBX through Godot's importer is not recommended:
use the GLB).
