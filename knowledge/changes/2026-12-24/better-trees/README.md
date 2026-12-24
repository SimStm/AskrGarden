---
type: Change
title: Better looking trees
description: The 41 species and the base samples redone with twig pictures, own bark colours, root flares and retuned shapes.
tags: [species, library, samples, textures]
---

# Better looking trees

## Why

The species had one card per leaf (or per large sprig), the same bark colour for many trees, cone-shaped trunk feet, and crowns that
looked thin or made of blocks. The base samples were plain coloured squares.

## What changed

- `scripts/make_leaf_twigs.py` (new) composes our own leaf pictures into 26 twig pictures of four cells, with turned
  normals: `samples/library/textures/{twig_*,strand_willow,frond_palm}/`. Needs Pillow and SciPy, so it runs with the
  PBRGenerator environment. `treegen/leaf_outlines.py` was written again for them.
- `treegen/species.py`: nearly every species has new sizes, counts and shapes; `BARK_TINT` per species; `FOOT` (root
  flare with ridges and trunk relief); palms with joined frond pieces; a baobab profile; buttresses on kapok, fig and bald
  cypress; a banana leaf that bends; shorter fig roots; araucaria tufts at the branch ends.
- `scripts/make_samples.py`: broadleaf, colonized, forked oak, birch, conifer and bush use library bark and twigs; the fern
  and the grass tuft are new graphs. The presets in `treegen/presets.py` did not change.
- `opposite` placement (`treegen/nodes/generators.py`): each pair turns 90° from the one before. A wrong half turn cancelled it,
  so maple, ipe and mangrove grew flat, in one plane. **Trees that use this placement change shape.**
- The roadmap left this repository (`knowledge/rules/roadmap.md`).
- Editor: resetting a parameter right after typing it is its own undo step. It used to join the edit before it, so Ctrl+Z
  undid both.

## Checks

- `tests/test_species.py` with `TREEGEN_FULL_SPECIES=1`: height within 20 %, LOD0 under 150k triangles, same bytes.
- Contact sheet of all species looked at: `docs/images/species.jpg`.
