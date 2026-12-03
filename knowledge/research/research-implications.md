---
type: Reference
title: Implications for TreeGenerator
description: What the research means for the first version of TreeGenerator versus later versions - algorithms, mesh rules, wind vertex data, LOD and impostor plan.
tags: [research, synthesis, roadmap]
---

# Implications for TreeGenerator

Derived from `generation-algorithms.md` and `realtime-rendering.md` (2026-12-03). Single shared core: every generator emits the same **skeleton graph** (nodes with position, radius, parent, level, order) so meshing, LOD, wind data and export are generator-independent.

## V1 should implement

**Algorithms**
- Parametric Weber-Penn-style level generator (fast, deterministic, artist-readable, easily LOD'd).
- Space colonization with an attractor-volume node (box/sphere/ellipsoid/mesh-SDF) for natural crowns.
- Radius pass: pipe model `r_parent^n = sum r_child^n`, `n` default about 2.0-2.5, min tip radius, base flare.
- Modifiers: tropism (gravity/light vector, strength), phyllotaxis (137.5 degree default divergence + jitter), pruning (by radius, order, height, envelope).
- Seeded RNG everywhere; all graph nodes pure functions of inputs (cache by hash).

**Mesh rules**
- Generalized cylinders with parallel-transport frames (never Frenet); child frames seeded from the parent frame.
- Child tubes start inside the parent (overlap) and rely on bark blending; no implicit-surface welding in v1.
- Ring sides adaptive by radius (3-16); segment count by curvature + length.
- Bark UV: `u` around ring (duplicate seam vertex), `v` advances by length / circumference-scaled tile so texel density stays constant; per-branch integer u-tiling.
- Leaf cards: phyllotactic placement on terminal twigs, normal biased to up/sun plus jitter, several leaves per card from an atlas.

**Vertex data for wind (Unity first)**
- COLOR: r edge stiffness, g random phase, b branch flexibility, a baked AO (Crysis-style, proven).
- UV2: branch pivot (object space); UV3: hierarchy level and normalized base height (SpeedTree/Pivot Painter-style hierarchy: global sway, one branch level, leaf ripple).
- Ship a reference URP shader implementing main bending + triangle-wave detail bending + two-sided foliage + cheap translucency (`-N.L` times thickness).
- Leaf normals: transferred from a crown proxy (sphere/ellipsoid blend), computed in Python core.

**LOD/billboard plan**
- LOD0-LOD2 generated from the skeleton (prune thin twigs, reduce ring sides, enlarge/merge cards, keep alpha coverage).
- Final LOD: hemi-octahedral impostor (8x8 default, 12x12 hero) with albedo+alpha and normal+depth atlases; baked by the offline renderer; Unity shader blending 3 frames.
- Export glTF/FBX with LOD chain + metadata (extras) listing wind channel semantics.

## Later

- Self-organizing (Palubicki) growth with light model, apical control `lambda`, shedding; TreeSketch-style guide curves/brush in the web editor.
- Inverse procedural fitting (Stava et al.) to match imported reference meshes to presets.
- Higher-quality junctions (weld/convolution surface); alpha-to-coverage with mip coverage preservation; per-pixel-parallax impostors.
- Bone-hierarchy export (one bone per branch) for skinned wind (UE Nanite skinning style) and Unreal/Pivot Painter data textures.
- Cluster-of-leaves geometry with instancing (assembly-like) for UE Nanite targets; voxel/soft-normal tricks.
- Learned/neural generators: no verifiable source found; revisit.

## Open questions
- Exact default for pipe exponent `n` (evidence only says 2-3; pick by visual test).
- Unity-specific benchmark data for impostor vs mesh LOD on mobile/WebGL targets.
- Industry talks (Far Cry, AC, RDR2, TLOU) not found; revisit when search credits refresh.


## Addendum 2026-12-03 — changes after Firecrawl verification

Sources are in the addenda of `generation-algorithms.md` and `realtime-rendering.md`.

- **Space colonization defaults:** express `d_i` and `d_k` as multiples of the segment length `D` (the paper's convention). Defaults: `d_k` = 2D, `d_i` = unlimited with a "limited" option 8D to 17D for gnarly forms, N of 1,500 to 12,000 points; offer an iteration cap, optional continuous point addition (shrinking spacing) for twig hierarchies, and the optional bias vector `g`. Add a post-process node chain: decimate nodes, move nodes halfway toward their basal neighbour (reduces branching angles), subdivide curves.
- **Pipe exponent:** keep `n` a parameter, range 2 to 3, default 2.0 (da Vinci) with 2.5 as an artistic preset. The earlier arXiv citation was wrong (arterial Murray's law); the tree range comes from Runions 2007 and Palubicki 2009.
- **Self-organizing growth (later):** the `lambda` slider must cover about 0.4 to 0.6 (paper shows the whole habit change between 0.46 and 0.54). Radii must not shrink when shedding; keep a memory of removed branches. Shedding needs the shadow-propagation light model; with space colonization (binary light) it fails. Shadow grid about 200^3 at one-internode cells is a realistic budget for the Python core (needs numpy vectorization).
- **Guide brush:** the Palubicki procedural brush (markers in a depth plane, pressure = sphere size, start-at-bud restricts growth) is the specific recipe for the editor's brush node.
- **Weber-Penn node:** the original paper constants are still unverified; implement shape-envelope functions from the Sapling formulas (labelled as Sapling's) and keep them replaceable.
- **Wind vertex data:** unchanged for Unity (Crysis layout confirmed). Note Crysis is Z-up; our Unity shader must use Y. For a future Unreal export, duplicate AO outside COLOR.a because Nanite voxels overwrite vertex alpha.
- **Impostors:** grid defaults confirmed (8x8, 12x12 hero, albedo+alpha and normal+depth). Add a second runtime mode, nearest frame plus single parallax offset, for mobile/WebGL; use the 3-frame blend on desktop. Bake a cutout mesh from combined alpha.
- **Open questions that stay open:** Horizon, Far Cry 5, AC, RDR2, TLOU2 foliage details (no primary source reachable); original Weber-Penn constants; junction meshing papers (SweepMesh, convolution surfaces).
