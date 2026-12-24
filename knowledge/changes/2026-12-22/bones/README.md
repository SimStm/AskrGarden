---
type: Change
title: Bones
description: Optional skeleton with skin weights in FBX and glTF, and a tab that shows it in the editor.
tags: [bones, skinning, fbx, gltf, export]
---

# Bones

- Task: owner's request (2026-12-22); roadmap `bone-export`.

## What changed

- `tree_output` group `bones` (`treegen/bones.py`), written by the FBX and glTF writers and listed in the metadata:
  [`bones.md`](../../../product/bones.md).
- **Skeleton** tab in the Wind workspace.
- Fixed before release: the preview carried the skin too (270 KB more on the sample tree) and loaded the tree again when bones were turned on.

## Checks

- `tests/test_bones.py`; UI smoke.
- Unity 6000.6, oak with 32 bones: LOD Group of 3 skinned meshes, a turned bone moves its branch, wind channels kept.

## Not done

- Joints, colliders, animation. Unreal, Godot and Blender are not installed here.
