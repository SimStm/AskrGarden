---
type: Reference
title: Octahedral tree impostors in three.js (Kvyverse tutorial)
description: Summary in our own words of the Kvyverse octahedral impostor tutorial (bake, data layout, strip cutout, 3-frame blend, depth parallax), with what TreeGenerator takes from it.
tags: [research, impostors, three, lod, shader]
---

# Octahedral tree impostors in three.js (Kvyverse tutorial)

Source (provided by the owner, 2026-12-03): <https://kvyverse.com/octahedral-tree-impostors>, an interactive three.js
world (r186, WebGPU, TSL shaders) with a tutorial panel. The page says the content is CC BY 4.0 by its author.
Curated summary: <https://threejsai.com/daily/vladislav-kruteniuk-s-three-js-octahedral-tree/>.

**How it was read.** Firecrawl only gets the loading screen, because the tutorial lives in a cross-origin iframe of a
WebGL runtime. The first screen was read in the app's browser. On 2026-12-03 the owner pasted the panel's "Copy as
Markdown" text. That paste kept the code blocks, tables of file names and image captions, but lost most of the
prose. This note summarises the method in our own words and does not copy the code. The tutorial's bake runs in
Blender; TreeGenerator does not use Blender, see "What TreeGenerator takes".

## The result

- A tree of about 6,265 triangles is replaced by a card of 16 triangles: 8 horizontal strips of 2 triangles.
- The card shows pictures of the tree from 64 directions on an 8 × 8 hemi-octahedral grid.
- Toggles in the demo compare impostor / mesh, strips on/off, blend on/off, parallax on/off, wireframe. Debug panels
  show the grid, the chosen frame and its neighbours, the silhouette and the overlap of frames.

## Data produced by the bake

| File | Contents |
| --- | --- |
| albedo + alpha atlas | unlit base colour (sRGB) and coverage, one frame per grid cell |
| normal + depth atlas | object-space normal in RGB (encoded as `n · 0.5 + 0.5`, linear data) and depth in A |
| JSON | grid size, sphere radius and centre, per-frame packed strip bounds, per-frame silhouette radius |

Both atlases are stored lossless, and the encoder is told to keep the RGB of fully transparent texels ("exact"
mode). The colours dilated into empty texels must survive; some encoders zero them out.

## Capture

- **Capture sphere.** Centre = centre of the bounding box. Radius `R` = largest distance from that centre to any
  vertex. Every frame uses the same scale, so frames line up.
- **Camera.** Orthographic, view width `2R`, placed at `centre + 2R · d` looking at the centre. Depth is stored as
  `(Z − R) / 2R`, where `Z` is the distance from the camera, so 0.5 is the plane through the centre and 0 / 1 are the
  near / far edges of the sphere.
- **Frame directions.** Grid point `(i, j)`, with `N` points per side, maps to `e = (i, j) / (N − 1) · 2 − 1` (both in
  −1…1). Rotate by 45°: `p = ((e.x + e.y) / 2, (e.x − e.y) / 2)`. Then the direction is
  `normalize(p.x, p.y, 1 − |p.x| − |p.y|)` with the third axis pointing up. The grid points sit at the corners of the
  cells (`/(N − 1)`), so the outer ring of frames lies exactly on the horizon.
- **Frame axes.** `right = normalize(up × d)`, `up' = d × right`, with world up. With an even `N` no grid point is
  straight above the tree, so `up × d` is never zero.
- **Passes.** Unlit base colour, normal, depth and alpha, with a transparent background. Metals are made
  non-metallic during the bake, because a diffuse-colour pass is black for metals.
- **Post-process per frame.**
  1. Un-premultiply the colour.
  2. Convert the normal to a Y-up frame.
  3. Dilate colour and normal into empty texels: 16 passes over the 4 neighbours, so mips do not bleed black.
  4. Fill depth into empty texels, nearest surface first. Parallax reads depth just outside the outline and must
     get the nearby surface there, not "far".
  5. Encode the colour to sRGB.

## Strip bounds (the card cutout)

- Each frame is cut into 8 horizontal rows. For each row the bake stores the left and right edge of the opaque
  pixels (alpha above 0.3), quantised to 1/32 of the frame width.
- The left edge is kept in 0…15/32 and the right edge in 17/32…1. Each edge is one 4-bit value (the right edge
  stored minus 17). So a frame is two 32-bit words: 8 rows × 4 bits for the left edges and the same for the right.
  The pair (15, 0) marks an empty row.
- Per frame it also stores the radius of the smallest centred circle that holds every opaque pixel (the
  "silhouette" radius).
- **At runtime** the card is 8 strips whose vertices carry only "left/right" and "row/top" in their UVs. The vertex
  shader moves each vertex to the row's edge. The edge is the union of the bounds of the 3 blended frames, widened
  by a margin of 1/32. An empty row collapses to a zero-width strip.
- **Roll.** A neighbouring frame's image can be rotated around the view axis relative to the camera-facing card.
  Then its content can come from neighbouring rows. The tutorial copes with two conservative bounds and keeps their
  intersection:
  1. The row's own bounds plus its neighbours, widened by `0.5 · sin(roll)`. Above about 14° of roll it falls back
     to the full row width.
  2. The chord of the silhouette circle at that row's height, which is valid for any roll.

## Display: frame choice and 3-frame blend

- **Encode the view direction.** Take the object-space direction to the camera. Below the horizon, clamp it to the
  horizon. Apply the hemi-octahedral encode: divide by `|x| + |y| + z`, rotate by 45° back, and scale to `0 … N − 1`.
- **Nearest frame:** round. **Blend:** take the grid cell around the point (`floor`, clamped to `N − 2`) and its
  fractional position `t`. Split the cell along its diagonal; the half that holds `t` gives three frames:
  1. the cell's corner,
  2. the next point in x or in y,
  3. the opposite corner.
  The weights are `1 − max(t)`, `|t.x − t.y|` and `min(t)`, and they sum to 1.
- **Virtual projection.** The card always faces the camera. Each card point is slid along the view direction onto
  each frame's own plane and read in that frame's image coordinates. The `dot(view, frame)` divisor is clamped to
  0.05, so grazing frames do not blow up.
- **Blend.** For each frame: alpha × "inside the frame" × weight. Colour and normal are the weighted average
  normalised by the summed alpha, and the summed alpha goes to alpha-test (0.5).

## Depth parallax

The blended frames only show the same point of the tree if that point lies on the frame plane. The tutorial adds one
correction step:

1. Read the depth at the flat-plane guess `uv0`.
2. Move the lookup along the view ray: `uv = uv0 + off · (0.5 − depth)`, with
   `off = (v · r, v · u) / (v · f)`. Here `v` is the ray to the camera and `f, r, u` are the frame's axes.

Details that matter:

- The ray goes from **each card point** to the camera position, computed per fragment, not from the centre. Values
  computed per vertex and interpolated do not meet at the borders of strips of different widths, which shows as a
  visible step.
- The mip level comes from the gradients of the **unshifted** coordinate, because the shift jumps at depth edges.
- The frame axes in the fragment stage must be rebuilt from the frame indices passed down from the vertex stage. A
  bug the author hit: rebuilt otherwise, the nearest-frame mode projected through the wrong plane.

## Credits and related work cited by the tutorial

- Shaderbits (Ryan Brucks), octahedral impostors: <https://shaderbits.com/blog/octahedral-impostors>.
- Wolfire, "Imposters" (2010): <https://www.wolfire.com/blog/2010/10/Imposters/>.
- Open-source impostor bakers for Unity: <https://github.com/MaxRoetzler/IMP>, <https://github.com/luezpz/URPIMP>.
  We do not take code from them; check each licence before even reading the code closely.
- Tree assets of the demo: Quaternius Stylized Nature MegaKit <https://quaternius.itch.io/stylized-nature-megakit>.
- three.js Shading Language wiki: <https://github.com/mrdoob/three.js/wiki/Three.js-Shading-Language>.

## What TreeGenerator takes (decisions, 2026-12-03)

1. **Same conventions, our own code.** We use the same mathematics: the hemi-octahedral encode and decode with grid
   points at the corners of the cells, the capture sphere, ortho width `2R`, depth `(Z − R) / 2R`, and the frame
   axes from world up. The baker is our numpy rasteriser, not Blender, and it needs no metal workaround because it
   writes base colour directly.
2. **Even grid sizes only** (6, 8, 12), so no frame looks straight down and the frame axes are always defined.
3. **Per-frame strip bounds and silhouette radius go into the metadata** in the same layout: 8 rows, 4 bits each,
   step 1/32, (15, 0) for an empty row. The shader then does the per-view cutout with roll and circle bounds.
   The **static** strip shape of the GLB card, which generic viewers see, is the union over all frames.
4. **Bake post-process**:
   - dilate colour and normal into empty texels;
   - fill depth nearest-first;
   - our PNG writer keeps RGB under zero alpha, so it is "exact" by design. A test checks this.
5. **Shader** (Unity reference and editor preview):
   - 3-frame blend with the weights above;
   - virtual projection with the 0.05 clamp;
   - one parallax step from the per-fragment ray;
   - mip level from the unshifted coordinate;
   - nearest-frame mobile variant.
