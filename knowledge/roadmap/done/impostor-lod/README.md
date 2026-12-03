---
type: Reference
title: impostor-lod
description: Billboard / hemi-octahedral impostor final LOD.
tags: [roadmap, done]
---

# impostor-lod

**Status:** done · **Priority:** 8 · **Created:** 2026-12-03 · **Updated:** 2026-12-03 · **Depends on:** engine-data-and-lods · **Origin:** research; promoted to slice 8 by the owner on 2026-12-03

## Goal

Billboard / hemi-octahedral impostor final LOD.

## What exists today

Delivered in slice 8 (`knowledge/changes/2026-12-03/impostor-lod/`): `treegen/impostor.py` (numpy bake, hemi/full grid, strip bounds, card with 1/2/4/8 strips), the card in GLB/glTF, atlases and metadata in every export, `POST /api/impostor` and the editor preview (`web/src/impostor.ts`), `tests/test_impostor.py`. Open elsewhere: the card in FBX/OBJ/USDA (`impostor-other-formats`) and the Unity reference shader with its import check (`unity-wind-shader`).

## Proposal

Render the tree from a hemi-octahedral grid of views (8x8 default) into albedo+alpha and normal+depth atlases, plus a card mesh and a Unity shader that blends three frames (`knowledge/research/realtime-rendering.md`). A mobile mode uses the nearest frame only, with a single parallax step.

## Design

`knowledge/product/impostors.md` (own numpy rasteriser, hemi-octahedral 8x8 default, colour+alpha and normal+depth atlases, strip card, 3-frame blend + depth parallax shader, editor preview).

## Acceptance (draft)

One `treegen export` writes LOD0..n plus the impostor (atlases, strip card, metadata); pytest checks frame layout, octahedral encode/decode round trip (grid points on cell corners, even `N` only), packed strip bounds (incl. the empty-row marker) and silhouette radii, RGB kept under zero alpha, depth filled nearest-first, determinism and the bake time budget; the editor shows impostor vs mesh; a Unity check with the reference shader is recorded. **Last implementation slice before final validation and docs.**
