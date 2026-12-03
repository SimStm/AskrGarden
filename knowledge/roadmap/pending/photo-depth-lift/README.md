---
type: Plan
title: Photo depth lift — 3D branch directions from a small CPU depth model
description: Optional add-on to photo-reference that estimates depth from the photo with a small model run on the CPU, so the traced limbs get their 3D direction instead of being spread around the trunk at random.
tags: [roadmap, photo, depth, onnx, inverse-modelling]
---

# Photo depth lift: 3D branch directions from a CPU depth model

**Status:** pending · **Priority:** — · **Created:** 2026-12-03 · **Updated:** 2026-12-03 · **Depends on:** photo-reference · **Origin:** owner request (2026-12-03), "Camada B" of the photo-to-tree discussion

## Goal

With one photo, `photo-reference` knows where each limb goes on the picture plane, but not whether it points toward
or away from the camera. It has to spread the limbs around the trunk by a rule. A monocular depth model estimates a
depth value for every pixel. Sampling that depth along each traced stroke gives the limb's 3D direction, so the
fitted tree matches the photo from more angles.

It is optional and off by default: everything in `photo-reference` must still work without it.

## Today

- Nothing yet; this builds on the strokes, masks and scale of `photo-reference`.
- The core is numpy only (`AGENTS.md`, code quality bar); a model runtime is a new dependency.

## Proposal

- **Model:** a small monocular depth model exported to ONNX, run on the CPU.
  - Candidate: a "small" variant of the Depth Anything family, about 25M parameters and about 100 MB.
  - Check the licence of the exact weights before choosing: some variants are non-commercial.
  - Target: under about 2 s for a 518-pixel input on a laptop CPU.
- **Runtime:** `onnxruntime` (CPU build) as an **optional extra**, `requirements-photo.txt`, never imported by the
  core unless the feature is used.
- **Installation:** the model file is downloaded on demand into `.cache/models/` (inside the repository folder), with
  its checksum recorded. It is never committed or bundled.
- **Lift (`treegen/fit/depth.py`):**
  - Depth is relative. Scale it so the trunk stroke sits at depth 0 and the crown's depth spread matches the crown
    width (assumes a roughly round crown). With a side photo, use the side view's measured width instead.
  - Each stroke point gets a z from the median depth in a small window, inside the bark mask only.
  - The 3D polylines replace the picture-plane guess. The azimuth of each first-level limb then becomes fitted
    phyllotaxis/rotation values, or, preferred, explicit guide stems; see the open question on explicit stems.
- **Editor:**
  - a "Use depth" toggle in the Photo reference panel;
  - the depth map shown as a greyscale overlay;
  - the lifted strokes drawn in the 3D viewport over the tree.

## Open questions

- **Explicit stems:** should fitted first-level limbs become explicit stems (a "guide stems" node that takes
  polylines, new) instead of parameters of `branches`? That is more faithful, but less procedural.
- **Weights:** which exact weights (size, licence, accuracy on vegetation)? Benchmark two or three on a few tree
  photos first.
- **Owner's yes needed:**
  - the dependency (`onnxruntime`);
  - the model download, which is over 50 MB.

## Draft acceptance

- **Fig-tree example:** with depth on, the fitted tree seen from 90° to the side looks plausible:
  - limbs reach toward and away from the camera, not only sideways;
  - the crown depth is within 25 % of its width.
- **Speed:** depth plus lift under 5 s on the development machine (CPU).
- **Without the extra:** the editor and CLI hide the option and nothing breaks; the tests skip cleanly.
- **Docs:**
  - the install steps in the README;
  - the model name, licence and source in `knowledge/research/sources.md`.
