---
type: Change
title: Impostors drawn by the graphics card
description: The graphics card draws the impostor frames, in shaders through wgpu; 64 frames in under a second. The cores take over without one.
tags: [impostor, performance, gpu, wgpu, dependency]
---

# Impostors drawn by the graphics card

- Task: faster impostors. The owner agreed to a new library and, if needed, a second renderer (2026-12-23).

## Decision

- **Library: `wgpu`** (WebGPU for Python, BSD-2; 10.6 MB with its native library, plus `cffi`). It runs on any maker's card
  through Direct3D 12, Vulkan or Metal, needs no window, and its package brings its own PyInstaller hook.
  - `cupy`: NVIDIA only and hundreds of MB. `moderngl`: OpenGL, deprecated on macOS and without compute shaders there.
  - The WebGL of the app window: no help to the command line or the MCP server.
- **The second renderer is small** and covers only the impostor frames: the pass that `impostor._render_frame` does, then
  the averaging, outline filling and byte writing. Drawing alone was not enough: the rest took 0.85 s of each 512 px frame.
- **On by default, for impostors only** (owner, 2026-12-24). Cards round differently, so `TREEGEN_GPU=0` gives the same bytes on
  every computer: tests, samples and the library use it. Thumbnails stay on numpy: opening the card costs more than one small
  picture.
- **No card, or a card that stops:** the cores draw that impostor, the setting goes off and is saved, and the editor says so in a
  dialog, once. Turning it on again in the preferences tries the card again.

## Measured

RTX 3060 Ti against an i7-10700K, 8 x 8 frames:

| Tree | Frame | 8 processes | Card, first bake | Card, next ones |
| --- | --- | --- | --- | --- |
| Forked oak, 48,316 triangles | 256 px | 22.0 s | 14.1 s | 0.61 s |
| Textured broadleaf, 13,159 triangles | 512 px | 24.3 s | 5.1 s | 0.72 s |

Pixels more than 2/255 apart: colour 0.003% and 1.3%, normals 0.2% and 2.2%. Strip data equal in 63 and 64 of 64 frames.

## What changed

- `treegen/gpu.py`: finds the card, uploads the meshes, draws. Any failure returns None and `frames.draw` takes over.
- Server setting `gpu` (refused with the reason when there is no card), toggle in Preferences → General, `TREEGEN_GPU`.
- `gpu.on_give_up` tells the server; `gpu_notice` in the answers of `/api/impostor` and `/api/export` tells the editor until it
  posts `gpu_notice_read` to `/api/settings`.
- `requirements-gpu.txt`, included by `requirements-build.txt`; licences in `THIRD_PARTY_NOTICES.txt`.
