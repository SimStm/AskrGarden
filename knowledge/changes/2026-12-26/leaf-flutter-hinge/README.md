---
type: Change
title: Leaves stay on their twigs in strong wind
description: The leaf flutter turns a leaf about its base instead of shifting it, in Unity, Godot, Unreal and the preview.
tags: [change, okf, wind, unity, godot, unreal, preview, leaves]
---

# Leaves stay on their twigs in strong wind

The flutter moved the whole leaf along its normal, base included, by up to 5 cm. In a storm the leaves came off the twigs five
times a second. The exported flutter weight already tells the base (0.5) from the tip (1) and from wood (at most 0.35), so the
shaders now use `saturate(2 * weight - 1)`: the base and the wood stay, the tip moves as before.

Same line in `AskrWind.hlsl` (Unity), `askr_wind.gdshaderinc` (Godot), `AskrVegetation.ush` (Unreal) and `viewportWind.ts` (preview).
No new export is needed, except for trees whose leaves are your own meshes (*Custom* cards) and palm fronds: their weight started at 0
instead of 0.5, so only their outer half moves until they are exported again. Data: [`knowledge/product/engine-data.md`](../../../product/engine-data.md).

## Checked

The Unity shaders compile; the preview was built and its tests pass.

Not checked: Godot and Unreal with the new line, and the motion by eye in a real scene.

Affected repository: AskrGarden.
