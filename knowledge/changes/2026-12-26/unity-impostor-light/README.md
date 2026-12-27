---
type: Change
title: An impostor with the light of its tree
description: The Unity impostor shades itself from its own atlas, shines like leaves and lets light through, so its brightness follows the tree with the sun at any side; leaf edges with MSAA.
tags: [change, okf, unity, urp, hdrp, shader, impostors, leaves]
---

# An impostor with the light of its tree

Seen from some sides the impostor was almost black, from others twice as bright as the tree it replaces. Measured with the new
check `AskrCheck.Match`: twelve trees of six species, the sun at five sides and three heights, brightness of the impostor divided by
the brightness of the mesh.

| | lowest | highest |
| --- | --- | --- |
| 1.6.1 | 0.14 | 1.97 |
| now, URP shaders | 0.58 | 1.39 |

Mesh above, impostor below; cottonwood and blue spruce with the sun behind the viewer, at the side, behind the tree, low, and
seen from above:

![Mesh above, impostor below](mesh-above-impostor-below.png)

## Causes and what changed

1. The card is flat and stood in its own shadow. Its shadow is now cast from the far side of the crown.
2. A crown throws a shadow on itself that no shadow map of a card can hold. The atlas already has the view from the sun, with its
   depth: the shader reads there how much crown the light went through (`_CrownShadow`).
3. The spread shine of many leaves and the light through them were missing.
4. `_LeafShade` of 1.6.1 darkened everything, the light of the sky included. `_SunShade` replaces it and dims only the sun. The
   name is new on purpose, so that saved values of the old one do not apply.

5. One pixel of an impostor holds many leaves, and they do not all face the way of their mean normal. Lit as one surface the crown was
   too bright with the sun behind the viewer and too dark from the side. 15 % of the leaves of a pixel now take the same light from every
   side.

The rules are in [`knowledge/product/unity-shaders.md`](../../../product/unity-shaders.md#light-on-the-impostor). Trees already in a
project get it with the package. A tint that was set to correct the impostor stays: set it back to white.

The Shader Graph version does the same before its Lit surface, less exactly.

## Leaf edges with MSAA

On a camera with MSAA, URP keeps half a pixel more around a cut-out, for alpha to coverage to thin out. The vegetation shader did
that also with alpha to coverage off: fat leaves with a dark rim. Fixed, and the importer turns alpha to coverage on for leaves.

## Checked

Unity 6000.6, Windows, Direct3D 12, URP and HDRP 17.6: every pass compiles; the twelve trees above in URP; the graphs in URP with
five trees (0.55 to 1.60 times the brightness of the mesh: a Lit surface has no light through leaves).

HDRP, looked at for the first time by an automated run (`AskrCheck.MatchHdrp`, a plain sky, one sun): the impostor has the shape,
the shadow and 0.53 to 1.58 times the brightness of the mesh, five trees.

Unity 6000.0, 6000.7 and a build: `../unity-versions/README.md`.

Affected repository: AskrGarden.
