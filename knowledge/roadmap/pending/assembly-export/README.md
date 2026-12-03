---
type: Reference
title: assembly-export
description: Export a tree as a base mesh plus instanced twig/leaf-cluster parts.
tags: [roadmap, pending]
---

# assembly-export

**Status:** pending · **Priority:** — · **Created:** 2026-12-03 · **Updated:** 2026-12-03 · **Depends on:** formats-obj-usd-fbx · **Origin:** industry talks research (UE Nanite foliage assemblies), 2026-12-03

## Goal

Keep repeated twigs and leaf clusters as instanced parts (glTF `EXT_mesh_gpu_instancing`, USD instancing) instead of
flattening them into one mesh, for engines that render geometry-heavy foliage.

## What exists today

—

## Proposal

A `tree_output` option that groups identical twig sub-graphs into prototypes and writes instances with transforms.

## Acceptance (draft)

To be written when the item is scheduled.
