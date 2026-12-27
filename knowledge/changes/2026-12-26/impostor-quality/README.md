---
type: Change
title: Impostor quality at export, and a sharper impostor in Unity
description: Four qualities of the impostor in the export dialog, the command line, HTTP and MCP; the Unity shader reads the atlas sharper and gives the crown its contrast.
tags: [change, okf, impostors, export, unity, shader, quality]
---

# Impostor quality at export, and a sharper impostor in Unity

Impostors looked blocky up close. The bake decides most of it: a tree of 20 m baked with 128 px per view has 16 cm per texel.

## The app

**Impostor quality** in the export dialog, `--impostor-quality`, the HTTP API and the MCP tools:

| Quality | Views per side × pixels | Memory on the graphics card |
| --- | --- | --- |
| Light | 8 × 128 | about 2 MB |
| Standard (default) | 8 × 256 | about 7 MB |
| High | 16 × 256 | about 27 MB |
| Max | 16 × 512 | about 107 MB |

More views beat more pixels: 16 × 256 is closer to the tree than 8 × 512 with the same memory. The time to draw is the same for all.

## The Unity shader

Same atlas, sharper picture: three parallax steps, squared blend weights, the colour of the nearest surface where the views
disagree, and mip maps read 0.7 levels sharper (`_AtlasSharpness`). The crown's shaded side is darker, like the mesh's.

Rules: [`impostors.md`](../../../product/impostors.md), [`unity-shaders.md`](../../../product/unity-shaders.md#sharpness-of-the-impostor).

## Checked

`AskrCheck.Quality`, birch, spruce and maple against their LOD0 at the size where the impostor takes over (160 px, MSAA 4x), average.
Outline: share of pixels that differ, lower is better. Likeness: 1 is the same picture.

| Bake | outline | likeness |
| --- | --- | --- |
| Light, 8 × 128 | 0.27 | 0.48 |
| Standard, 8 × 256 | 0.20 | 0.53 |
| 8 × 512 | 0.19 | 0.55 |
| High, 16 × 256 | 0.16 | 0.61 |

Known limit: the crown still has about 60 to 70 % of the mesh's contrast between its lit and its shaded side. More contrast made the
brightness leave the limits of `AskrCheck.Match`. Max (16 × 512) was not in this comparison.

The Python suite, the web tests and the type check pass; the export dialog was looked at in the running app.

Trees exported before need a new export for a higher quality; the shader part comes with the package.

Affected repository: AskrGarden.
