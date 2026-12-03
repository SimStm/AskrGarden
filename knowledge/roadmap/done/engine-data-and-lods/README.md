---
type: Reference
title: engine-data-and-lods
description: Wind vertex data, LOD chain, crown normals and AO.
tags: [roadmap, done]
---

# engine-data-and-lods

**Status:** done · **Priority:** 7 · **Created:** 2026-12-03 · **Updated:** 2026-12-03 · **Depends on:** mesh-and-glb · **Origin:** TreeGenerator plan, 2026-12-03

## Goal

Wind vertex data, LOD chain, crown normals and AO.

## What exists today

Wind layout `treegen_wind_v1` in glTF, FBX and USD; skeleton-driven LODs with leaf area kept; crown normals and AO; card clusters; shadow proxies (glTF, FBX); collision capsules and placement metadata in `<name>_export.json`. Guarded by `tests/test_engine_data.py`; Unity import notes in `knowledge/product/engine-data.md`.

## Proposal

- Layout `treegen_wind_v1` (`knowledge/product/engine-data.md`) in glTF and FBX.
- LODs from the skeleton (drop thin stems, fewer segments, merged cards keeping leaf area); `_LOD<n>` naming.
- Crown normals and baked crown AO for leaves.
- Card clusters for far LODs, optional shadow-proxy mesh per LOD, collision capsules and placement metadata in `<name>_export.json`.

## Acceptance (draft)

pytest on channel ranges and LOD triangle budgets; viewport shows each LOD.
