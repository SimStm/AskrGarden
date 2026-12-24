---
type: Change
title: Octahedral impostors drawn by several processes
description: The impostor bake shares its frames among copies of the program; same bytes, 2.5 to 4 times faster. What was measured about threads, processes and the GPU.
tags: [impostor, performance, processes, gpu]
---

# Octahedral impostors drawn by several processes

- Task: owner's request (2026-12-23): make the impostors faster, by several cores or by the GPU, whichever is better.

## What was measured

Core i7-10700K (8 cores), 8 x 8 frames, editor and other programs open:

| Tree | Frame | One process | 8 processes |
| --- | --- | --- | --- |
| Textured broadleaf, 11,865 triangles | 256 px | 15 to 24 s | 5.7 to 6.3 s |
| English oak, 57,374 triangles | 256 px | 31.6 s | 11.7 s |
| English oak, 57,374 triangles | 512 px | 104 s | 34.6 s |

- **Threads** stop at 2 times, with 4 or with 12 of them: numpy works in thousands of short calls, and the threads wait
  for the interpreter between two calls. A rasteriser with fewer, longer calls was tried too: no gain.
- **Processes** scale until the memory is the limit (the cost of a frame grows from 0.26 to 0.38 s with 8 at once).
- **GPU:** the fastest by far on paper, not chosen. It needs a new dependency in the core (`moderngl` or `wgpu`) or the
  editor's window open, which the command line, the MCP server and Blender do not have, and two graphics cards do not
  write the same bytes, which the project promises. It stays possible as an optional extra.

## What changed

- `treegen/frames.py`: draws the first frame, and when the rest would take more than 1.5 s starts copies of the program
  (`--draw-frames`), up to half of the logical cores and 8 at most. `TREEGEN_PROCESSES` sets another number; 1 turns it
  off. A copy that fails, or a host such as Blender where the program cannot be started again, only means that the frames
  are drawn here.
- `treegen/impostor.py`: a frame is one unit of work (draw, shrink, fill, strip bounds), so the memory no longer grows
  with the number of frames. 8-bit textures stay in bytes. The two pictures are packed at the same time.
- The files are the same, byte for byte, as before (`tests/test_impostor.py`).

Later the same day: Preferences → General → *Cores that draw impostors* sets the number (`cores` in the settings file, `/api/settings`);
`TREEGEN_PROCESSES` still wins.
