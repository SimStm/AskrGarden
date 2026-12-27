---
type: Change
title: Docs with a highlighted TL;DR and one page per node
description: Every guide has the same layout, each node has its own page, and the check enforces it.
tags: [change, okf, docs]
---

# Docs with a highlighted TL;DR and one page per node

The guides had different openings and endings, and the settings of a node were only in one long reference page. Now every page opens with an introduction and a highlighted **TL;DR**, a guide ends with **Troubleshooting** and **Related**, and each of the 23 nodes has a page with all of its settings, defaults and ranges.

- `docs/site/scripts/pages.mjs` lists the pages; the sidebar, the build and the check read it. A page missing from it is an error.
- `scripts/docs_node_pages.py`, called by `docs_nodes.py`, writes `docs/site/nodes/` in both languages from the node registry.
- `npm run check` in `docs/site` enforces the layout, equal languages, links, anchors and pictures. The layout is written in `docs/site/README.md`.
- Corrected: *LODs and wind data* said no engine shader reads the wind layout; the shaders for Unity, Godot and Unreal do.

## Pending

Nine guides still have the old layout and only print a warning (`exempt.pending` in `pages.mjs`): impostors, engine shaders, the two Unity package pages, the export dialog, the manifest, variants, limitations and the far forest tutorial.

## Checked

`npm run docs:build`: 74 pages in each language, no error. Pages opened in Chrome in both languages, light and dark.
