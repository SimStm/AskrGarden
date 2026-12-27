---
type: Concept
title: Variants - several trees of one project in one export
description: Size classes (sapling, young, mature, dead) and seeds in one export, with the weights a scatter tool needs in <name>_variants.json.
tags: [product, export, variants, scatter, forest]
---

# Variants

One project, one export, several trees: each with its own seed, in size classes. A forest of them has no clones, and its
border can go down to young trees. Code: `treegen/variants.py`; `api.export_variants(doc, fmt, out_dir, variants, base_dir,
**options)` takes the options of `api.export`.

```
askrgarden-cli export oak.askrgarden -f glb -o out --variants sapling:1,young:2,mature:3,dead:1
askrgarden-cli export oak.askrgarden -f glb -o out --variants 4          # four mature trees
```

Also in the export dialog (**Several trees**), in `POST /api/export` (`"variants": {"young": 2, "mature": 3}`) and in the MCP
tool `export_project` (`variants`). 1 to 32 trees in all. Mesh formats only: a `.spm` holds the project's own tree.

## Classes

| Class | What it is | Weight | Weight at the edge |
| --- | --- | --- | --- |
| `sapling` | the tree at age 0.12 to 0.25 | 0.15 | 0.40 |
| `young` | at age 0.45 to 0.7 | 0.25 | 0.40 |
| `mature` | the project as it is | 0.55 | 0.15 |
| `dead` | mature, without leaves and without 35 % of its last branches | 0.05 | 0.05 |

- **Seeds.** Every tree has another one. The first mature tree keeps the project's: it is the tree in the editor.
- **Age** is the `age` modifier (`node-catalog.md`), put between each finished skeleton and what is built on it (bark, leaves,
  knots), with `height_first` 0.8. Leaves keep their size, as on a real sapling. The trees of a class are spread over its
  ages. A project that already has an `age` node says with it how old its grown tree is: the class scales that number.
- **Dead** takes out the leaf meshes that come from `leaves` and `fronds`; decals and knots stay. A plant made only of leaves
  keeps them, or nothing would be left.
- A plant without a skeleton to make younger changes only its seed, and the export says so.
- The project in the editor is never changed: each variant is a copy of the document.

## Files

`<name>_<class>_<letter>.<ext>` with its own `<name>_<class>_<letter>_export.json` (`<name>_<letter>` when only mature trees are
asked for), and one `<name>_variants.json`:

```json
{"format": "treegen-variants", "name": "oak", "species": "",
 "variants": [{"name": "oak_sapling_A", "class": "sapling", "seed": 1236, "age": 0.185, "weight": 0.15, "edge_weight": 0.4,
               "height_m": 2.1, "crown_radius_m": 0.9, "export": "oak_sapling_A_export.json", "files": ["oak_sapling_A.glb"]}]}
```

- `weight`: the share of this tree inside a forest; `edge_weight`: at its border. Each adds up to 1 over the classes that
  were asked for, and the variants of a class share its weight. A scatter tool goes from one to the other over the width of
  the border.
- The same row is in each tree's manifest under `variant`, with `of`: the name of the project.
- The trees share the texture files, named after the project. With an atlas each tree has its own, because the packing
  differs; the impostor is always a tree's own.

## Limits

- Everything is built and written once per tree: seven trees with impostors take seven times as long.
- A dead tree keeps the bark of the living one: no moss, no missing bark, no broken trunk.
