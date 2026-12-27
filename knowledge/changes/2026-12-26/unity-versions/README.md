---
type: Change
title: The Unity package works on Unity 6000.0, on 6000.7 and on Vulkan
description: The URP shaders compile on Unity 6000.0 again, leaves are whole on Vulkan without MSAA, and the shadow of small impostors no longer disappears, also with the shadow bias of Unity 6000.7.
tags: [change, okf, unity, urp, shader, vulkan, shadows]
---

# The Unity package works on Unity 6000.0, on 6000.7 and on Vulkan

The package says "Unity 6000.0 or newer", but it had only ever run on 6000.6 with Direct3D 12. The first run on 6000.0, on 6000.7
and on Vulkan found four faults:

1. **Unity 6000.0: the URP shaders did not compile.** They included `Fog.hlsl`, which URP 17.0 does not have, and asked for the
   Forward+ keyword by its newer name, so point lights would have been missing. `AskrPipeline.hlsl` now asks for what each version has.
2. **Vulkan without MSAA: leaves had a chequered pattern.** Vulkan applies alpha to coverage on a target with one sample, Direct3D 12
   does not. The lit pass now returns alpha 1 there, as the URP Lit shader does.
3. **The impostor of a bush had almost no shadow.** The card that casts it lay so low that the bias of the shadow map pushed it into the
   ground. It now stays above the ground by more than that bias.
4. **Unity 6000.7 pushes shadows differently.** New projects there start with a "slope scale" bias, which grows with the slope of the
   caster and which `_ShadowBias` no longer tells: a bush seen from far lost its shadow again. `AskrShadowLift` (in `AskrImpostor.hlsl`)
   knows both ways, for the URP shader and for the Shader Graph, which had a fixed distance and striped shadows in every version.

New checks: `AskrCheck.Lights` (Forward against Forward+, and fog) and `AskrCheck.Shadows` / `ShadowsGraph` (impostor
against mesh, from above, in every bias mode of the URP it runs on).

## Also fixed in Askr Forest before its first release

Found by a review of the code: two trees with the same mesh and other materials (an autumn variant) were drawn as one model; a second
forest drew the same trees again; another number of distances set by a script broke the drawing; materials without GPU Instancing would
have been invisible in a build (the Inspector now offers to turn it on, and a build falls back to the tree's own renderer).

Found by looking at a build from close by: the trunk of a near tree stood in its own shadow, with a zigzag at the base, because the
shadow came from a coarser mesh than the one that is seen. The closest trees now cast the shadow of their own mesh.

## Checked

- **Unity 6000.6, Direct3D 12, on a PC, with the released package:** every check of the package ran without errors in URP and HDRP, the
  new ones included.
- **Unity 6000.0 and 6000.7, Vulkan, on a Steam Deck:** every check passed with the package as it was before the last fix (the shadow of
  the closest trees in Askr Forest). The round after that fix is still to be done.
- **Known difference:** with the Shader Graph version of the impostor and a low sun, or the sun behind the tree, the impostor of some
  trees is up to about 1.5 times as bright as the mesh, or little more than half as bright. The URP shader stays within its limits.

Affected repository: AskrGarden.
