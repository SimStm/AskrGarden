---
type: Concept
title: Seasons
description: One tree in spring, summer, autumn and winter - what a material says about each season, and how it is built and exported.
tags: [product, seasons, leaves, material, export]
---

# Seasons

`tree_output.season` (`none`, `spring`, `summer`, `autumn`, `winter`) says which season is built. Each leaf material says
how it looks in it, in `seasons`. Code: `treegen/seasons.py`.

```json
{"autumn": {"color": [0.55, 0.16, 0.015], "amount": 0.85, "keep": 0.75}, "winter": {"keep": 0}}
```

| Key | Meaning |
| --- | --- |
| `color` | linear RGB; repaints the leaf picture and keeps its light and dark |
| `amount` | 0–1, how much of the new colour (0.8 when missing) |
| `keep` | 0–1, part of the leaves left |
| `base_color`, `opacity`, `normal`, `translucency` | `{"path": …}`: another picture instead; they travel in a bundle |

What is not said stays as the material is, so `none` and a material without `seasons` never change. Bark and branches are
the same in every season.

- **Fallen leaves** are chosen by their own random stream: the leaves left in autumn are a part of the summer ones, in the
  same places.
- **Repainted pictures** are new textures named `<picture>_<season>.png`, written on export. The file on disk is not
  touched.
- Only nodes marked `season_aware` see the season, so changing it reuses everything else from the cache.
- `seasons.TEMPERATE` is the usual set; the deciduous species of the library carry one with their own autumn colour. A
  tropical or evergreen tree has none.

An imported `.spm` brings its own seasons ([`spm-import.md`](spm-import.md)).

## Export

The export writes the season chosen in the project; metadata carries `season`. `askrgarden-cli export --season all` writes
one folder per season (`spring/`, `summer/`, …); `--season autumn` overrides the project for that export.

## Editor

**Season** in the bar of the 3D view changes the whole project (it is a param, so it undoes and saves). The properties of
a leaf material have **Leaves by season**, with a suggestion to start from.

## Limits

- One season per export: engines get separate assets, not a slider. A blend at runtime would need both pictures in the
  shader.
- Flowers, fruit and snow are not made by the season.
