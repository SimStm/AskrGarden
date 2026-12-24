---
type: Change
title: Preview rendering, better light and a cheaper frame
description: Light through leaves, crown occlusion, sky light, contact shadow, a shadow that follows the wind, smooth leaf edges and adaptive resolution, with the WebGL and WebGPU measurements behind the choice.
tags: [editor, viewport, rendering, performance, webgl, webgpu]
---

# Preview rendering, better light and a cheaper frame

- Task: owner's request (2026-12-22): make the preview extremely fast with full lighting, reflections and transparency,
  update the dependencies and find the best renderer for the web, WebGPU included.
- Repository: TreeGenerator (this one).

## What changed

- **Leaves:** sunlight passes through them (`viewportLight.ts`), and their cut-out edges are smoothed by the
  multisampled canvas (alpha to coverage) instead of being jagged. The canvas is opaque, so the coverage never shows
  the page behind it.
- **Crown:** the occlusion baked in `COLOR_0.a` darkens ambient light and reflections inside the crown.
- **Sky light:** ambient light and reflections of the scene look come from the app's own sky and ground colours. The
  flat backgrounds keep the neutral room.
- **Shadows:** the sun shadow moves with the wind (at most 60 updates a second), and the ground darkens softly under
  the crown and at the foot of the trunk.
- **Ground:** the 1 m grid is computed in the ground shader. It replaced 2,402 line segments, which cost 0.25 ms a
  frame and flickered far away. The sky is drawn last, only where it shows. The seam at the horizon is gone.
- **Adaptive resolution** (`viewportPace.ts`): when the graphics card needs more than 9 ms while the picture moves (or,
  without a GPU timer, when frames come slowly), the picture gets smaller, down to a half; at rest it is drawn at full size. Saved pictures are always full size.
- **Less work:** one draw per screen frame at most, none for a preview that is not on screen, and a rebuilt tree reuses
  the compiled shaders of the previous one.
- **Dependencies:** three 0.188, React Flow 13.1, lucide-react 1.94, radix-ui 1.9.1, TypeScript 7.1.2, Vite 8.4.5.

The exported files do not change; this is only how the editor shows them.

## WebGL or WebGPU

Median of three rounds of `node scripts/render_bench/run.mjs --trees 1,16,64,196 --rounds 3` (English oak, 76,183
triangles each, live 2048 shadow, 1720 x 1000 window, RTX 3060 Ti, headless Edge; other programs were running).

| Trees | GPU, WebGL | GPU, WebGPU | CPU, WebGL | CPU, WebGPU |
| --- | --- | --- | --- | --- |
| 1 | 0.42 ms | 0.39 ms | 0.2 ms | 0.8 ms |
| 16 | 2.92 ms | 2.71 ms | 0.2 ms | 0.7 ms |
| 64 | 7.86 ms | 6.64 ms | 0.2 ms | 0.9 ms |
| 196 | 17.86 ms | 15.05 ms | 0.2 ms | 0.9 ms |

The editor shows one tree, where WebGPU gains 0.03 ms on the graphics card and loses 0.6 ms on the processor, so **the
preview stays on WebGL 2**. WebGPU would also need every shader of the preview rewritten. It gains 7 to 16 % from 16
trees up: worth measuring again if the editor ever shows a whole forest.

## The editor's own frame

`node scripts/render_bench/editor.mjs --probe` (English oak, 1062 x 1940 pixels, same computer, median of 12 rounds, both
versions measured one after the other):

| | Before | Now |
| --- | --- | --- |
| Frame as each version draws it with wind | 0.53 ms (still shadow) | 0.50 ms (moving shadow) |
| Same, without re-making the shadow map | 0.53 ms | 0.40 ms |
| Grid alone | 0.25 ms | 0.03 ms |

So the new light and the moving shadow cost nothing extra on a good card. Without a graphics card (`--software`, sample
`broadleaf`) the moving picture went from 11 to 31 frames per second, at half the resolution until it rests. Browsers
without GPU timers use the pace of the frames for that rule.

## Checks

- `npm test` (22), type check and build pass. The UI smoke test passes in software (41 checks) and, with pictures, on
  the graphics card (43). It ran as a copy with its own output folder, because another session was running it too.
- The smoke test now frames the graph before dragging nodes and keeps the selection box away from the edges, where React
  Flow scrolls the graph. That race failed with the previous build as well.
- The full pytest suite was not run: no Python file changed here.
- README and guide pictures were made again.
