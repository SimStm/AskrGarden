---
type: Concept
title: Godot 4 shaders, wind node and import helper
description: What ships in engine/godot (vegetation and impostor shaders, wind node, plugin, import helper), how to install it, its parameters and limits. Written from the docs, not yet run in Godot.
tags: [product, godot, shader, wind, impostors, engine]
---

# Godot 4 shaders, wind node and import helper

Source: `engine/godot/` (user guide: `engine/godot/README.md`). Maths: formula set B4 and the impostor brief B5 of
`knowledge/research/vegetation-shaders.md`, vertex data of `engine-data.md`, impostor data of `impostors.md`.
**Status: in validation.** The files were written from the Godot 4 documentation and have not been compiled or run
(roadmap `godot-shaders`); the README's "Not validated" section is the checklist.

## What ships (`engine/godot/addons/askrgarden/`)

| File | Role |
| --- | --- |
| `askr_wind.gdshaderinc` | global wind uniforms and `askr_wind()`: flutter, branch bend about the pivot, main sway, distance fade |
| `askr_vegetation_body.gdshaderinc` | shared body (uniforms, `vertex()`, `fragment()`) of the next three |
| `askr_vegetation.gdshader` | leaves: alpha scissor, two-sided, BACKLIGHT translucency, vertex AO, tint, debug views |
| `askr_vegetation_a2c.gdshader` | leaves with `alpha_to_coverage` (needs MSAA) |
| `askr_bark.gdshader` | bark: opaque, same wind |
| `askr_impostor.gdshader` | octahedral impostor, port of `web/src/impostor.ts`, per-view strip cut in the vertex stage |
| `askr_wind.gd` | `AskrWind` node (`@tool`): sets the global parameters from artificial wind values |
| `plugin.cfg`, `plugin.gd` | creates the Shader Globals; keeps `*_Impostor_*.png` lossless and mip-less |
| `askr_import.gd`, `askr_builder.gd`, `askr_fix_scene.gd` | post-import helper reading `<name>_export.json`; EditorScript fallback |

## Install

Copy the folder to `res://addons/askrgarden/`, enable the plugin, set **Import Script** of the GLB to
`askr_import.gd`, place an `AskrWind` node. Export with `askrgarden-cli export -f glb --impostor` and keep the sidecar and the
impostor PNGs beside the GLB.

## Contract

- **Vertex data** as Godot receives a GLB: `COLOR` = `COLOR_0` (r flutter, g phase, b bend, a AO), `UV2` = `TEXCOORD_1`
  (pivot x, y), `CUSTOM0.xy` = `TEXCOORD_2` (pivot z, level). No axis or V conversion (both are Y up, V from the top).
- **Global shader parameters** (Project Settings > Shader Globals): `askr_wind_dir` (vec2), `askr_wind_strength`,
  `askr_gust_scale` (m), `askr_gust_speed` (m/s), `askr_gust_amount`, `askr_fade_start`, `askr_fade_end` (m). Same set
  and defaults as the Unity globals and the Unreal `MPC_AskrWind`.
- **Material parameters** (B4 defaults): `sway_amp` 3 deg, `sway_freq` 0.25, `branch_amp` 12 deg, `branch_freq` 0.6,
  `flutter_amp` 0.03 m, `flutter_freq` 2.5, `branch_independence` 0.35, `leaf_twist` 0 m (all taken from the export's
  `wind.profile` by the import helper), `tree_height` (= `height_m`), `rotate_normals` off; leaves: `alpha_cutoff`,
  `translucency`, `face_camera_normal`, tint mask, `instance_variation`; `ao_strength`; `debug_view`.
- **Impostor parameters**: `grid`, `hemi`, `frame_px`, `centre`, `radius`, `card_strips` (from the sidecar), `quality`
  (3 frames + parallax / 3 frames / nearest), `strips` (8/4/2/1), `card_margin`, `roughness`, `backlight`, `show_frames`.
- **Import helper**: materials by name (`bark`, `leaves`, `<name>_impostor`), `visibility_range_begin/end` from the
  sidecar `screen_size` values (`d = height_m / (2 s tan(fov/2))`, 75 degree FOV, 8% margins, hysteresis only), the
  impostor as the last level, shadow proxies as shadows-only.

## Limits

Uniform object scale only (world displacement is brought back with `transpose(mat3) / s^2`); no dithered LOD
cross-fade (Godot has none: the wind fades out before the switch); `TIME` rolls over every 3600 s; no parent-attachment
term, hashed alpha, interaction or depth write for the impostor; the impostor's strip cut uses the frames of the view
from the card centre while the fragment stage picks frames per pixel (close-up edge clipping possible); the Compatibility
renderer and the FBX route are unchecked; all of it unrun.
