---
type: Change
title: Species library (41 trees, palms and shrubs with PBR textures)
description: Research of very different tree shapes, 41 species built from the existing nodes as presets and library projects, and their bark and leaf textures generated with an image model and processed with PBRGenerator.
tags: [change, presets, species, library, textures, pbrgen]
---

# Species library

- **Origin:** owner's request of 2026-12-03 (item 10 of the improvement list); thread
  `criar-o-treegenerator-gerador-de-arvores-por-nodes` of the unity.playbook hub (local file, no URL).
- **Repositories:** tree-generator. PBRGenerator (`pbr-generator`) was used as a tool, unchanged.

## What changed

- `knowledge/research/tree-species.md`: reference data for the species (height, trunk, crown shape, branching,
  leaves, bark), with sources.
- `treegen/species.py`: 41 species in six categories (18 broadleaf, 8 conifers, 3 palms, 3 swamp and dead, 6 shrubs
  and topiary, 3 exotic shapes) as graphs of the existing nodes, through four archetype builders. No node code was
  changed. Every species is a preset (`treegen new -p <id>`, the gallery's Templates tab by category).
- `treegen/presets.py`: `BASE_PRESETS` (the five originals) + species = `PRESETS`; `PRESET_CATEGORIES`.
- `scripts/make_library.py` writes `samples/library/<category>/<id>.treegen.json` (textures bound, deterministic).
- `scripts/make_library_textures.py` builds `samples/library/textures/` (30 MB): 15 seamless bark sets (albedo,
  normal, roughness, AO, height, 512 px, with a PBRGenerator manifest) and 22 leaf sprigs (RGBA base colour with
  the background keyed out, plus a normal map).
- `tests/test_species.py`: every species validates; a subset builds within 20 % of the researched height, under
  150k triangles at LOD0, with identical bytes across builds (`TREEGEN_FULL_SPECIES=1` builds all).
- `pytest.ini`: test temporary files go to `.cache/pytest-tmp` inside the repository; the server test fixture no
  longer copies the library textures.

Product doc: `knowledge/product/species-library.md` (how each species is made and its compromise).

## Textures: how they were made

1. Source images (1024 px JPEG) from the image model `black-forest-labs/flux.2-klein-4b` through OpenRouter: flat
   bark photos and one sprig on a flat saturated background. 37 images, about US$ 0.52 in total. The sources stay
   in `out/texsrc/` (not committed); the prompts described generic botany, no third-party asset was used.
2. Bark: `pbrgen generate --kind photo -p photo_rock --size 512` (seamless `periodic` mode; `periodic_blend` for
   `bark_shrub`, whose lighting changes across the picture), curvature, cavity and packed maps turned off, manifest
   trimmed to the kept files.
3. Leaves: background keyed by hue distance and saturation, one pixel eroded, colours bled past the edge, cropped
   with the stem at the bottom centre, 512 px RGBA; the normal map comes from PBRGenerator with `seam_mode=none`.

## Known gaps (also in the product doc)

- Weeping willow is 12 % short and heavy (about 100k triangles at LOD0).
- Shape approximations: araucaria (tufted crown, not a flat bowl), kapok buttresses (a flare, not fins), mangrove
  and fig roots (cannot lean inward), cloud topiary (stacked pads, not a spiral).
- Topiaries take 6 to 15 s to build (the leaves node loops per card).
- Node features that would remove these are roadmap material: `pending/stem-fork` plus an inward lean for several
  trunks, non-round trunk sections and non-square leaf cards.

## Lessons

- Gallery thumbnails use the lowest LOD: conifers looked like bare poles there and in the first pass. Sprig
  textures work as few large cross cards (1.0 to 1.5 m), not many small ones.
- With the system drive full, pytest's default temp folder made unrelated tests fail with `OSError`; keeping the
  temp folder inside the repository removed the dependency on the system drive.
