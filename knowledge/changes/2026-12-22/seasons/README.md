---
type: Change
title: Seasons
description: One project built in spring, summer, autumn or winter, with leaf colours, pictures and fallen leaves per material.
tags: [seasons, leaves, material, export, species]
---

# Seasons

- Task: owner's request (2026-12-22); roadmap `seasons`.

## What changed

- `tree_output.season` and `pbr_material.seasons` (`treegen/seasons.py`): [`seasons.md`](../../../product/seasons.md).
- 12 deciduous species and the base presets carry a temperate set, each with its autumn colour.
- `askrgarden-cli export --season <name|all>`. **Season** menu in the 3D view, **Leaves by season** in the material.
- A param at its default no longer changes `content_key`, so new params do not invalidate the pictures of saved projects.

## Checks

- `tests/test_seasons.py` (5, one runs the CLI for all four), `web/tests/seasons.test.ts`; UI smoke; oak and maple looked at in every season.

## Not done

- One model with a season value in the shader.
