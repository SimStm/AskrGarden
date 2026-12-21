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

One file instead of a folder: a `.pbrpack` bundles the manifest, the maps and the material parameters (tile size, alpha,
atlas): see "Texture pack" below. The editor imports it from the material's inspector (**Import texture pack…**) or by
dropping it on the material node.

## Make textures with PBRGenerator

The editor can run PBRGenerator (product name PBrokkR) for you: **Make with PBrokkR…** under the material's manifest
field makes the set from a photo and binds it like an imported pack. It is located by the saved setting, the
`TREEGEN_PBRGEN` environment variable, the Forge apps registry, the PATH, the install folders or a sibling folder
(the installed program or a checkout), and run as a child process. Details, routes and limits:
`pbrokkr-integration.md`.

## Texture pack (`.pbrpack`)

One file from PBRGenerator that fills a `pbr_material` node in one step: the maps, the manifest and the few material
parameters a manifest does not carry. Reader, writer and limits: `treegen/texpack.py`. The PBRGenerator side is the
roadmap item `texture-pack-export` of that repository (it holds a copy of this section).

**Container.** A zip (any `.zip` reader opens it), extension `.pbrpack`, **flat** (or inside one top folder, which is
stripped): `<prefix>_manifest.json`, every PNG it lists, and `pbrpack.json`. Writers sort the entries, fix the time
stamps to 1980-01-01 and write no extra attributes, so the same set gives the same bytes. Readers refuse: names that
are absolute, contain `..`, a drive letter or control characters, sub-folders, links, any member that is not `.png`
or `.json` (OS clutter such as `__MACOSX/` and notes ending `.md` / `.txt`, e.g. PBRGenerator's
`<prefix>_IMPORT_NOTES.md`, are skipped), a PNG without the PNG signature, more than 64 members, a member over
64 MiB or 256 MiB in total (declared and actual sizes must match), two manifests, a version newer than the reader.
A plain `.zip` holding only a manifest and its maps is accepted (kind `generic`, no descriptor).

**The manifest** is PBRGenerator's own `<prefix>_manifest.json`, unchanged, and stays the source for everything it
already says: per map the file, channels, bit depth and `color_space` (sRGB for colour, linear for data), the top level
`normal_convention` (`opengl` / `directx`, also per normal row), `generator`, `physical_scale.tile_size_m` and the
packed-channel description. Map names the importer fills: `albedo`/`base_color`, `normal`, `roughness`,
`smoothness` (inverted), `metallic`, `ao`/`occlusion`, `height`, and, for leaf sets, `opacity`, `translucency`,
`tint_mask`, `emissive` (a gray map reads its R channel; an `RGBA` albedo carries the alpha). `curvature`, `cavity`
and the like are kept in the folder but fill no slot.

**The descriptor** `pbrpack.json` (all keys but the first three are optional; unknown keys are ignored):

```json
{
  "format": "pbrpack",
  "pack_version": 1,
  "generator": "pbrgen 2.1.0",
  "name": "bark_ropes",
  "kind": "bark",
  "manifest": "bark_ropes_manifest.json",
  "material": {
    "tile_size_m": 0.8,
    "alpha_mode": "opaque",
    "alpha_cutoff": 0.5,
    "double_sided": false,
    "atlas": [[0.0, 0.0, 0.5, 0.5], [0.5, 0.0, 1.0, 0.5]],
    "normal_scale": 1.0,
    "translucency_factor": 0.0
  }
}
```

- `kind`: `bark` | `leaf` | `ground` | `generic` (default). It only chooses defaults: bark and ground are opaque and
  one-sided; leaf is `mask`, cutoff 0.5, two-sided.
- `material` keys map one to one to `pbr_material` params (same names and ranges): `tile_size_m` 0.01-100 (physical
  size of one tile in metres; wins over the manifest's `physical_scale`), `alpha_mode`, `alpha_cutoff` 0-1,
  `double_sided`, `atlas` (leaf regions `[u0, v0, u1, v1]` in 0-1, v down as in glTF, the leaf base at v1, `u1 > u0`,
  `v1 > v0`), `normal_scale` 0-4, `translucency_factor` 0-1.
- `name` names the material and the folder (`[A-Za-z0-9._-]`); `manifest` names the manifest when the zip has more than one.
- The normal convention and colour spaces are **not** repeated here: the manifest rows are the single source (never
  guessed). `pack_version` is bumped only when an older reader would misread the pack.

**Import** (`treegen.texpack.import_pack`, `POST /api/texpack`, the editor): the files go to
`<project folder>/textures/<pack name>/` (`<app folder>/uploads/textures/<pack name>/` for a document that has not been
saved, like uploads; the same bytes again reuse the folder, other bytes under the same name get `_2`, `_3`) and the
answer is `{manifest, params, files, name, kind, folder, reused, notes, skipped}`: `manifest` (relative to the
project folder) is the node's `pbrgen_manifest` and `params` the rest of what the pack sets, in this order of
precedence: kind defaults, then the descriptor's `material` block, then the tile size (`tile_size_m` with
`tile_size_from_manifest: false` when the descriptor gave one, else the manifest's value with
`tile_size_from_manifest: true`). Always set: `name`. Explicit slots already on the node still win over the manifest.

CLI: `askrgarden-cli import bark.pbrpack` describes a pack without writing (kind, slots, params, files, notes);
`--extract DIR` unpacks it into `DIR/<pack name>/`; `askrgarden-cli pack-textures <prefix>_manifest.json [-o f.pbrpack]
[--kind bark|leaf|ground] [--name N] [--tile-size M] [--alpha-mode mask] [--alpha-cutoff C] [--double-sided yes]`
writes one (PBRGenerator will write them itself).

## Atlas and vegetation-card exports

`Material.wrap` (`repeat`, `clamp` or empty = auto: clamp for cutouts, repeat otherwise) tells the glTF and USD writers
which sampler to use; the atlas material sets `repeat`. Merging every material into one texture set, and exporting a
plant as textured planes for grass and foliage, are described in [`export-options.md`](./export-options.md).
