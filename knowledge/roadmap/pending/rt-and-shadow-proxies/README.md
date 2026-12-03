---
type: Reference
title: rt-and-shadow-proxies
description: Ray-tracing and shadow proxy LODs.
tags: [roadmap, pending]
---

# rt-and-shadow-proxies

**Status:** pending · **Priority:** — · **Created:** 2026-12-03 · **Updated:** 2026-12-03 · **Depends on:** engine-data-and-lods · **Origin:** industry talks research, 2026-12-03

## Goal

Ray-tracing and shadow proxy LODs.

## What exists today

—

## Proposal

Bake average alpha coverage per leaf mesh and emit an opaque approximation LOD (cards scaled by coverage, no alpha test, no wind) for ray tracing and distant shadows; published measurements show large cost savings against alpha-tested ray tracing.

## Acceptance (draft)

To be written when the item is scheduled.
