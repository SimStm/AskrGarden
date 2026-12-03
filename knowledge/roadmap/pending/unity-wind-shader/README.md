---
type: Reference
title: unity-wind-shader
description: Reference URP shader for the wind layout and leaves.
tags: [roadmap, pending]
---

# unity-wind-shader

**Status:** pending · **Priority:** — · **Created:** 2026-12-03 · **Updated:** 2026-12-03 · **Depends on:** engine-data-and-lods · **Origin:** Owner's future list / research, 2026-12-03

## Goal

Reference URP shader for the wind layout and leaves.

## What exists today

—

## Proposal

Shader Graph or HLSL under `engine/unity/`: main bending, branch bending around the pivot, detail flutter, two-sided leaves, cheap translucency. Notes from published talks (`knowledge/research/industry-talks-*.md`):
- normals rotate with the bent vertices; two-sided leaves use the authored crown normals with the view-space Z flipped to face the camera;
- translucency as back-light × view-light angle × albedo × thickness × AO, with a light-wrap fallback;
- colour variation `tex * (2 * tint * mask + 1 - mask)` from `tint_mask` and a per-instance tint;
- optional global wind field texture and a global interaction texture, so a game can push foliage without changing the asset;
- alpha: coverage-preserving mips, optional alpha-to-coverage or hashed alpha; optional depth-prepass variant (validate in URP);
- debug views for pivots, levels and wind weights.

## Acceptance (draft)

Validated in Driver2Driving by the validation queue there.
