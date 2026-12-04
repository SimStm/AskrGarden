---
type: Reference
title: Export options - texture atlas and vegetation cards
description: Two optional exports of a built tree: one material with one atlas texture set, and alpha-cutout plant cards for grass and foliage.
tags: [product, export, atlas, cards, textures]
---

# Export options

Both options live in the headless core (`treegen.api.export` -> `treegen.export.write_all`) and are available from
every front end. They compose: `--atlas --cards 3` writes the merged tree and the cards.

```python
api.export(doc, fmt, out_dir, base_dir=".", result=None, fbx_via="native", textures=True,
           atlas=False, cards=None)           # cards = {"planes": 1-4, "px": 128-2048, "only": False, "back": "mirror"|"render"}
export.write_all(result, fmts, out_dir, fbx_via="native", textures=True, atlas=False, cards=None, manifest=True)
```

```
askrgarden-cli export tree.treegen.json -f glb,obj --atlas
askrgarden-cli export tree.treegen.json -f glb --cards 3 --card-px 512 [--cards-only] [--card-back render]
```

Both need textures: with `textures=False` / `--no-textures` they are left out with a warning in `warnings`.

## Texture atlas (`atlas=True`, `--atlas`)

All materials of the tree become **one** material (`<name>_atlas`) with one texture set; the meshes of each LOD (and
each shadow proxy) become **one** mesh, UVs already remapped. Every writer then exports it the normal way, so GLB,
glTF, FBX, OBJ and USDA all work and the per-format map packing (glTF metallic-roughness, ...) is unchanged. Wind
vertex data is copied untouched. The impostor, when enabled, stays a separate asset with its own atlases.

Maps (only the ones some source material needs): `base_color` (RGBA, sRGB, alpha baked from the opacity map or the
texture alpha), `normal` (OpenGL, `normal_scale` and DirectX flips baked in), `roughness`, `metallic`, `occlusion`,
`height` (16 bit), `tint_mask`, `emissive`, `translucency`. Material factors are multiplied into the maps
(`base_color_factor` in linear space) and the merged material carries factors of 1; where a slot has no texture
anywhere and all factors agree, the merged material keeps the single factor instead of a map. Files are named
`<name>_Atlas_<slot>.png`. Mixed alpha: the merged material is a cutout (`alphaMode MASK`, cutoff 0.5; other cutoffs
are re-centred) when any source is, and opaque sources get alpha 1. The merged material is double-sided when any
source is, and its sampler wrap is **repeat** (`Material.wrap = "repeat"`; glTF sampler and USD wrap follow it).

### Layout and UV rules

- **Tiling materials** (bark, or any material whose UVs leave [0, 1]) get a full-height **column**. Vertically the
  tile is baked `n_v` times (power of two) so the atlas repeats in V under a repeat sampler: `v' = v / n_v`, exact for
  any length. Horizontally the column holds `K = 2` repeats; each triangle is shifted by `floor(min u)` whole
  repeats, and a vertex shared by triangles with different shifts is duplicated (only the ring seam). This is exact
  while no triangle spans more than one repeat in `u`; the rare wider ones (tip caps, extreme `tiles_around`) are
  compressed in `u` and counted in `atlas.bark_triangles_uv_compressed`.
- **Non-tiling materials** (leaf cards) are copied to a rectangle; `u' = (x + u w) / W`, `v' = (y + v h) / H`.
- **Flat materials** (no texture at all) become an 8 x 8 px region; their UVs all point at its centre.
- 4 px of edge padding around every region, colour dilated 8 px under transparent texels, bark padding is the tile
  itself repeated. Mipmaps deeper than about level 2 still mix neighbours: that is inherent to atlases.
- Size: power of two, at most 4096 x 4096. The packer takes the smallest atlas at full resolution, accepts up to 10%
  downscale when that halves the area, and below 4096 downscales proportionally (a warning is added under 90%).
  If nothing fits, the export falls back to separate materials with a warning.
- Deterministic: sorted material order, no randomness.

`<name>_export.json` gets `"atlas": {"material", "size": [w, h], "regions": {material: [u0, v0, u1, v1]},
"wrap": "repeat", "padding_px", "maps", "tiling": {material: {...}}, "scale", "bark_triangles_uv_compressed",
"double_sided", "alpha_mode", "uv_convention"}`. For a tiling material the region is one pass of the column
(`v` 0-1 is one atlas height, which already holds `v_repeats_per_atlas` tiles); the `uv_rule` string gives the formula.

## Vegetation cards (`cards`, `--cards N --card-px 512 --cards-only`)

The plant (LOD 0, textures and alpha respected) is rendered with the impostor rasteriser from `planes` horizontal
directions evenly spread over 180 degrees (plane `i` faces azimuth `i * 180 / planes`, from +Z toward +X). Orthographic,
level camera, centred on the trunk axis, ground (lowest vertex) on the bottom edge, 2% margin; the long side of a frame
is `px` pixels and all frames share one size (`frame_px`, `frame_size_m`).

Files:

- `<name>_Card_BaseColor.png`: RGBA, sRGB, straight alpha, colour dilated under the alpha edge, unlit albedo. A
  horizontal strip, one frame per plane with a 4 px transparent gutter between frames; `uv_frames` lists each
  frame's `[u0, v0, u1, v1]`. Frame 0 alone is the billboard / grass texture.
- `<name>_Card_Normal.png`: tangent space of the card plane, **OpenGL (+Y up)**, x = card right, y = up, z toward the
  viewer; rendered from the real normals (normal maps included), flat outside the silhouette.
- `<name>_Card.<ext>` in each requested format: `planes` vertical quads crossing at the trunk axis (4 vertices and 2
  triangles each, one double-sided cutout material, cutoff 0.5), UVs on the frame, vertex normals = plane normal
  blended 50% toward +Y, tangent = card right, wind layout `treegen_wind_v1` with `COLOR_0 = (flutter, phase, bend, 1)`:
  flutter 0 at the ground to 1 at the top, phase per plane, bend t squared; pivot at the origin.
- Manifest `"cards"`: `planes`, `px`, `frame_px`, `frame_size_m`, `atlas_px`, `gutter_px`, `uv_frames`,
  `azimuths_deg`, `ground_y`, `files`, `normal_convention`, material and wind notes.

### Back side (`back`, `--card-back`)

`back="mirror"` (default) renders one frame per plane; a viewer behind the plane sees that frame mirrored, through the
double-sided material. `back="render"` renders the back of every plane as its own frame, the plant seen from the
opposite side (camera at `-d`, so surfaces hidden from the front can show), and changes the output like this:

- The atlas holds `2 * planes` frames: front frames `0 .. planes-1` (identical pixels to `mirror`), then back frames
  `planes .. 2*planes-1` (back of plane `i` = frame `planes + i`). Same frame size, same 4 px gutters; `uv_frames` lists
  all of them. The normal map is rendered the same way: each back frame in the tangent space of its own camera.
- Each plane gets a second quad at the same position: same corners, **reversed winding**, vertex normal = `-d` blended
  50% toward +Y, tangent = `-right`, same wind layout, and the back frame's UVs (a viewer behind the plane sees world
  `-right` on their right, so the frame runs the other way). 4 triangles per plane.
- The card material is **single-sided** (`double_sided: false`), otherwise the front quad would show through from
  behind over the back quad. Engines must keep back-face culling on for the card.
- Manifest `"cards"` gains `"back": "render"`, `"frames"` (`2 * planes`), `"back_frames"`, `"back_uv_rule"`, and the
  `backface` note and `material.double_sided` change. With `mirror` none of these keys is written and the files are
  byte-identical to before. `azimuths_deg` still lists the `planes` front azimuths.
- Costs twice the render time and twice the atlas width.

`only=True` writes just the card files and the manifest (the build is limited to LOD 0, no impostor).

Limits: with `back="mirror"` one render per plane, so the back of a plane shows the same frame mirrored; frames are as wide as the plant's
largest radius so a tall narrow plant gets a narrow frame; a frame holds one LOD 0 render, so lighting inside the
engine is the card's, not the plant's; the 8-bit normal map of a leafy plant is noisy by nature.
