---
type: Change
title: Trees build and redraw several times faster
description: Batch random numbers, vectorised generators and cached textures make first builds and edits quicker with the same result.
tags: [core, performance, textures, thumbnails]
---

# Trees build and redraw several times faster

- Task: owner's request (2026-12-22): extremely fast rendering.
- Repository: TreeGenerator (this one).

## What changed

- Random numbers for many stems or leaves are drawn at once (`rng.doubles`), bit for bit the same as one stream each.
- Generators, leaf cards and tubes work on whole arrays instead of one stem at a time.
- Texture work (reading, resizing, packing) is kept between builds and done once per picture.
- Still Python and numpy; no new dependency.

## Checks

An imported oak with its textures, same computer:

| | Before | Now |
| --- | --- | --- |
| First build | 18.75 s | 3.63 s |
| Rebuild after an edit | 2.89 s | 0.16 s |
| Thumbnail | 37.9 s | 2.6 s |

`tests/test_rng_batch.py` compares the batch numbers with the streams.
