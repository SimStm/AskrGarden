---
type: Reference
title: pbrgen-integration
description: Make textures with PBrokkR (installed or from source) from the editor; implemented and run with the installed PBrokkR from the CLI, the editor dialog still to check in a browser.
tags: [roadmap, in-validation]
---

# pbrgen-integration

**Status:** in-validation · **Priority:** — · **Created:** 2026-12-03 · **Updated:** 2026-12-20 · **Depends on:** pbr-materials · **Origin:** Owner's future list / research, 2026-12-03

## Goal

Call PBRGenerator (now PBrokkR) from the editor: "make bark from photo", then bind the result to the material.

## What exists today

- `treegen/pbrgen.py`: locates PBrokkR, the installed program or a checkout (saved setting, `TREEGEN_PBRGEN`, Forge
  apps registry, PATH, install folders, sibling folder; `treegen/interop.py`), runs it as a child process, imports the
  `.pbrpack` it writes with `treegen/texpack.py`.
- `treegen/server.py`: `GET /api/pbrgen`, `GET /api/pbrgen/options`, `POST /api/pbrgen/run`, the `pbrgen` setting and
  `POST /api/upload?kind=photo`.
- `web/src/components/PbrgenDialog.tsx`: **Make with PBrokkR…** under the material's manifest field, plus the location
  in Preferences > Files.
- `tests/test_pbrgen.py`: a fake CLI; no real PBrokkR needed.
- Product doc: `knowledge/product/pbrokkr-integration.md`.

## Still to check (why it is not done)

- A run with the real PBrokkR from the editor dialog (the editor was verified by type check and build only, not in a
  browser; the smoke test has no step for the dialog yet).
- Done 2026-12-20: `--pack`, `params --json` and the presets checked against the installed PBrokkR 1.0.2, and a bark
  set made by `askrgarden-cli make-textures` with only the program folder (no checkout); cross-repo bundle
  `knowledge/changes/2026-12-20/forge-app-contract/` in both repositories.

## Open questions

- A cancel button (kill the running process) and a non-blocking run (job id plus polling) for very long runs.
- A text prompt is not part of this: PBrokkR takes images.

## Acceptance (draft)

A bark set is made from a photo in the editor, bound to a `pbr_material`, and exports with its textures.
