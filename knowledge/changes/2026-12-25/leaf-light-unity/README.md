---
type: Change
title: Leaves that look like leaves in Unity
description: Leaves no longer turn grey under a sky in URP; light comes through them in their own colour; the package imports without errors in HDRP-only projects and without the wind module.
tags: [change, okf, unity, urp, hdrp, shader, leaves]
---

# Leaves that look like leaves in Unity

## Grey leaves

Trees exported with an atlas (so with a roughness map) had grey-blue patches in the crown. Measured with the new check
`AskrCheck.Leaves` (a sky to mirror, the sun behind the viewer, at the side and behind the tree):

| Share of the light that is mirrored sky | before, map on | before, map off | now, map on | now, map off |
| --- | --- | --- | --- | --- |
| cottonwood, sun behind the viewer | 37 % | 8 % | 5 % | 2 % |
| cottonwood, sun behind the tree | 43 % | 11 % | 9 % | 3 % |
| blue spruce, sun behind the viewer | 56 % | 16 % | 15 % | 5 % |
| aspen in autumn, sun behind the viewer | 28 % | 5 % | 3 % | 1 % |

The map was not the cause, it only made it visible. The causes:

1. Leaf normals are bent towards the outside of the crown. Where such a normal faces away from the viewer, URP takes the
   leaf as seen edge-on and mirrors the sky at full strength.
2. Nothing hid the sky from a leaf inside a crown. The web preview has let only a quarter of it through since 1.6.0.
3. The back of a leaf negated the crown normal, so it was lit from the inside of the crown.
4. The atlas of library trees stores the light through a leaf as a grey amount. The shader used it as a colour: grey light.
5. A leaf shaded its own far side, so nothing shone through against the sun.

The rules of the new leaf light are in [`knowledge/product/unity-shaders.md`](../../../product/unity-shaders.md#leaves).
Materials of trees that are already in a project get it as they are, without setting the tree up again.

Cottonwood, aspen and blue spruce, with the sun behind the viewer and behind the tree. Above: before; below: now.

![Before and now](before-now.jpg)

## Also

- The impostor is drawn 30 % darker (`_LeafShade`): it has no shadows between its leaves and was up to twice as bright as
  the tree it replaces. `_LeafShade = 0` gives the old brightness.
- The roughness map is scaled by the material's roughness factor, as glTF says.
- `AskrVegetation.shader` and `AskrImpostor.shader` declare that they need URP (`PackageRequirements`): a project with only
  HDRP printed "Couldn't open include file" for each pass.
- `package.json` depends on `com.unity.modules.wind`: without the module `AskrWind.cs` did not compile.
- The graph generator knows `_AtlasMaxMip`, which had been added to the graph by hand and was lost when generating.

## Checked

Unity 6000.6, Windows, Direct3D 12, URP and HDRP 17.6:

- every pass of the four shaders compiles in URP; the graphs compile in HDRP in a project **without URP**, where the old
  package gives 9 shader errors and, without the wind module, does not compile;
- pictures of five trees: cottonwood, aspen and blue spruce (atlas), oak (library, no atlas), palm (own translucency map),
  and the graphs in URP;
- `AskrGpuForest` draws the same as GameObjects.

Not checked: the graphs' new look in an HDRP scene (compiled only); Unity 6000.0 and 6000.7.

Affected repository: AskrGarden.
