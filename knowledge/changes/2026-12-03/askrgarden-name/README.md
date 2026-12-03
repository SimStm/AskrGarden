---
type: Change
title: Product name AskrGarden and the About dialog
description: TreeGenerator is now presented as AskrGarden, with its slogan and the origin of the name; the About dialog shows the creator and the company logos.
tags: [change, brand, name, web, about]
---

# Product name AskrGarden and the About dialog

- **Origin:** owner's decision of 2026-12-03 in the thread `criar-o-treegenerator-gerador-de-arvores-por-nodes` of
  the unity.playbook hub (local file, no URL).
- **Repositories:** tree-generator. The GitHub repository name is unchanged (renaming it is the owner's call).

## What changed

- Product name **AskrGarden**, slogan **"Plant a graph. Grow a tree."** (kept in English in both UI languages: it
  is part of the brand).
- Name origin (README "About the name" and the About dialog, pt/en): Askr, the first man in Norse myth, shaped from
  an ash tree; Old Norse *garðr* (enclosed yard), the root of both *Asgard* and the English *garden*.
- Editor: window title, title bar, loading screen and the About dialog. The About dialog now shows the slogan, the
  origin of the name, the creator (Lucas Sims, links to https://sims.dev.br and https://github.com/simstm) and the
  two Sims.dev logos side by side (`web/public/brand/`, copied from https://new.sims.dev.br/logo/ on 2026-12-03).
- README title and "About the name" section; `AGENTS.md` header.

## Follow-up: the logo (same day)

The owner made the logo (a round ash tree, a lettered wordmark with runic letters and a branch woven through them,
and both together). Originals in `docs/brand/source/`; `scripts/make_brand_assets.py` trims them and makes the
README logos (`docs/brand/`), the favicon, app icons and web manifest (`web/public/`) and the editor's title-bar and
About images (`web/public/brand/`). The README title is the logo (a `<picture>` that switches to the dark version on
GitHub's dark theme); the editor's title bar shows the tree icon and the wordmark, the About dialog the full logo.

- **Dark backgrounds:** the dark green letters disappear on the editor's dark theme. Instead of recolouring the
  owner's logo, each lettered image gets a `-dark` twin with a thin warm off-white outline (alpha grown with small max
  filters, then softened), so the colours stay as drawn.
- **Owner's review (same day):** no outline inside the editor (title bar and About use the logo as drawn), a taller
  title bar (48 px) with a bigger icon and wordmark, a bigger About logo, the creator block centred and the Sims.dev
  logos without the dark plate (inverted on the light theme). The `-dark` files remain only for the README on
  GitHub's dark theme.
- **Narrow windows (owner's review):** with the bigger brand, the centred project name overlapped the seed at about
  1080 px. The title bar now keeps every item at its size except the project-name block, which shrinks and clips,
  and media queries drop text step by step (palette shortcut, palette text, path, "Seed", wordmark, Export text,
  open/save, undo/redo), each label kept as a tooltip. Checked from 1600 to 640 px: no overlap, no overflow.
- **Small icons:** the favicon and app icons use the tree alone, lightly sharpened at 64 px and below; the lettering
  would not read at that size.

## Decisions

- **Code names stay `treegen`**: the CLI, the package, `treegen.cmd` / `treegen.sh`, `.treegen.json` and
  `.treegenz`. Renaming the file extension would need a format change and a migration for no user gain; renaming
  the package would break scripts. Only what a person reads says AskrGarden.
- The logos are white on transparent, so the dialog draws them on a fixed dark plate that reads in both themes.
- The logos are served from the editor build (`web/public/brand/`), not linked from the website: the editor stays
  usable offline and opening the dialog makes no outside request.
- Older OKF bundles and research files keep the name TreeGenerator: they record what was true when written.
