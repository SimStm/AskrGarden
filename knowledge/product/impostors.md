---
type: Concept
title: Octahedral impostors
description: How TreeGenerator bakes an octahedral impostor as the last LOD in the same export as the mesh LODs, and how engines and the editor display it.
tags: [product, impostors, lod, export, unity]
---

# Octahedral impostors

One build exports the full tree: detailed LOD0, the lower mesh LODs and, as the last LOD, an **octahedral
impostor**. An impostor is a small card that shows pre-rendered pictures of the tree; the shader picks the pictures
taken closest to the camera's direction, so thousands of distant trees cost a few triangles and a texture fetch
each.

Background: R. Brucks, "Octahedral Impostors" (Shaderbits, 2018), and the Kvyverse three.js demo (strip cutout, 3-frame
blend, depth parallax).

## Baking (in the core, headless)

1. **Views.** Directions on a **hemi-octahedral** grid (default; trees are rarely seen from below) or a full
   octahedral grid. Grid size `N × N`, even only: 8 (default), 16 for the trees that are looked at, 6 for
   mobile (12 also works, without safe mips). Each grid cell holds
   one frame. Grid point `(i, j)` decodes as follows:
   1. `e = (i, j) / (N − 1) · 2 − 1`.
   2. `p = ((e.x + e.y) / 2, (e.x − e.y) / 2)`.
   3. The direction is `normalize(p.x, 1 − |p.x| − |p.y|, −p.y)` in our Y-up axes.

   The outer ring of frames therefore lies on the horizon. Because `N` is even, no frame looks straight down, so the
   frame axes `right = normalize(up × d)`, `up' = d × right` are always defined.
2. **Capture sphere.** Centre = centre of the bounding box; radius `R` = largest vertex distance from it. Every frame
   uses an orthographic camera of width `2R`, placed at `centre + 2R · d`.
3. **Renderer.** TreeGenerator's own **software rasteriser in numpy** (`treegen/impostor.py`):
   - an orthographic camera per frame, rendered at 2× and box-filtered down (supersampling);
   - triangles bucketed by bounding-box size; each bucket is rasterised as a dense block with per-triangle plane
     equations (barycentrics and depth are linear in pixel position);
   - the z-test is one stable sort on an int64 key (pixel index << 24 | 24-bit depth), so the nearest fragment wins
     the same way on every machine;
   - leaf cards alpha-tested against the leaf texture (nearest sampling);
   - a per-pixel normal from the mesh, with normal maps applied through the tangent frame; back faces of
     double-sided cards are flipped towards the camera;
   - unlit base colour, written directly, so metals need no workaround.

   It needs no GPU and no extra dependency, writes the same bytes on Windows and macOS, and runs from the CLI and the
   future MCP server (`knowledge/rules/one-pipeline.md`). The source is LOD0, or a chosen LOD.
4. **Atlases** (frame size `frame_px`, default 256 → 2048 px atlas for an 8 × 8 grid):
   - `<name>_Impostor_BaseColor.png`: RGB albedo (sRGB) + A coverage.
   - `<name>_Impostor_NormalDepth.png`: RGB object-space normal (Y-up, `n · 0.5 + 0.5`, linear) + A depth.
     Depth = `(Z − R) / 2R` from the frame camera, so 0.5 is the plane through the centre. This atlas is half the
     colour size by default.
   - Optional `<name>_Impostor_Mask.png` (`extra_maps`): R AO, G roughness, B translucency, A unused (linear). AO
     is not rasterised per texel yet (written as 1, neutral); roughness and translucency are the materials' values.

   Colour, normal and depth are filled into empty texels from the **nearest covered texel** (jump flooding with
   steps 32, 16, …, 1, so it reaches up to 63 texels from the outline; farther texels take the frame's average),
   so mips and bilinear filtering do not bleed black and parallax next to the outline reads the nearby surface.
   The PNG writer keeps RGB under zero alpha; a test guards this, because some encoders drop it.
5. **Strip bounds.** For every frame and each of 8 rows, the bake stores the left and right edges of the pixels with
   alpha above 0.3:
   - The edges are quantised to 1/32 of the frame width. Left is in 0…15/32, right is in 17/32…1 (stored minus 17).
   - Each edge takes 4 bits, so a frame packs into two 32-bit words. The pair (15, 0) marks an empty row.
   - Each frame also stores its **silhouette radius**: the smallest centred circle that holds every opaque pixel.
   - The same numbers are written as a texture for engine shaders, `<name>_Impostor_Strips.png` (metadata
     `strip_texture`): 8 texels wide (x = strip row from the top of the frame), one line per frame (frame 0 at the
     top); R = left edge and G = right edge as fractions of the frame width, B = silhouette radius. Linear data:
     point filter, no mip maps, no compression.
6. **Card mesh.** A card sized to the capture sphere, cut into horizontal **strips** (`strips`: 8 = 16 triangles
   by default; 4, 2 or 1 merge neighbouring rows), so far fewer transparent pixels are shaded than with a full
   quad. Named `<name>_LOD<n>_Impostor`; UV0 points into atlas cell (0, 0), UV1 is card-local (0–1, v from the
   top) for a shader that picks frames itself. Every strip group is kept, an empty one as a sliver, so the card
   always has `2 × strips` triangles and a shader can re-cut all of them per view.
   - **UV0 nudge** (metadata `card_uv`): v is moved 1/64 of a strip row towards the inside of its strip (half a
     texel at 256 px frames). A shader reads which strip edge a vertex is from UV0 alone, the one attribute every
     format and importer keeps: `row = floor(v · grid · 8)`, top edge when `frac(v · grid · 8) < 0.5`.
   - **Per format** (the manifest lists the name under `impostor.format_meshes`): GLB/glTF `<name>_LOD<n>_Impostor`
     (UV0 only); FBX model `<name>_LOD<n>` because Unity's importer groups only names that END in `_LOD<n>`, so the
     card becomes the last level of the automatic LOD Group (UV set 1 `treegen_card_uv` is card-local); OBJ
     `<name>_LOD<n>_Impostor.obj` (UV0 only) and USDA `<name>_LOD<n>_Impostor.usda` (`st` and card-local `st1`).
     Each has one material `<name>_impostor` (alpha cut-out, double sided) with the BaseColor atlas.
   - **In the GLB**, the card faces frame 0 and the strip shape is the union of all frames' bounds. That is what
     generic viewers see.
   - **The reference shaders** move the strip edges per view from the per-frame bounds.
7. **Metadata** in `extras.treegen.impostor` and `<name>_export.json`:
   - grid size and `hemi` / `full`;
   - frame size;
   - sphere centre and radius;
   - pivot (the tree base);
   - atlas files and their channels;
   - the packed strip bounds and silhouette radii;
   - the suggested switch screen size (where the card itself ends; the last mesh ends at 12 % when a card follows it,
     `api.switch_sizes`).

Determinism: same document → same atlas bytes (fixed sampling, no random jitter without the graph seed).

## Display

- **Unity** (`engine/unity`, see `unity-shaders.md`): the shader "AskrGarden/Impostor" (URP) and its Shader Graph
  version (URP and HDRP) do the following:
  1. Encode the view direction to the grid. Below the horizon, clamp it to the horizon.
  2. Blend the **3 frames** of the grid triangle that holds the view, with weights `1 − max(t)`, `|t.x − t.y|` and
     `min(t)`.
  3. Read each frame through a virtual projection of the card point onto that frame's plane. The divisor is clamped
     to 0.05.
  4. Apply **one depth parallax step**, `uv = uv0 + off · (0.5 − depth)`. The ray goes from each card point to the
     camera and is computed per fragment, and the mip level comes from the unshifted `uv0`.
  5. Cut the strips per view in the vertex stage, from `<name>_Impostor_Strips.png`: the union of the 3 frames' row
     bounds plus a margin; near the poles (|d.y| > 0.85) the silhouette circle is used instead. **Strips Drawn**
     (8, 4, 2, 1) merges rows: the first mesh strip of a group draws the group, the others collapse.
  6. Relight with the baked normals.

  Quality levels: High (3 frames + parallax), Medium (3 frames), Low (nearest frame). The shadow pass turns the
  card to the light. The package's importer builds the material, the card mesh with safe bounds and the LOD Group.
- **Godot and Unreal**: `godot-shaders.md`, `unreal-materials.md` (written, not yet run in those engines).
- **Editor** (`web/src/impostor.ts`): pick **Impostor** in the viewport's LOD list. The server bakes the atlases
  (`POST /api/impostor`, the same bake as export, even when `impostor.enabled` is off) and the viewport draws them
  on one camera-facing quad with steps 1–4 above: 3-frame blend, virtual projection, one parallax step, alpha test
  at 0.5, lighting from the baked normals. The light is a wrapped sun term plus a sky term and a small sheen
  (uniform `shade` = ambient, sun, sheen = 0.7, 0.2, 0.06), fitted so the mean colour matches the PBR mesh preview
  from five camera angles; there are no shadows, so it still reads a little flatter. Toggles: **Blend 3 views** (off = nearest frame, shows the popping), **Parallax**, **Show
  views** (tints each pixel by the frame that won) and **Side by side** (mesh and impostor next to each other).
  The quad is not cut into strips: the preview only shows the image (Debug draws the strips as a wireframe).
  Displaying is rendering, not geometry
  building, so it does not break the one-pipeline rule.
- **Generic viewers** (a GLB opened anywhere): the card shows frame 0 through a normal material; only engines with
  the shader show the full effect.

### Debug panels (editor)

With the impostor shown, the **Debug** toggle of a preview (`web/src/components/ImpostorDebug.tsx`) adds five small
panels. They are redrawn on every camera move (also while dragging), computed in JavaScript with the same maths as
the shader (`gridDirection`, `viewBlend`, `frameBasis`, `stripRows` in `web/src/impostor.ts`), from the baked
atlases (nothing is re-baked):

| Panel | Shows | Caption |
| --- | --- | --- |
| dome | the octahedral grid as a 3D wire dome, the camera on it, the grid triangle in use and the view ray | elevation, azimuth, continuous grid coordinates |
| atlas | the colour atlas with the blended cells outlined, the triangle between them and the camera point | the cells and their weights (%) |
| frame | the nearest frame in grey with the parallax shift drawn as arrows | its cell, the angle to it and the largest shift in % of the frame |
| overlap | the blended frames sampled per ray as the shader does, one colour each, white where all cover | share covered by all frames; the weights |
| card | the nearest frame with the card's strips over it | share of the viewport the card covers, triangle count, share of the card that is opaque |

The toggle also draws the card of the nearest frame in the 3D view as a cyan wireframe (`cardWireframe`): the strips
from `strip_bounds`, facing the camera. Overlays must redraw from a pending flag, not by cancelling and requesting
an animation frame: the viewport's own frame fires `change` first, so cancelling never draws while the camera moves.

### Bake cache (editor)

A bake takes 10 to 25 s, so the server keeps each one in `<library>/.cache/impostors/<key>/` (`base_color.png`,
`normal_depth.png`, `meta.json`; the newest 24 are kept). The key hashes the document without its `editor` block,
the size and time of every file it uses (textures, manifests, meshes) and the treegen version. `POST /api/impostor`
with `bake: false` never re-bakes a tree that has a bake: an exact match is returned, and after an edit the previous
bake of the same project comes back with `stale: true`. A tree with no bake is baked once. `bake: true` bakes now.
In the preview the **Bake impostor again** button is enabled only while the shown bake is stale.

## Node and parameters

`tree_output.impostor`: `enabled`, `grid` (6 / 8 / 12 / 16), `layout` (`hemi` / `full`), `frame_px`, `normal_scale`
(normal/depth atlas size relative to colour), `strips`, `source_lod`, `extra_maps` (mask on/off). The registry
describes each key (`Param.fields`, `IMPOSTOR_FIELDS` in `treegen/nodes/output.py`): label and help in both
languages, kind and options, and the inspector draws one labelled control with its explanation per key. Any
`object` param can use `fields` the same way.

**Quality of one export** (`IMPOSTOR_QUALITY` in the same file): `api.export(…, impostor="high")`, `impostor_quality` over HTTP and
MCP, `--impostor-quality` and the export dialog replace `grid`, `frame_px` and `normal_scale` for that export: light 8 × 128,
standard 8 × 256, high 16 × 256, max 16 × 512. More views instead of bigger ones: measured in Unity against LOD0 with three trees,
16 × 256 misses the outline by 0.17 of its area and 8 × 512 by 0.20, with the likeness (SSIM) at 0.60 and 0.54, for the same memory.

## When it is exported

The impostor is baked and written only when one of these holds: `tree_output.impostor.enabled` is on; `api.export(…,
impostor=True)` (the export dialog's **Include impostor**, `impostor: true` on `POST /api/export`); or `--impostor`
on the CLI. `impostor=False` leaves it out even when the node has it on; so do `textures=False` and cards-only
exports. The export result carries a warning when the impostor is left out only because the node has it off, and
another when the FBX is written through Blender, which gets the atlases but no card. The editor preview always bakes it.

## Limits and open points

- Impostors of animated trees do not sway; the shader fades wind out before the switch (`engine-data.md`).
- The software rasteriser trades speed for portability. The frames are shared among copies of the program
  (`treegen/frames.py`, half of the logical cores, 8 at most; Preferences → General → *Cores that draw impostors* or `TREEGEN_PROCESSES` change it): a broadleaf of 12k triangles
  takes 6 s and an oak of 57k takes 12 s at 256 px frames on 8 cores. The files do not depend on how many run. 
- **Graphics card** (`treegen/gpu.py`, on by default; Preferences → General → *Draw impostors with the graphics card*, or
  `TREEGEN_GPU`: 1 or 0): the same sums in shaders, through the optional `wgpu` package (`requirements-gpu.txt`; the installers
  carry it). 64 frames take under a second, 30 times faster than 8 processes; the first bake of a run also opens the card,
  5 to 14 s. No package, no card or a failed drawing: the cores draw, the
  setting goes off and is saved, and the editor shows a dialog with the reason (`gpu_notice`). Coverage is the same but for 0.02% of the pixels; up
  to about 2% of the normals differ, where a pixel falls on the edge of a texel or two leaves are equally near. Two cards
  do not write the same bytes, so golden files and the library are made with `TREEGEN_GPU=0`.
- The card is written by GLB/glTF, FBX, OBJ and USDA. `--fbx-via blender` leaves it out (with a warning): its name
  would not end in `_LOD<n>`. Implemented but not yet checked in a real Unity (roadmap `impostor-other-formats`,
  in validation): confirm the FBX gets N mesh LODs plus the card in the LOD Group.
- Tests: `tests/test_impostor_formats.py` (card in FBX/OBJ/USDA, FBX name, determinism), `tests/test_impostor.py` (grid round trip, strip packing, fill, determinism, export contents, time
  budget), the Khronos validator on a GLB with the impostor, the server route, and the UI smoke test.
