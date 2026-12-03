---
type: Reference
title: formats-obj-usd-fbx
description: OBJ, USD and FBX export; glTF, OBJ and FBX import; `mesh_input` node.
tags: [roadmap, done]
---

# formats-obj-usd-fbx

**Status:** done · **Priority:** 6 · **Created:** 2026-12-03 · **Updated:** 2026-12-03 · **Depends on:** mesh-and-glb · **Origin:** TreeGenerator plan, 2026-12-03

## Goal

OBJ, USD and FBX export; glTF, OBJ and FBX import; `mesh_input` node.

## What exists today

Own OBJ+MTL, USDA and binary FBX 7.4 writers; OBJ, FBX and glTF readers feeding `mesh_input`; `.treegenz` pack/unpack; optional `--fbx-via blender`. Checked by pytest round trips, the three.js loaders (`web/scripts/load-three.mjs`) and a Unity 6 batch import (`scripts/unity_fbx_check.py`): LOD Group, scale 1, UV sets, colours, materials. See `knowledge/changes/2026-12-03/formats-obj-usd-fbx/`.

## Proposal

- `treegen/io/obj.py` (OBJ+MTL in/out), `treegen/io/usda.py` (UsdPreviewSurface), `treegen/io/fbx.py` (binary 7.4 writer and 7.x reader).
- `mesh_input` node for custom cards and props.
- Optional `--fbx-via blender` when Blender is installed (needs the owner's yes to install).

## Acceptance (draft)

Round trips in pytest; three.js FBXLoader and OBJLoader read our files in a Node test; manual Unity FBX import check recorded.
