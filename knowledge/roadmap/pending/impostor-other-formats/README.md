---
type: Plan
title: Impostor card in FBX, OBJ and USD
description: Write the impostor card mesh into the FBX, OBJ and USDA exports, as the GLB already does.
tags: [roadmap, impostors, export, fbx, usd]
---

# Impostor card in FBX, OBJ and USD

**Status:** pending · **Priority:** — · **Created:** 2026-12-03 · **Updated:** 2026-12-03 · **Depends on:** impostor-lod · **Origin:** slice 8 (impostor-lod) leftover

## Goal

An FBX import into Unity gets the impostor as the last level of the LOD Group, without the GLB route.

## Today

- `treegen/impostor.py` bakes the atlases and builds the card (`Impostor.card_mesh()`); `treegen/io/gltf.py` writes
  it as `<name>_LOD<n>_Impostor` with its metadata in `extras`.
- `treegen/io/fbx.py`, `obj.py` and `usda.py` ignore the impostor; `treegen/export.py` still writes the atlases and
  `<name>_export.json` (with the impostor metadata) for every format.

## Proposal

- FBX: add the card as a `<name>_LOD<n>_Impostor` model so Unity's LOD Group picks it up as the last level; one
  material with the BaseColor atlas linked as DiffuseColor and TransparentColor.
- OBJ and USDA: one more file per format for the card (same pattern as the per-LOD files).
- Check with `scripts/unity_fbx_check.py` that the LOD Group gets one more level.

## Draft acceptance

- Unity import of the FBX shows N mesh LODs + the impostor card in the LOD Group.
- three.js loaders read the card from every format (`web/scripts/load-three.mjs`).
