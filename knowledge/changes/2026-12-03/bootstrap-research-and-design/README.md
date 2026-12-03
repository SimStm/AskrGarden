---
type: Reference
title: Bootstrap, research and design
description: Repository bootstrap (AGENTS.md + knowledge/), research with sources, and the product design before implementation.
tags: [change, okf, bootstrap, research, design]
---

# Bootstrap, research and design

## Summary

Created the repository's agent docs and knowledge tree (skill `bootstrap-agents-knowledge`), researched market tree
tools, papers and real-time rendering talks, and file formats (with sources in `knowledge/research/`), and wrote the
product design and the implementation roadmap. No code yet.

## Issues / tasks

| Id | URL |
| --- | --- |
| unity.playbook thread `criar-o-treegenerator-gerador-de-arvores-por-nodes` (project driver2driving) | — (local hub file) |

## Affected repositories

- `tree-generator`

## Product knowledge

- `knowledge/product/` (all files), `knowledge/rules/`, `knowledge/roadmap/`.

## Notes

- Research ran on 2026-12-03 with Firecrawl until its daily credits ran out, then WebFetch/WebSearch. Lower-confidence
  claims are marked in the research files; open items are listed at the end of `file-formats-and-fbx.md` and
  `research-implications.md`. Three researchers wrote `sources.md` in parallel and overwrote each other, so the table
  was rebuilt from the URLs cited in each file.
- Second pass the same day, at the owner's request, with the Firecrawl MCP configured in Claude Code (`mcp__firecrawl__*`):
  its `scrape` works, its `search` answers "Invalid request body" for any input, so pages were scraped by URL. Each
  research file got an `## Addendum 2026-12-03 — verified with Firecrawl MCP`. Product changes from it: no
  `KHR_materials_diffuse_transmission` (unsupported by glTFast/three.js/validator), wind data only in `COLOR_0` and
  UV sets, `EXT_mesh_gpu_instancing` usable later, space-colonization radii in multiples of the step, pipe exponent
  2–3 with no measured tree value, Unreal AO note, mobile impostor mode, growth-sim `lambda` range.
- Third pass the same day, after the owner fixed the MCP's `search`: industry talks (`industry-talks-*.md`): Horizon
  Zero Dawn vegetation (full deck), Forbidden West, God of War wind, Uncharted 4, Ghost of Tsushima, Far Cry 5, Avatar,
  AC Shadows, Alan Wake 2, Flight Simulator, Nanite foliage, hashed alpha, NVIDIA HPG 2026. Product changes: LOD budget
  reference, card clusters, shadow proxies, collision capsules and placement metadata, wind amplitude per LOD, leaf
  atlas dilation and feathered alpha, `tint_mask` slot, Unity shader notes; new roadmap items `bone-export`,
  `seasons`, `variants-batch`, `rt-and-shadow-proxies`, `assembly-export`. Sites behind anti-bot or login were not
  worked around; they are listed in each file's "Not reachable".
- Owner request (2026-12-03): octahedral impostors exported in the same build as the mesh LODs, as slice 8 (before
  final validation and docs, now slice 9). Design: `knowledge/product/impostors.md`; owner-provided demo noted in
  `knowledge/research/impostors-kvyverse.md`.
- Follow-up (same day): the owner pasted the Kvyverse tutorial text. The research note now summarises its method in
  our own words. The product doc takes its conventions:
  - grid points on cell corners, even `N` only;
  - capture sphere, ortho `2R`, depth `(Z − R) / 2R`;
  - packed per-frame strip bounds and silhouette radii;
  - nearest-first depth fill and RGB kept under zero alpha;
  - a shader that does per-view strip cutout, uses a per-fragment parallax ray, and takes the mip level from the
    unshifted UV.
- Decisions taken here (owner to confirm with the plan): native format = one JSON document; FBX = own binary 7.4
  writer with Blender headless as opt-in fallback; glTF/OBJ/USDA writers hand-written; numpy-only core.
