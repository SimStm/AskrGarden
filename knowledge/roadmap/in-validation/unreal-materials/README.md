---
type: Plan
title: Unreal Engine materials for wind, leaves and impostors
description: Reference Unreal materials (and an import guide) that read treegen's wind vertex data, leaf maps and impostor atlases.
tags: [roadmap, unreal, shader, wind, impostors]
---

# Unreal Engine materials for wind, leaves and impostors

**Status:** in-validation · **Priority:** — · **Created:** 2026-12-03 · **Updated:** 2026-12-04 · **Depends on:** vegetation-shader-research, unity-wind-shader and unity-impostor-shader (shares the maths) · **Origin:** owner request (2026-12-03): shaders for Unity, Unreal and Godot

## Implemented

Delivered 2026-12-04 under `engine/unreal/` (written from the Unreal 5 Python docs, **never run**: Unreal is not
installed): `AskrVegetation.ush`, `AskrImpostor.ush` (Custom node HLSL), `askr_build_materials.py` (builds
`MPC_AskrWind`, `M_AskrBark`, `M_AskrLeaves`, `M_AskrImpostor` and per-tree material instances, assigns slots and LOD
sizes), `askr_wind_controller.py` and a documented Blueprint recipe. The route is the Python script, not `.uasset`
files. Product doc: `knowledge/product/unreal-materials.md`. Still to check in Unreal 5 (list in
`engine/unreal/README.md`, "Not validated"): script API calls, the `/Project/` include mapping, the pivot axis mapping
after import (a guess), Two Sided Foliage leaves, the impostor port. Moves to done when the owner has run it.

## Goal

A tree exported from treegen and imported into Unreal Engine 5 sways with the wind data it already carries, shows
its leaves correctly (masked, two-sided, with translucency) and uses the impostor as its last LOD, without the user
building any material by hand.

## Today

- `knowledge/product/engine-data.md` documents the wind layout (vertex colour and UV sets 1–2) and `<name>_export.json`
  repeats it per export; `treegen/api.py` `wind_meaning()` is the source.
- `treegen/io/fbx.py` writes the FBX Unreal imports; nothing Unreal-specific ships.
- The impostor maths (grid direction ↔ atlas cell, three-view blend, one parallax step) exists in Python
  (`treegen/impostor.py`) and GLSL (`web/src/impostor.ts`).

## Proposal

- `engines/unreal/`: material functions as text assets or a small plugin, whichever imports cleanly without a
  marketplace dependency:
  - `MF_TreegenWind`: trunk bend, branch sway and leaf flutter from the vertex data, driven by a wind direction and
    speed parameter (a Material Parameter Collection);
  - `M_TreegenBark`, `M_TreegenLeaves` (Two Sided Foliage shading model, opacity mask, subsurface from the
    translucency map);
  - `M_TreegenImpostor`: octahedral impostor with depth offset.
- An import guide: FBX import options (LODs from `_LOD<n>`, vertex colours kept, no normal recompute), Nanite
  on/off notes, how the packed textures map to Unreal slots.
- Check on a real Unreal install (needs the owner's yes: it is a large download).

## Open questions

- Ship as `.uasset` (binary, tied to an engine version) or as a Python editor script that builds the materials?
  The script route stays text and versionable.
- Does Nanite foliage make the mesh LOD chain pointless for Unreal users? Then export one high LOD + the impostor.

## Draft acceptance

- The broadleaf and conifer samples sway in an Unreal 5 level with one material instance each, and switch to the
  impostor at distance with no visible pop in a recorded fly-by.
- The guide is in `knowledge/product/engine-data.md` and the README's engine section.
