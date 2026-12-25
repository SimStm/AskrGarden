---
type: Concept
title: Species library
description: 41 ready-made tree, palm and shrub projects (treegen/species.py), built only from the existing nodes; how they are wired, sized, textured and LOD-tuned, and what they cannot reproduce yet.
tags: [product, presets, species, library, textures]
---

# Species library

`treegen/species.py` describes 41 species as graphs of the existing nodes (no species-specific code in any node).
Sizes come from published descriptions of each species. Each species is also a preset, so `askrgarden-cli new --preset <id>`, the
editor gallery and `api.new_project(<id>)` all work with it.

## Pieces

| Piece | Where | What |
| --- | --- | --- |
| Species specs | `treegen/species.py` `SPECIES` | id → category, `label {en, pt}`, researched `height_m`, bark family, leaf family, fallback linear colours, seed, graph, LOD list |
| Archetype builders | `broadleaf`, `conifer`, `palm`, `clipped` in `species.py` | return a graph description: skeleton chain, volumes, leaves params, mesher params, side chains |
| Documents | `species_document(species_id, name=None, textures_dir=None)` | a full, valid project; `tree_output.species` = the id |
| Categories | `SPECIES_CATEGORIES`, `CATEGORY_LABELS` | broadleaf, conifer, palm, swamp, shrub, exotic, each labelled in en/pt |
| Presets | `treegen/presets.py` | `BASE_PRESETS` (the five original presets) + every species = `PRESETS`; `PRESET_CATEGORIES` maps all of them (broadleaf, colonized, birch → broadleaf; conifer → conifer; bush → shrub) |
| Library files | `samples/library/<category>/<id>.askrgarden` | written by `scripts/make_library.py` with textures bound; deterministic bytes |
| Library textures | `samples/library/textures/<family>/` | bark (PBRGenerator-style manifests) and single leaves `leaf_*` made by `scripts/make_library_textures.py`; twigs `twig_*`, `strand_*` and `frond_*` composed from those leaves by `scripts/make_leaf_twigs.py` |
| Leaf outlines | `treegen/leaf_outlines.py` | written by `scripts/make_leaf_cutouts.py`: the cut mesh of every leaf picture |

`species.py` imports the preset helpers inside `species_document`; `presets.py` imports `species` at its bottom, so
neither import order is circular. `scripts/make_samples.py` writes only the base presets to `samples/`, dressed with
library bark and twigs (`DRESS`); its fern and grass tuft are graphs of their own. The species go to `samples/library/` only.

Seeds are fixed per species (1101–1118 broadleaf, 1201–1208 conifer, 1301–1303 palm, 1401–1403 swamp, 1501–1506
shrub, 1601–1603 exotic), so the same id always gives the same bytes.

## Texture contract

Without `textures_dir` a species document is colours only (bark and leaf `base_color_factor` from the research
colours, converted from sRGB to linear). With `textures_dir` (relative to the project file; the library uses
`"../textures"`) the materials are bound like this:

```python
bark_mat:  pbrgen_manifest = f"{td}/{bark}/{bark}_manifest.json"
           base_color_factor = BARK_TINT.get(id, [1, 1, 1, 1]), roughness_factor = 1.0
leaf_mat:  base_color = {"path": f"{td}/{leaf}/{leaf}_basecolor.png", "color_space": "srgb", "channel": "rgba"}
           normal = {"path": f"{td}/{leaf}/{leaf}_normal.png", "color_space": "linear", "channel": "rgb",
                     "normal_convention": "opengl"}
           base_color_factor = LEAF_TINT.get(id, [1, 1, 1, 1]), alpha_mode = "mask", alpha_cutoff = 0.5,
           atlas = TWIG_ATLAS (four cells) for twig_/strand_/frond_, else [[0, 0, 1, 1]]
leaves:    atlas_variants = [1, 1, 1, 1] for the four-cell pictures
```

Nearly every species uses a **twig picture**: 1024 × 1024, four cells, each with a different twig (stalk plus many
leaves) whose base is at the bottom centre of its cell. The normals turn with each leaf. A card stands for ten to twenty
leaves, so crowns look full with fewer triangles than one card per leaf. `strand_willow` is a hanging whip and
`frond_palm` a piece of frond that joins the next one: its stem runs from edge to edge. Banana, dragon tree and Joshua tree
keep a single-leaf picture. Leaf cards are square, and `size` is the card height.

`BARK_TINT` gives each species its own bark colour, because the bark pictures are shared. `LEAF_TINT` greens the
grey-blue sword leaf of `dragon_tree` and `joshua_tree`. Trunks get a root flare with ridges and a little relief
(`FOOT`); kapok, strangler fig and bald cypress set stronger ones (buttresses). The royal
palm crownshaft keeps a flat green colour material. `dead_snag` has no leaves node and no leaf material.

## LODs

- Every species keeps three LODs: the `tree_output` default `[1, 0.5, 0.2]`, or `SHRUB_LODS = [1, 0.6, 0.35]` for
  the four clipped topiaries so their shells stay closed. The editor statusbar shows only the LOD it is previewing.
- Lower LODs drop the thinnest stems (`detail ^ lod_stem_power` of them) but keep the leaves. Species whose leaves
  sit on a few thin stems set `bark_mesher.lod_stem_power` low (`LOD_STEM_POWER`: 0.2 for rosettes, fronds and
  araucaria; 0.4 for yellow ipe; 0.5 for topiaries) so no leaf cluster floats in the air.
- Conifer bark uses `length_resolution` 1.5 rings per meter. That keeps LOD0 near 12–30k triangles and leaves the
  budget to large cross cards.
- LOD0 stays under 150k triangles for every species. The heaviest are the bamboo clump (~100k), English oak (~90k) and
  eucalyptus (~73k); LOD2 is under 8k except in the topiaries.

## Species

Every species uses `pbr_material` ×2, `bark_mesher`, `leaves`, `leaf_mesher` and `tree_output`. The table lists the
skeleton nodes only.

| id | category | en / pt | height m | skeleton nodes | trick |
| --- | --- | --- | --- | --- | --- |
| `english_oak` | broadleaf | English oak / Carvalho-inglês | 22 | trunk, branches ×3 | short trunk; few long, wobbly free limbs that start steep, then arch out under gravity |
| `mango` | broadleaf | Mango / Mangueira | 25 | trunk, branches, space_colonization, volume_shape | 5 scaffold limbs, then a dense crown grown into an ellipsoid; leaves by density on all branches |
| `strangler_fig` | broadleaf | Strangler fig / Figueira mata-pau | 20 | trunk, branches ×2, space_colonization, volume_shape | very wide flat ellipsoid crown; strong root flare; aerial roots = branches on the limbs with gravity 180 |
| `baobab` | broadleaf | Baobab / Baobá | 18 | trunk, branches ×3 | 2.6 m radius trunk with a high tip ratio (bottle); a ring of short limbs only at the top |
| `jacaranda` | broadleaf | Blue jacaranda / Jacarandá-mimoso | 12 | trunk, branches ×3 | leaning trunk, 4 long spreading limbs; violet blossom cards |
| `yellow_ipe` | broadleaf | Yellow ipe / Ipê-amarelo | 8 | trunk, branches ×3 | opposite limbs, open crown, flower clusters only near the tips |
| `acacia_umbrella` | broadleaf | Umbrella thorn acacia / Acácia-guarda-chuva | 9 | trunk, branches, space_colonization, volume_shape | 3 limbs into a flat, wide cylinder volume; face-up cards make the flat top |
| `maple_autumn` | broadleaf | Autumn maple / Bordo de outono | 28 | trunk, branches ×3 | excurrent leader with opposite branching; red autumn cards |
| `cherry_blossom` | broadleaf | Japanese cherry blossom / Cerejeira-japonesa | 8 | trunk, branches ×3 | low fork, wide vase crown; pink blossom cards; banded bark |
| `weeping_willow` | broadleaf | Weeping willow / Salgueiro-chorão | 22 | trunk, branches ×3, bend | third level = long whips with gravity 120 plus a 120° gravity bend; leaves follow the whips |
| `lombardy_poplar` | broadleaf | Lombardy poplar / Choupo-lombardo | 25 | trunk, branches ×2 | 50 branches at 12–24° from the leader: a narrow column |
| `silver_birch` | broadleaf | Silver birch / Bétula | 20 | trunk, branches ×2 | slender leader; drooping twigs (gravity 70); white bark |
| `olive` | broadleaf | Olive / Oliveira | 7 | trunk, branches ×3 | low, heavily wobbled, leaning and flared trunk; small grey-green leaves |
| `beech` | broadleaf | European beech / Faia-europeia | 30 | trunk, branches ×3 | tall smooth grey trunk; wide dome from free, long first limbs |
| `rubber_tree_kapok` | broadleaf | Kapok / Sumaúma | 50 | trunk, branches ×3 | emergent: 43 m bare trunk, flare 2.4 over 10 m (buttress stand-in), whorled near-horizontal limbs |
| `embauba` | broadleaf | Embauba (trumpet tree) / Embaúba | 12 | trunk, branches ×2 | candelabra of whorled upturned limbs; large palmate cards clustered at the tips |
| `jabuticaba` | broadleaf | Jabuticaba / Jabuticabeira | 8 | trunk, branches ×2 | 5 trunks from the ground, dense small-leaved crown |
| `eucalyptus` | broadleaf | Eucalyptus / Eucalipto | 45 | trunk, branches ×3 | tall pale trunk, crown only in the top 40%; hanging leaves (follow_stem) |
| `norway_spruce` | conifer | Norway spruce / Abeto-vermelho | 40 | trunk, branches ×2 | 85 whorled branches with a cone-shaped length curve; short hanging sprigs; large cross cards by density on all branches |
| `scots_pine` | conifer | Scots pine / Pinheiro-silvestre | 25 | trunk, branches ×2 | crown only in the top 40%; orange upper bark; needle tufts at the tips |
| `italian_stone_pine` | conifer | Italian stone pine / Pinheiro-manso | 18 | trunk, branches, space_colonization, volume_shape | forking limbs into a flat, wide ellipsoid: the umbrella |
| `italian_cypress` | conifer | Italian cypress / Cipreste-italiano | 20 | trunk, branches | 110 short spiral branches at 8–22°; dense face-out sprig cards: a closed column |
| `giant_sequoia` | conifer | Giant sequoia / Sequoia-gigante | 75 | trunk, branches ×2 | 2.6 m radius red trunk, bare lower half, upswept crown of large cards |
| `araucaria` | conifer | Parana pine (araucaria) / Araucária | 35 | trunk, branches ×2, bend | whorls only in the top quarter; along-stem bend curls the branch ends up; tufts of upright sprigs at the ends (candelabra) |
| `cedar_of_lebanon` | conifer | Cedar of Lebanon / Cedro-do-líbano | 30 | trunk, branches ×2 | few long, near-horizontal tiers; face-up cards give flat plates |
| `larch` | conifer | European larch / Lariço | 30 | trunk, branches ×2 | conical crown with drooping sprigs, light green |
| `coconut_palm` | palm | Coconut palm / Coqueiro | 20 | trunk, bend, branches | leaning, upward-curving stem; 26 arching fronds; rows of frond cards along each frond |
| `royal_palm` | palm | Royal palm / Palmeira-imperial | 22 | trunk, branches, radius_rule + side trunk | radius taper gives the mid-trunk bulge; the crownshaft is a second coincident trunk, hair-thin below and wider at the top, in green |
| `date_palm_small` | palm | Dwarf palm clump / Palmeira-anã | 2.5 | trunk, branches | 3 short stems; dense rosettes of short fronds |
| `bald_cypress` | swamp | Bald cypress / Cipreste-calvo | 30 | trunk, branches ×2 + side trunk | flared base (flare 1.6 over 3 m); knees = a second trunk node (9 stubs, spread 3 m) with its own bark mesher |
| `mangrove` | swamp | Red mangrove / Mangue-vermelho | 6 | trunk, branches ×4 | prop roots = branches low on the trunk with gravity, added after the leaves (`leaves_from` = twigs) |
| `dead_snag` | swamp | Dead snag / Árvore seca | 12 | trunk, branches ×2 | no leaves; few broken, very wobbly limbs; bleached bark |
| `round_boxwood_ball` | shrub | Boxwood ball / Buxinho esférico | 1.0 | trunk, space_colonization, prune, radius_rule, volume_shape | `clipped`: 5 stems colonize an ellipsoid (2500 attractors, 4.5 cm step); prune keeps everything inside; dense 10 cm cards |
| `square_hedge_block` | shrub | Clipped hedge block / Sebe aparada | 1.2 | same as above | 3 × 1 × 0.6 m box volume, 2 stems 1.8 m apart |
| `cone_topiary` | shrub | Cone topiary / Topiária cônica | 1.8 | same as above | cone volume, 4 cm step, 70 cards per meter of twig |
| `spiral_or_cloud_topiary` | shrub | Cloud topiary / Topiária em nuvens | 2.5 | same as above | a profile volume of four stacked pads on a visible stem |
| `wild_bush` | shrub | Wild bush / Arbusto silvestre | 2.0 | trunk, branches ×2, bend | 9 stems from the ground, spread and bent outward |
| `bamboo_clump` | shrub | Bamboo clump / Touceira de bambu | 8 | trunk, branches ×2, bend | 12 stub trunks × 3 straight culms; leafy side twigs; tips bend over |
| `dragon_tree` | exotic | Dragon tree / Dragoeiro | 12 | trunk, branches ×4 | thick trunk, then 4 levels of repeated forking at the tips; sword-leaf rosettes (28 cards) at every tip; green tint |
| `banana_plant` | exotic | Banana plant / Bananeira | 5 | trunk, branches | 3 pseudostems; each leaf stalk carries 3 overlapping banana cards |
| `joshua_tree` | exotic | Joshua tree / Árvore-de-josué | 7 | trunk, branches ×3 | leaning, wobbly trunk with 3 levels of forked arms; spiky rosettes at the tips; green tint |

`tests/test_species.py` checks that every species validates without warnings and that every preset has a category.
It also checks that `samples/library` matches the code, and that the texture binding and tint are correct. A
representative subset is built for stems, height (±20% of `height_m`), LOD0 under 150k triangles and byte
determinism. `TREEGEN_FULL_SPECIES=1` builds every species.

## Known compromises

- **Kapok buttresses** are ridges of the root flare, softer than real planks.
- **Royal palm crownshaft** is a second, coincident stem with a hand-made taper curve, not part of the trunk.
- **Bald cypress knees** and **mangrove prop roots** are approximations:
  - The knees are stub trunks placed in a ring.
  - Prop roots start on the trunk and arch down, but cannot lean inward to meet the ground at a chosen radius.
  - Some strangler-fig aerial roots end in mid-air.
- **Cloud topiary** is axisymmetric stacked pads. A true spiral or off-axis pads would need a helical or multi-part
  volume.
- **Topiaries** are dense, so they cost more:
  - 17–43k triangles at LOD0.
  - Builds of several seconds, because the leaves node loops in Python per card.
- **Bamboo** is limited by `trunk.count` (max 12), so the clump is 12 stubs carrying 3 culms each.
- **Colours-only documents** (no `textures_dir`) show plain square cards, as the original presets do.

Node params that would remove these compromises (not implemented):

- `trunk` with a negative `spread_angle` (inward lean), for prop roots.
- `trunk.count` above 12.
- A non-square leaf card aspect without an atlas.
