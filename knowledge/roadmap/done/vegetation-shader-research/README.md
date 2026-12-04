---
type: Reference
title: vegetation-shader-research
description: Study what a good real-time vegetation shader and a good impostor shader need, before writing the engine shaders.
tags: [roadmap, done, shaders, research]
---

# vegetation-shader-research

**Status:** done · **Priority:** — · **Created:** 2026-12-03 · **Updated:** 2026-12-04 · **Depends on:** — · **Origin:** Owner request, 2026-12-03 (shaders for Unity first, then Unreal and Godot)

## Done

Delivered 2026-12-04 as `knowledge/research/vegetation-shaders.md` (sources in `knowledge/research/sources.md`):
decisions for the first version (section 0), Unity URP and HDRP, Unreal and Godot notes (A), wind, leaves, alpha and
impostor findings with formulas (B), the feature table with the first-version cut (C) and the open questions that
went into the three engine items. The text below is the original plan.

## Goal

Decide, with sources, what the AskrGarden engine shaders must do and what they should leave out, so the Unity
shaders (`unity-impostor-shader`, `unity-wind-shader`) are designed once and the Unreal and Godot ones
(`unreal-materials`, `godot-shaders`) reuse the same decisions.

This item writes no shader. Its output is a study and a feature list with a first-version cut.

## What exists today

- What treegen already exports for a shader to read:
  - wind vertex data (`treegen/mesh/`, meaning in `treegen/api.py` `wind_meaning`): `COLOR_0` r flutter, g phase,
    b bend, a crown AO; `TEXCOORD_1.xy` + `TEXCOORD_2.x` stem pivot; `TEXCOORD_2.y` hierarchy level;
  - crown normals, `tint_mask`, translucency and opacity maps (`knowledge/product/textures-and-materials.md`);
  - the impostor atlases, card and metadata (`knowledge/product/impostors.md`);
  - vegetation cards for grass and ground plants (`knowledge/product/export-options.md`);
  - `<name>_export.json` with everything above listed (`treegen/export.py`).
- Earlier studies to extend, not repeat: `knowledge/research/industry-talks-*.md`, `realtime-rendering.md`,
  `impostors-kvyverse.md`, `research-implications.md`.
- A first list of shader ideas in `knowledge/roadmap/pending/unity-wind-shader/README.md`.

## Proposal

One study, `knowledge/research/vegetation-shaders.md` (sources added to `sources.md`), answering these questions.
Other tools and engines are studied for concepts only (`knowledge/rules/originality.md`).

1. **Wind.**
   - Which motion layers are worth having (whole-tree sway, branch bend around the pivot, leaf flutter, gusts
     moving across the scene) and what each costs per vertex.
   - How each engine exposes its own wind to a custom shader. In Unity: what a `WindZone` gives a URP shader (to
     confirm: custom shaders do not receive it by themselves, so a small component would copy the zone into global
     shader values). Same question for Unreal's wind sources and Godot.
   - An "artificial" wind that needs no engine object: direction, strength, gust size and speed as material or
     global values, optionally a scrolling noise texture.
   - Interaction: a global texture or a few spheres that push grass and bushes away from the player.
2. **Leaf and bark shading.** Two-sided leaves and which normal to use, cheap translucency (back light), colour
   variation per instance and per leaf, ambient occlusion from vertex data, specular control on wet or waxy leaves,
   bark detail and trunk-to-ground blending.
3. **Alpha.** Alpha test against alpha-to-coverage and hashed alpha; keeping coverage in the mips so far leaves
   do not vanish; depth pre-pass; what each costs on desktop, mobile and WebGL.
4. **LOD and distance.** Cross-fade (dither) between LODs and into the impostor, fading wind out before the
   switch, distance tweaks that hide the change (normal softening, tint, leaf scaling).
5. **Shadows.** Shadow pass for cutout leaves, cheaper shadow proxies, and how an impostor casts and receives
   shadows.
6. **Grass and ground plants.** What differs from trees: instancing in large numbers, per-blade or per-card wind,
   normals pointing up, ground colour blending, no pivots.
7. **Impostor display.** Frame blending, parallax, strip cutting per view, lighting from the baked normals,
   translucency from the mask atlas, mobile variant; and where the strip bounds should live for a shader (see
   the open question in `unity-impostor-shader`).
8. **Engine plumbing.** For Unity 6 URP: SRP Batcher and GPU instancing rules, Forward+ and deferred, the passes a
   lit shader needs (forward, shadow, depth, depth-normals, motion vectors, meta), and what Shader Graph can and
   cannot express (vertex data access, custom interpolators, arrays, keywords). Same list, shorter, for Unreal
   materials and Godot 4 shaders.

The study ends with a **feature table**: one row per feature, with its visual value, its cost, the engines that
can do it, and a verdict of *first version*, *later* or *no*.

## Open questions

- Which Unity version and render pipeline does the first target project use (URP only, or also the built-in
  pipeline and HDRP later)?
- Target hardware of the first project: desktop only, or also mobile / WebGL? It decides how much goes into
  keywords and how strict the texture-sample budget is.
- Should the research also cover a terrain/detail system hand-off for grass (Unity terrain details, GPU instancer),
  or only the shader?

## Draft acceptance

- `knowledge/research/vegetation-shaders.md` exists, every claim has a source, and the feature table has a verdict
  per row.
- The Unity, Unreal and Godot shader items are updated from the table: their proposals list only features marked
  *first version*.
- The owner has read the table and confirmed the first-version cut.
