---
type: Change
title: Wind numbers that belong to the tree
description: How far and how fast a tree moves is now a param of the tree, exported as wind.profile and used by the preview and the three engine packages.
tags: [wind, engine, unity, godot, unreal, export]
---

# Wind numbers that belong to the tree

- Task: owner's request (2026-12-22): wind simulation on a par with dedicated tree tools.

## What changed

- `tree_output` group `wind` (8 params), exported as `wind.profile`: [`engine-data.md`](../../../product/engine-data.md).
- Two motions the shaders did not have: how far each branch leaves the wind direction, and leaves swinging in their own plane.
- Unity (HLSL and Shader Graph), Godot and Unreal read the profile. No profile = the old numbers, so existing exports move as before.
- The preview moves with the same formulas. **Conditions** and **Gusts** are only preview settings.

## Checks

- `tests/test_wind_profile.py`, `web/tests/windModel.test.ts`.
- Unity 6000.6: the 4 shaders compile with 0 errors (`scripts/unity_shader_check.py`).

## Not done

- The motion was not watched inside Unity.
- Godot and Unreal are not installed here: those files were never run.
