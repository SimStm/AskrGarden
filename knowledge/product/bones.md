---
type: Concept
title: Bones
description: An optional skeleton for physics or animation - which stems get bones, how vertices follow them, and which formats carry it.
tags: [product, bones, skinning, export, fbx, gltf]
---

# Bones

The wind shader moves trees without bones and is far cheaper. Bones are for what it cannot do: a tree that falls, a branch
pushed by a player, a keyframed animation. Off by default. Code: `treegen/bones.py`.

| Param of `tree_output` | Meaning |
| --- | --- |
| `bones` | export bones |
| `bone_levels` | deepest level that gets bones (0 = trunk only) |
| `bones_per_stem` | on the longest stem; shorter ones get fewer |
| `bones_max` | in all; the biggest branches first |

## How it works

- A `root` at the origin, then a chain on each chosen stem, named `<node>_<stem>_<number>`. The bone of a branch hangs from
  the bone of the place it grows on. +Y goes from head to tail.
- A vertex follows the bone nearest to it along its own stem, shared with the next one near their joint (two bones at
  most). A leaf, or a branch without bones, follows the place it grows on.
- The stem of a vertex is found by its **wind pivot**, the first point of its stem in every LOD, so all LODs share one
  skeleton and the wind data stays as it was.
- Shares under 0.01 are dropped: engines drop them too and do not always give the rest to the other bone.

## Formats

| Format | Bones |
| --- | --- |
| FBX | limb nodes, skin clusters, bind pose |
| GLB / glTF | `skins`, `JOINTS_0`, `WEIGHTS_0` |
| OBJ, USD, FBX through Blender | not written; the export warns |

`<name>_export.json` lists them in `bones` (name, parent, head, tail, radius, level). Previews never carry the skin: the
editor draws the skeleton from the metadata.

## Editor

**Wind** workspace, tab **Skeleton**: turn bones on, the three numbers, and the list; picking a bone highlights its branch
in the 3D view. The wind stands still there, so the skeleton and the tree match.

## Checks

Unity 6000.6 imports the oak with 32 bones as skinned meshes in an LOD Group of 3; turning a bone moves its branch and
the wind channels are kept (`scripts/unity_fbx_check.py`). At rest a vertex can be up to about 6 mm off on a 20 m tree,
from Unity's own conversion of the bones; the weights add up to 1.

## Physics and sway in Unity

`Assets > AskrGarden > Make Physics And Sway Prefabs` (`AskrBoneSetup.cs`) reads `bones` of `<name>_export.json`:

- `<name>_Physics.prefab`: one rigid body per bone (mass of green wood, 800 kg/m3), a capsule and a spring joint. The springs swing
  what they carry at the frequencies of the wind profile. `AskrBones.Push(point, impulse)` pushes the nearest branch;
  `AskrBones.Fell(direction)` cuts the tree: gravity comes on, the trunk turns about its foot and the crown gives way.
  Gravity is off while it stands: the exported shape already carries its weight.
- `<name>_Sway.prefab`: an Animator that loops `<name>_Sway.anim`, 8 seconds baked from the wind profile.
- Both use copies of the materials with the shader wind off (`*_Bones.mat`).

Checked by `scripts/unity_shader_check.py --method AskrBonesCheck.Run --tree DIR`: an oak with 25 bones and 17 t stands within 2 mm for
5 s, a pushed branch moves 2.4 m and comes back, the felled tree lies still after 16 s with joints open by 2 cm at most, the
sway meets its start. The stump collider is switched off when the tree is cut: inside the ground it threw the tree back up.

## Limits

- The files carry the skeleton and the weights only. Joints, colliders and a sway are made in Unity (below), not in Godot,
  Unreal or Blender.
- A skinned tree and the wind shader should not both move the same tree.
- Unreal was not tried. Godot 4.8 (GLB and FBX) works.
