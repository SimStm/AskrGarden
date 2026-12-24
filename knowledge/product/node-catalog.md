---
type: Concept
title: Node catalog
description: The node types, their ports and main parameters, the value types that flow on edges, and how parameters vary along a parent.
tags: [product, nodes, graph]
---

# Node catalog

Node names are our own plain words (`knowledge/rules/originality.md`). The registry in `treegen/nodes/` is the
single source of truth: `askrgarden-cli nodes --json` and `GET /api/nodes` publish every node's ports, params, defaults,
ranges, JSON Schema and bilingual help, and the editor builds its node panels from that. This page is the design
overview; the generated catalog is the reference.

Research behind it: `knowledge/research/market-patterns.md` (shared concepts across tools),
`knowledge/research/generation-algorithms.md` (algorithms).

## Value types on edges

| Type | What it is |
| --- | --- |
| `skeleton` | all stems so far: polylines with per-point radius, parent stem, level, start offset on parent, stem seed |
| `foliage` | leaf placements: position, orientation frame, size, atlas variant, parent stem |
| `volume` | a closed shape (ellipsoid, cone, cylinder, box, height profile) with a transform |
| `mesh` | triangles with positions, normals, tangents, UV0, engine vertex data, a material slot |
| `material` | a PBR material: texture bindings, factors, alpha mode, UV rules |

A skeleton is **cumulative**: each generator receives the skeleton so far and returns it with its new stems added.
Generators grow on the stems they **select** (default: the newest level), so a chain trunk → boughs → twigs reads
left to right like the tree.

## Parameters that vary

Any numeric param may be:

- a constant: `0.5`;
- a constant with variance: `{"value": 0.5, "variance": 0.1}` (uniform, from the node's random stream);
- a curve over a 0–1 domain: `{"curve": [[0, 1.0], [0.6, 0.7], [1, 0.2]], "domain": "along_parent"}`, where
  `domain` is `along_parent` (where the child starts on its parent), `along_stem` (position on the stem itself) or
  `level` — plus an optional `variance`;
- a value and a curve together: `{"value": 4, "variance": 1, "curve": [[0, 1], [1, 0.2]], "domain": "along_parent"}`: the
  curve multiplies the value and its variance; with `"even": true` curves of the place on the parent leave the variance alone.

Any of these objects may also have `"above": [curve, ...]`: factors read where the parent stands on its own parent, then
where that one stands on its parent, and so on. With it a curve on the trunk shapes the twigs and the leaves too.

The editor shows a small curve widget for curve values. This one mechanism replaces per-tool special cases
("length depends on height on the trunk", "radius tapers along the stem").

## Generators (skeleton)

| Node | In | Out | Main params |
| --- | --- | --- | --- |
| `trunk` | — | skeleton | `count` (stems from the ground), `length`, `base_radius`, `tip_radius_ratio`, `radius_profile` (radius along the stem), `placement` (`ring`, `saved`), `segments`, `lean_angle`, `lean_direction`, `wobble`, `wobble_frequency`, `flare` (root flare amount and height), `spread` (multi-stem) |
| `branches` | skeleton | skeleton | `select` (`newest_level` / level n / all), `placement` (`spiral` golden angle, `alternate`, `opposite`, `whorled` + `per_whorl`, `random`, `saved` = as imported), `count` or `density` (per meter), `range` (start, end on the parent, 0–1), `angle` (from parent), `roll_jitter`, `length` (absolute + `length_of_parent` fraction), `radius` (absolute) + `radius_ratio` (of the parent) or pipe rule, `radius_profile`, `up_bend`, `gravity`, `wobble`, `segments`, `min_radius` (drops thinner stems), `split_tip` (fork at the end), `ball_radius` + `ball_position` + `ball_fill` (children end on a ball around the parent; their own length is not used) |
| `space_colonization` | skeleton, volume | skeleton | `attractors`, `step` (segment length D), `influence_radius` and `kill_radius` as multiples of D, `bias` (optional direction), `max_iterations`, `start_from` (tips of a level), `grow_radius_by` (pipe exponent) — Runions et al. 2007 |
| `lsystem` | — | skeleton | `grammar` (`binary_tree`, `fern`, `bush`, `custom`), `axiom` and `rules` (`SYMBOL=replacement`, newline or `;` separated, for `custom`), `iterations`, `angle`, `length`, `length_decay`, `base_radius`, `radius_scale`, `tip_radius_ratio`, `angle_jitter`, `up_bend`, `wobble`, `wobble_frequency` — 3D turtle (Lindenmayer 1968; Prusinkiewicz & Lindenmayer 1990) |
| `volume_shape` | — | volume | `shape`, `size`, `center`, `profile` curve (radius by height) |

The `age` modifier shows a finished tree at an earlier moment. Later (roadmap): `growth_sim` (light competition, shedding; Palubicki 2009).

## Modifiers (skeleton → skeleton)

| Node | Main params |
| --- | --- |
| `bend` | `direction` (vector, or `gravity` / `up` / `sun`), `strength` (curve along stem), `select` |
| `force` | `kind` (`direction`, `magnet`, `planar`, `gnarl`, `curl`), `strength` (pull over the whole stem; may vary along it), `direction`, `position`, `select`, `source_node` — bends finished stems exactly as if the force had acted while they grew; lengths stay |
| `prune` | `keep_inside` volume (optional input), `min_radius`, `max_level`, `knockout` (random fraction), `select` |
| `radius_rule` | `method` (`pipe`, or `keep` the radii the generators gave), `exponent` (pipe model, 2–3, default 2.3; tune visually, no measured tree value found), `min_tip_radius`, `taper` curve, `flare` — rebuilds radii from tips to root |
| `wobble` | `amount`, `frequency`, `select` — seeded noise along stems |
| `age` | `age` (0–1), `height_first`, `thickness`, `crown_rises` — the same tree when younger; each stretch of wood thickens from the moment it is made; stems keep shape and number (those not born are hidden) |
| `stem_fork` | `select`, `at` (0–1 along the stem), `count` (2–8 limbs), `angle`, `length_ratio` (of the removed top), `decay` and `repeat` (extra fork levels), `radius_exponent` (limb base radius = cut radius × count^(-1/exponent), pipe continuity), `tip_radius_ratio`, `up_bend`, `gravity`, `twist`, `wobble`, `segments` — cuts the stem and grows co-dominant limbs |

## Foliage

| Node | In | Out | Main params |
| --- | --- | --- | --- |
| `leaves` (placement `random` uses a low-discrepancy sequence, so density changes do not reshuffle the leaves) | skeleton | foliage | `select` (levels), `count` per stem or `density`, `range`, `placement` (as `branches`, `saved` included), `size` + variance, `orientation` (`follow_stem`, `face_up`, `face_out`, `posed` = the turns below), `tilt`, `atlas_variants` (weights), `tip_cluster`, `source_node` (only stems grown by that node id) |
| `fronds` | skeleton, foliage (optional) | foliage | `select`, `style` (`pairs` = paired leaflet cards, `spine` = one whole card per stem stretched along it and bent with it; then `size` multiplies the stem length), `pairs` per stem, `range`, `size` + variance, `angle`, `angle_jitter`, `droop`, `tip_leaf`, `atlas_variants`, `source_node` (only stems grown by that node id) - combines with an input foliage |
| `fins` | skeleton, foliage (optional) | foliage | `select`, `count` per stem, `range`, `size` + variance, `angle`, `atlas_variants` - flat fin/frill cards laid along a stem with their length axis along the stem tangent; combines with an input foliage |
| `decals` | skeleton, foliage (optional) | foliage | `select`, `count` per stem, `range`, `size` + variance, `tilt`, `atlas_variants` - cards lying tangent to the bark with their normal pointing outward (moss, lichen, broken bark patches); combines with an input foliage |

**Posed leaves** (`orientation = posed`) turn in this order: `to_sky` (part of the way to face up), `sky_fold`, `angle` to
the stem, `face`, `to_stem` (part of the way to face the stem's direction), `level`, `pitch`, `yaw`, `spin`; `sink` moves the
leaf along the stem's outside. All may vary. `fold`, `curl`, `twist`, `card_width` and `card_length` bend and size each leaf by
itself, so one tree can hold flat and curled leaves. `leaves` with `placement = on_leaves` puts leaves on the cards of
another leaf node, at the places listed in `anchors` (place and direction on the card: 4 numbers; or place, two axis points and normal: 13 or 14).

**Spine fronds** also have `fold`, `roll`, `turn`, `width` (all may vary along the frond), `curl` and `hang` (per step from
the middle to the edge, `steps` of them over `reach`), `cover_start` / `cover_end` (part of the stem covered; a start below 0 goes behind its foot), `mirror` and
`saved` (which of the stems carry one).

**Saved draws** (`branches`, `leaves`, `fronds` with saved places): `saved_draws` holds `[param, number per saved row, …]`,
0-1, used in place of the node's own draws. Fronds also read `mirror`.

## Meshers

| Node | In | Out | Main params |
| --- | --- | --- | --- |
| `bark_mesher` | skeleton, material | mesh | `radial_segments_min/max` (by radius), `length_resolution` (rings per meter), `caps`, `uv_tiles_around` (0 = auto from the radius and the material's `tile_size_m`, or an integer), `uv_offset_jitter`, `lod_stem_power`, `levels` (comma-separated skeleton levels to mesh, empty = all; lets several bark materials share one skeleton), `source_nodes` (only stems made by these node ids), `radial_falloff` (how fast thin stems lose sides), on trunks `trunk_relief` + `trunk_relief_lumps` (lumps all the way up) and `root_flare` + `root_flare_height`, `root_flare_pinch`, `root_flare_ridges` (a wide, ridged foot); `weld` + `weld_above` (branches open onto the bark they leave from) |
| `leaf_mesher` | foliage, material, mesh (optional custom card) | mesh | `card` (`quad`, `cross`, `custom`), `pivot` (`base`, `center`), `normals` (`flat`, `crown`) + `crown_amount`, `bend_along_stem` (bend custom cards along the stem they grow on), `cluster_below` (LOD detail under which leaves merge into card clusters), leaf shaping (see below). Two-sidedness is a material setting. |
| `cap` | skeleton, material (optional) | mesh | `select` (stem level), `size` (radius multiplier of the stem tip), `height`, `lip_height`, `lip_thickness`, `slope`, `segments`, `rings`, `bottom`, `source_node`, `saved` (only these stems) - dome/collar closing selected stem tips |
| `knots` | skeleton, material (optional) | mesh | `select`, `count` per stem, `range`, `size` (radius multiplier of the local stem), `height`, `segments`, `source_node`, `saved` (places from an imported file) - rounded burls/knot bumps along selected stems |

Leaf shaping (`quad` and `cross` cards; `custom` meshes are untouched). With every default the flat 4-vertex card is written exactly as before.

| Param | Range (default) | Meaning |
| --- | --- | --- |
| `subdiv_x`, `subdiv_y` | int 1-8 (1) | Quads across and along each card. Raised automatically: `fold` or variation needs 2 columns, `cup` 4, `curl`/`twist`/variation 3 rows. |
| `fold` | -1..1 (0) | V-fold along the midrib; sides lift toward +normal, 60 degrees per side at 1. |
| `curl` | -1..1 (0) | Circular-arc bend base to tip, tip toward +normal, 90 degrees at 1. |
| `cup` | -1..1 (0) | Circular-arc bend across the width, 120 degrees in total at 1. |
| `twist` | -1..1 (0) | Rotation about the midrib growing to 90 degrees at the tip. |
| `shape_jitter` | 0..1 (0) | Per-leaf random offset of fold, curl, cup and twist, drawn only from the node's seeded stream (key 71). |

Normals and tangents come from finite differences of the deformed surface, before the crown-normal blend; UVs interpolate the atlas region linearly; the flutter weight (`COLOR_0.r`) runs 0.5 at the base to 1 at the tip. Lower LODs shrink the grid toward 1x1 (`1 + (n-1) * detail`), keep 2 columns while a fold is set, and leaves merged into clusters (detail under `cluster_below`) stay flat.

Not built (2026-12-03): a `junction_blend` vertex ramp (no free vertex channel: `COLOR_0.a` holds crown AO) and a
`curvature_detail` resampling option; stems are resampled by length only.
| `mesh_input` | — | mesh | `path` (glTF, GLB, OBJ, FBX), `scale`, `material` — for custom leaf cards, fruits, or a reference mesh |

## Materials

| Node | Out | Main params |
| --- | --- | --- |
| `pbr_material` | material | `name`, slots `base_color`, `normal`, `roughness`, `metallic`, `occlusion`, `height`, `opacity`, `translucency`, `emissive` (each: path + color space + channel), factors, `alpha_mode` (`opaque`, `mask` + `alpha_cutoff`), `double_sided`, `pbrgen_manifest` (fills the slots from a PBRGenerator export), `cutouts` (`leaf-cutouts.md`), `seasons` (`seasons.md`) |

Details: `textures-and-materials.md`.

## Output

| Node | In | Main params |
| --- | --- | --- |
| `tree_output` | any number of meshes | `name`, `lods` (fractions, see `engine-data.md`), `wind_data` (on/off, layout), `merge_by_material`, `season` (`seasons.md`), the wind numbers (`engine-data.md`), bones (`bones.md`), `impostor` (see `impostors.md`) |

Exactly one `tree_output` per graph; it is what `build` evaluates.

## Seeds

The graph has one `seed`. Each node gets its own stream from a stable hash of `(seed, node id, stream version)`;
each stem gets a sub-stream from its own index. Changing one node re-rolls only what is downstream of it. The
editor's "re-roll" button on a node adds a per-node `seed_offset` param.
