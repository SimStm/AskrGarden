---
type: Concept
title: Textures and PBR materials
description: Material slots, colour spaces, normal conventions, bark and leaf UV rules, how each export format receives the maps, and the PBRGenerator hand-off.
tags: [product, materials, textures, pbr, pbrgenerator]
---

# Textures and PBR materials

A tree usually has two materials: **bark** (tiling textures on tubes) and **leaves** (cutout cards from an atlas).
Both are `pbr_material` nodes connected to a mesher (`node-catalog.md`).

## Slots

| Slot | Colour space | Content | Bark | Leaves |
| --- | --- | --- | --- | --- |
| `base_color` | sRGB | albedo, no lighting baked in | yes | yes (RGB), with alpha |
| `opacity` | linear | coverage, white = solid; used when the alpha is not in `base_color` | — | yes |
| `normal` | linear | tangent-space normal, `n * 0.5 + 0.5`; **convention recorded** (`opengl` +Y or `directx` −Y) | yes | yes |
| `roughness` | linear | 1 = rough. A gloss/smoothness map is accepted with `invert: true` | yes | yes |
| `metallic` | linear | almost always absent (factor 0) | rare | — |
| `occlusion` | linear | ambient occlusion, white = open | yes | optional |
| `height` | linear | white = high; 16-bit kept as is | yes | — |
| `translucency` | sRGB | light passing through the leaf (colour × amount) | — | yes |
| `tint_mask` | linear | where per-instance colour variation applies (white = full tint) | optional | optional |
| `emissive` | sRGB | rare | — | — |

Each slot is `{"path", "color_space", "channel"}`; `channel` picks one channel out of a packed file
(`"r"`, `"g"`, `"b"`, `"a"`), so a Unity mask map or an ORM texture can feed several slots without splitting it.

Rules:

- **Colour data is sRGB; everything else is linear.** The importer guesses from the slot and from a PBRGenerator
  manifest when there is one; the user can override.
- **The normal convention travels with the texture.** Internally every normal is OpenGL (+Y, green up: glTF, Unity,
  Blender, three.js). A DirectX normal is flipped (`G = 1 - G`) when it is written into a format or engine that wants
  OpenGL, and the reverse for Unreal. Never guessed silently: it comes from the manifest, the slot setting, or a
  file-name hint (`_N_DX`, `_dx`) shown as a warning.
- **Paths are relative** to the project file. Textures are referenced, not copied, until an export or a bundle.

## Bark mapping (tubes)

Goal: the same texel density everywhere on the tree, no stretching on thin twigs, no visible repeats.

- `u` goes around the stem, `v` along it. The ring has a duplicated seam vertex (u = 0 and u = tiles).
- **Tiles around** = `round(circumference × texel_density / texture_width)`, at least 1, fixed per stem from its base
  radius (an integer, so the seam never shows a cut). `uv_tiles_around` may also be a fixed integer.
- **`v` advances by world length** divided by the world height of one tile, so the bark keeps its aspect ratio; as the
  stem tapers, the tile count around stays the same and the texture compresses slightly around, which reads as
  natural.
- **Per-stem offset**: a random `u`/`v` offset from the stem's seed hides repetition between neighbours
  (`uv_offset_jitter`).
- **Junctions**: a child tube starts slightly inside its parent; `junction_blend` writes a vertex alpha ramp over the
  first part of the child so an engine shader can fade it into the parent bark.
- Research: `knowledge/research/market-tools.md` (bark UV approaches), `knowledge/research/generation-algorithms.md`.

## Leaves (cards and atlas)

- A leaf texture is an **atlas**: several leaves or twig sprigs in one image, each a rectangle in UV space with an
  optional pivot point (where the stem attaches). The `leaves` node picks an `atlas_variant` per card by weight.
- Alpha cutout: `alpha_mode: "mask"` and `alpha_cutoff` (0.5 default), `double_sided: true`.
- When TreeGenerator writes a leaf atlas (export copy), it **dilates the colour** into the transparent area (no dark
  halos when mips blend), keeps a ~1 px feathered alpha edge (better alpha-to-coverage), and can write a
  premultiplied variant. Leaves vanishing with distance is fixed in the engine: coverage-preserving mips, hashed or
  alpha-to-coverage alpha (`knowledge/research/industry-talks-second-pass.md`).
- **Crown normals**: `leaf_mesher.normals = "crown"` blends each card's normal toward the direction from the crown's
  centre (an ellipsoid fitted to the foliage), so the canopy shades as one soft volume instead of many flat cards
  (`knowledge/research/realtime-rendering.md`).
- Translucency: glTF has no extension that glTFast or three.js read, so the texture is copied and listed in
  `extras.treegen`; for Unity the reference shader reads it (`engine-data.md`).

## How each format receives the maps

| Slot | glTF / GLB | FBX | USD (UsdPreviewSurface) | OBJ + MTL |
| --- | --- | --- | --- | --- |
| `base_color` (+ alpha) | `baseColorTexture`, `alphaMode` | DiffuseColor (+ TransparentColor) | `diffuseColor`, `opacity` | `map_Kd`, `map_d` |
| `normal` | `normalTexture` (OpenGL) | NormalMap | `normal` (OpenGL, scale/bias set) | `norm` (+ `map_Bump`) |
| `roughness`, `metallic` | packed into one `metallicRoughnessTexture` (G rough, B metal) on export | custom properties + texture references | `roughness`, `metallic` | `map_Pr`, `map_Pm` |
| `occlusion` | `occlusionTexture` (R) | custom property | `occlusion` | — |
| `height` | not in glTF: copied beside the file and listed in `extras.treegen.textures` | custom property | `displacement` | `disp` |
| `translucency` | copied, listed in `extras.treegen.textures` with `translucency_factor` (no extension: `KHR_materials_diffuse_transmission` is not read by glTFast or three.js, see the 2026-12-03 research addenda) | custom property | — | — |

When a format has no slot for a map, the texture is still copied and listed in the export manifest
(`<name>_export.json`), so an engine import script can wire it. The Unity notes in `README.md` give the URP Lit
mapping (Base Map, Normal Map, Metallic/Smoothness from 1 − roughness, Occlusion, Height Map).

## Working with PBRGenerator

PBRGenerator (sibling repo `pbr-generator`) makes tileable PBR sets from one photo or height and writes
`<prefix>_manifest.json` beside the maps (map, file, channels, bit depth, colour space, normal convention).

Bark, the usual flow:

1. In PBRGenerator, make the bark set with the **`standalone`** profile, so TreeGenerator receives loose maps
   (height, normal, AO, roughness, albedo) and does the packing itself for each export target.
2. In TreeGenerator, set the bark `pbr_material` node's `pbrgen_manifest` to that `<prefix>_manifest.json` (or drop
   the manifest on the node in the editor). Every slot is filled from the manifest rows, with colour spaces and the
   normal convention taken from it, never guessed.
   Manifest rows win in file order with the first match per slot, so a loose `roughness` map beats the
   `1-roughness` channel of a packed MaskMap in the same set. Maps a tree material has no slot for (`curvature`,
   `cavity`) are skipped quietly; an unknown map name gives a warning. An explicit slot on the node always wins over
   the manifest (the sample `samples/broadleaf_textured.treegen.json` adds a bark albedo this way, because the
   PBRGenerator set was made from a height only).
3. Engine-profile exports of PBRGenerator (`unity_urp`, `unity_hdrp`, `unreal`, `godot`) are also understood: packed
   channels map to slots through the manifest's `channels` description.

No UV transform extension is written: bark tiling is baked into the UVs from `tile_size_m`, so
`KHR_texture_transform` is not needed.

Leaves: PBRGenerator makes tileable maps, not cut-out atlases. Use it for the normal/roughness of a leaf atlas whose
albedo and alpha come from the user's image (PBRGenerator's tiling pass off), then point the `opacity` slot at the
atlas alpha.

Later (roadmap `pbrgen-integration`): call PBRGenerator from the editor ("make bark from photo") through its CLI or
Python API, located with the `TREEGEN_PBRGEN` setting.

## Atlas and vegetation-card exports

`Material.wrap` (`repeat`, `clamp` or empty = auto: clamp for cutouts, repeat otherwise) tells the glTF and USD writers
which sampler to use; the atlas material sets `repeat`. Merging every material into one texture set, and exporting a
plant as textured planes for grass and foliage, are described in [`export-options.md`](./export-options.md).
