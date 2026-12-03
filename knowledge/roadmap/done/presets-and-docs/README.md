---
type: Reference
title: presets-and-docs
description: Sample trees, user guide and README screenshots.
tags: [roadmap, done]
---

# presets-and-docs

**Status:** done · **Priority:** 9 · **Created:** 2026-12-03 · **Updated:** 2026-12-03 · **Depends on:** impostor-lod · **Origin:** TreeGenerator plan, 2026-12-03

## Goal

Sample trees, user guide and README screenshots.

## What exists today

Delivered in slice 9 (`knowledge/changes/2026-12-03/presets-and-docs/`): five presets in `treegen/presets.py` (broadleaf, conifer, birch, bush, colonized) with a two-row graph layout and `samples/*.treegen.json`; README user guide (presets, step by step, textures, Unity, CLI reference, known limitations) with `docs/images/editor.png` and `docs/images/impostor.png`; final validation recorded in the change bundle.

## Proposal

- Final validation of the whole tool (CLI, editor, every export, Unity import checks).
- 4 presets: broadleaf, conifer, slender birch-like, bush (our own parameters).
- README: install, quick starts, how to build a tree step by step, texture guide, Unity notes, CLI reference.
- Screenshots in `docs/images/`.

## Acceptance (draft)

Every preset builds and exports; README commands run as written.
