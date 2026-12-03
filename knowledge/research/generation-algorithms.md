---
type: Reference
title: Tree generation algorithms for TreeGenerator
description: Survey of L-systems, Weber-Penn, space colonization, self-organizing models, inverse modeling, sketch tools, pipe model, phyllotaxis, tropisms, pruning and mesh construction, with the minimal maths and node-graph mapping.
tags: [research, generation, l-systems, space-colonization, mesh, node-graph]
---

# Tree generation algorithms

Written 2026-12-03. Claims are summarized in my own words with the source URL after each. Items marked **(background)** are standard textbook maths I am stating from general knowledge, not from a page I fetched this session; verify before relying on exact constants.

## 1. L-systems (Lindenmayer / Prusinkiewicz)

- **Idea.** A string-rewriting grammar: an axiom is rewritten in parallel by production rules; the final string is interpreted by a turtle (move, turn, push/pop for branching) to produce geometry. Parametric, stochastic and context-sensitive variants exist. Source book: "The Algorithmic Beauty of Plants" (https://algorithmicbotany.org/papers/#abop).
- **Implementation pattern.** One practical Python design keeps symbols as (char, params) pairs, production rules as functions (so randomness and conditions are plain code), and keeps generation and turtle interpretation fully separate so another interpreter can emit other formats. Context-free is enough for most tree work (https://chewitt.me/Papers/CTH-Dissertation-2017.pdf).
- **Tropism** is handled in the turtle by bending the heading toward a vector each step (see section 8).
- **Inputs.** Axiom, rules, iteration count, angles, length/width scale factors, random seed.
- **Strengths.** Compact, expressive for self-similar structure, easy to serialize and diff.
- **Limits.** Global shape (crown envelope, interaction with light/space) is hard to control; parameters are not intuitive for artists.
- **Graph node mapping.** `LSystem` node (axiom + rules text, iterations, seed) producing a skeleton graph; plus a reusable `TurtleInterpreter` that any rewriting source can feed.

## 2. Weber & Penn 1995 parametric trees

- **Idea.** Describe a tree by per-level parameters (trunk = level 0, then child levels) and recursively build stems as a series of segments; child length, radius and angles are defined relative to the parent. Includes monopodial and dichotomous branching and a global crown-shape envelope that shortens branches to fit (conical, spherical, hemispherical, cylindrical, tapered cylindrical, flame, inverse conical, tend flame). From the review in https://chewitt.me/Papers/CTH-Dissertation-2017.pdf.
- **Key parameters** (names as in the original paper, per level n): `Levels`, `Scale/ScaleV`, `nLength/nLengthV`, `nTaper`, `nDownAngle/V`, `nRotate/V`, `nCurve/CurveRes/CurveV`, `nSplits/SegSplits/SplitAngle`, `BaseSplits`, `Ratio`, `RatioPower`, `Flare`, `Leaves`, `LeafScale`, `Shape`, `BaseSize`. Examples of the relations: trunk radius ~ length * Ratio; child radius scaled by (child length / parent length)^RatioPower; trunk length = (Scale +- ScaleV) * (0Length +- 0LengthV) (same source).
- **Strengths.** Fast, deterministic given a seed, artist-readable, trivially LOD-able because branches are curves with a resolution parameter (the same dissertation notes building branches as Bezier curves permits adaptive detail without regenerating the structure).
- **Limits.** Many parameters; old/irregular crowns and interaction with obstacles or light are hard.
- **Graph mapping.** `ParametricTrunk` + `BranchLevel` nodes chained per level (level N node takes the parent branch set, emits child branch set). Blender's Sapling add-on is a widely known implementation with the same families of parameters (https://docs.blender.org/manual/nb/3.5/addons/add_curve/sapling.html).

## 3. Space colonization (Runions, Lane, Prusinkiewicz 2007)

- **Idea.** Scatter attraction points in the intended crown volume. The tree skeleton grows toward the points that are nearest to each node; points that a branch reaches are removed. Extends the authors' open-venation leaf model to 3D (https://algorithmicbotany.org/papers/colonization.egwnp2007.html, https://dl.acm.org/doi/10.5555/2381384.2381395).
- **Inputs.** Point cloud (or a volume + density to sample from), root position(s), influence radius `d_i`, kill distance `d_k`, step length `D`, optional initial trunk, optional branch-radius tip value.
- **Loop (background; consistent with the paper's description of nodes being pulled by points in range and points being deleted when reached, https://neurots.readthedocs.io/en/latest/generated/neurots.astrocyte.space_colonization.html):**
  1. For each attraction point `p`, find the closest node `n` within `d_i`; if one exists, add `p` to `S(n)`.
  2. For each node `n` with non-empty `S(n)`: `v = sum over p in S(n) of normalize(p - n)`; `dir = normalize(v)`; create a child node at `n + D*dir`. (Add small noise/tropism before normalizing for variety.)
  3. Delete every point with some node closer than `d_k`.
  4. Stop when no points remain or no point has a node within `d_i`; otherwise repeat.
  Use a spatial hash/grid so step 1 is O(points) not O(points*nodes).
- **Radii.** The paper assigns equal radii to tips and computes thicker radii basipetally, relating a limb's cross-section to the sum of its children's (https://www.academia.edu/25999351/Modeling_trees_with_a_space_colonization_algorithm); see section 7 for the formula.
- **Strengths.** Very natural crowns shaped by the volume; tiny parameter set; branches avoid each other implicitly; easy to hook an art-directable envelope (mesh volume, SDF).
- **Limits.** Crown shape depends entirely on point distribution; no explicit apical control or branch ageing; ends up with many fine twigs (needs pruning/decimation for games).
- **Graph mapping.** `AttractorVolume` (shape, density, seed) -> `SpaceColonization` (d_i, d_k, D, tropism) -> skeleton.

## 4. Self-organizing tree models (Palubicki et al. 2009)

- **Idea.** Simulate growth in years. Buds compete for space or light; each bud's fate (dormant, new shoot, flower/die) and the vigor of its shoot come from the environment around it plus an internal resource allocation. Integrates local branching geometry, bud competition, and shedding (https://algorithmicbotany.org/papers/selforg.sig2009.pdf).
- **Cycle per growth step.** Compute the local environment of each bud (e.g. light/space), determine bud fate, append new shoots, shed weak branches, update branch widths (same source, figure 3 summary).
- **Resource allocation.** Two models: Borchert-Honda-style flow (a basipetal pass collects the light seen by buds; an acropetal pass redistributes it using a bias `lambda` between the main axis and the lateral, with number of metamers on a shoot derived from the resource reaching it) and a priority model that ranks branches and gives weights to the first N (same source). **Corrected in addendum:** weights depend on rank position for all N siblings, via a piecewise-linear weight function; see addendum. `lambda > 0.5` favors the main axis (apical control, excurrent forms); `lambda < 0.5` favors lateral growth (decurrent/spreading).
- **Proleptic vs sylleptic.** Sylleptic: all buds equivalent and grow immediately. Proleptic: lateral buds grow next season and terminal buds may flower/die, giving sympodial branching (same source).
- **Inputs.** Shoot internode length, branching angles, apical control `lambda`/priority weights, bud-fate thresholds, light model resolution, years, shedding threshold.
- **Strengths.** Realistic old trees and bushes, emergent crown shape, controllable via apical control, pruning and environment.
- **Limits.** Heavier simulation and more parameters than space colonization; the light computation (shadow-propagation voxel grid) is the main cost.
- **Graph mapping.** `GrowthSimulation` node with sub-parameters (`Years`, `ApicalControl`, `LightModel`) and optional `Pruning` / `Shedding` modifier nodes after it.

## 5. Inverse procedural modeling (Stava et al. 2014)

- **Idea.** Given a polygonal tree (modelled by hand, reconstructed from scans, or from a growth model), estimate the parameters of a procedural tree model that reproduces it, using Markov chain Monte Carlo to search the parameter space (Stava, Pirk, Kratt, Chen, Mech, Deussen, Benes, CGF 33(6), 2014; https://cs.purdue.edu/cgvlab/www/publications/Stava14CFG).
- **Use for us.** Not for v1. Later: "fit preset from imported mesh" and species presets from reference scans. The relevant lesson now is to keep the procedural model parameters compact and differentiable-in-spirit (few, well-conditioned scalars) so fitting is possible later.

## 6. Sketch-based / interactive: TreeSketch (Longay et al. 2012)

- Combines a procedural growth engine (competition for space and light) with brush-style steering and parameter changes during growth, and allows mixing controlled and automatic growth plus editing (https://diglib.eg.org/items/c10003d8-4847-4c6e-a72d-ef5f387230cc).
- **Use for us.** The web editor can expose a "growth brush" or "guide curve" node later: user-painted attractor regions or spline guides feeding space colonization. Also supports the "mix manual trunk + procedural crown" workflow.

## 7. Radius rules: pipe model, da Vinci, Murray

- **Rule.** At a branching, `r_parent^n = sum_i r_child_i^n` (https://arxiv.org/html/2603.13687v2). `n = 2` is da Vinci's rule (cross-sectional area conserved), `n = 3` is Murray's law; that source notes measured exponents fall between 2 and 3 and calls both ideal cases. The pipe model is a biomass-allometry statement, not a hydraulic one, so it does not itself fix `n` (same source). **Corrected in addendum:** that arXiv paper is about arterial Murray's law, not trees; the tree-specific range "2 to 3" comes from Runions 2007 / Palubicki 2009 (see addendum).
- **Practical defaults.** Expose `n` as a parameter with default about 2.0 to 2.5 (background: tree-modeling literature commonly lands near 2 to 2.5; I did not find a confirming page for a specific value in this session), and a minimum tip radius. Compute radii in a basipetal pass: tips get `r_tip`; each parent gets `(sum r_child^n)^(1/n)`. For a single-child chain use a taper (or `r_parent = r_child * (1 + growth)`), otherwise radius would stay constant along unbranched stretches.
- **Why it matters.** Produces junctions where the thick limb visually splits into two thinner ones (no abrupt radius jump), and makes LOD pruning trivial: removing child twigs hardly changes the parent radius.
- **Graph mapping.** `RadiusRule` node (n, tip radius, taper, base flare).

## 8. Phyllotaxis and tropisms

- **Golden angle (background).** Successive leaves/branches around a stem are rotated by `137.5077...` degrees = `360 * (1 - 1/phi)`, `phi = (1+sqrt(5))/2`. Alternate, opposite and whorled arrangements are special cases (divergence 180, 90 per pair, equal division). Parameter: `divergence_angle`, with jitter.
- **Tropism (background; standard turtle formulation, see ABOP https://algorithmicbotany.org/papers/#abop).** Bend heading `H` toward a tropism vector `T` (gravity = down, light = up/sun direction) by `H' = normalize(H + e * T)`, where `e` is susceptibility (can scale with branch thinness or age). Negative `e` on the leader and positive on laterals gives drooping willows or upright poplars. Phototropism in simulation models arises naturally from the light-driven bud competition (Palubicki, URL above).
- **Graph mapping.** `Tropism` modifier (vector, strength, optional per-level curve) applied to any growth/turtle node; `Phyllotaxis` option on child-placement nodes.

## 9. Pruning and shedding

- Self-organizing model includes branch shedding as an explicit step so lower, shaded branches die and the crown lifts (https://algorithmicbotany.org/papers/selforg.sig2009.pdf). For space colonization, prune by branch order/length or by thickness after the radius pass.
- **Graph mapping.** `Prune` node with modes: by radius threshold, by order, by height above ground (lift crown), by random fraction with a seed, by SDF/volume (clip to envelope, the Weber-Penn-style envelope behaviour).

## 10. Learned / neural methods

- I did not find (in the credit budget available) a source I could verify for learned tree generation; the Firecrawl quota ran out before that search. Known directions to check later: image-based tree modeling (Tan et al. SIGGRAPH 2007, https://cse.hkust.edu.hk/~quan/publications/tan-tree-siggraph07.pdf is the classical non-learned baseline) and recent neural/diffusion 3D generators that output meshes but not editable skeletons. Position for TreeGenerator: out of scope for v1; the inverse-modeling route (section 5) is a more controllable way to ingest real references.

## 11. Mesh construction

- **Generalized cylinders.** Sweep a ring of N vertices along each branch polyline/curve. Orient the ring with a rotation-minimizing (parallel transport) frame instead of Frenet: Frenet frames flip or spin where curvature is zero or changes sign, producing twisted tubes.
- **Parallel transport (background).** Initial frame `(T0, N0, B0)`. For each segment compute `axis = T_i x T_{i+1}`; if `|axis| > eps`, rotate `N_i` about `axis` by the angle between `T_i` and `T_{i+1}` to get `N_{i+1}`; else copy; `B = T x N`. The more accurate double-reflection method (fourth-order global error) is the usual upgrade for coarse sampling (Wang, Juttler, Zheng, Liu, ACM TOG 27(1), 2008; https://i.cs.hku.hk/GraphicsGroup/publications/pdf/Computation%20of%20rotation%20minimizing%20frames.pdf). For a child branch, seed its first frame from the parent's frame at the attachment point so bark seams line up.
- **Junctions.** Simplest robust method for games: let child tube start inside the parent tube (overlap) and blend with bark texture/normal (sufficient at game distances). Higher quality: skinned/weld the child's first ring to a ring projected onto the parent surface, or use implicit/convolution-surface meshing (higher cost, more complex). I did not retrieve a source for specific "SweepMesh" or convolution-surface tree papers in this session; flag for follow-up reading.
- **Adaptive tessellation (design rule).** Ring vertex count from screen/world circumference (e.g. 3 for thin twigs up to 12-16 for the trunk), segment count from curvature + length. Thin twigs (< threshold) can be dropped to leaf cards or lines at LOD.
- **UVs for bark (design rule).** `u` = angle around the ring in [0,1] (repeat across the seam by duplicating the first ring vertex). `v` = distance along the branch divided by the circumference-based tile height, i.e. `v += segmentLength / (2*pi*r_avg * aspect)`, so texel density stays constant as the branch tapers; to avoid stretching, either tile `u` count by integer per branch (`round(circumference / tileWidth)`) or accept slight non-uniform `u`. Keep `v` continuous from parent into child only where it is overlap-blended.
- **Leaf cards.** Placement: phyllotactic positions on terminal twigs; orientation: normal biased toward up/sun with random jitter, plane containing the twig direction; cluster several leaves per card in an atlas. See `realtime-rendering.md` for atlas, normal and alpha considerations.


## Addendum 2026-12-03 — verified with Firecrawl MCP

Everything below was read from the full text of the sources (PDF scrapes), in my own words. "Not verified" items are listed at the end.

### A1. Space colonization (Runions, Lane, Prusinkiewicz 2007) — verified, loop confirmed
Source: http://algorithmicbotany.org/papers/colonization.egwnp2007.large.pdf
- **Loop confirmed as written in section 3.** An attraction point only influences the single closest node, and only if that node is closer than the radius of influence `d_i`. New node `v' = v + D*n^` with `n = sum over s in S(v) of (s-v)/|s-v|`, normalized. Points are removed after the new nodes are added, when any node is within kill distance `d_k`.
- **Optional bias (new):** `n~ = normalize(n^ + g)`, with `g` a vector that stands for branch weight and tropisms. An upward bias lets limbs overshoot their targets and then droop; the authors admit strongly weeping trees did not work with this.
- **Termination (new):** all points removed, OR no node within `d_i` of any remaining point, OR a user-set iteration cap. The cap is how the paper makes "infinite envelope" trees.
- **Parameter values actually used (replaces the missing "typical values"):** the paper has no single default. Distances are expressed as multiples of the segment length `D`. Demonstrated: `d_k` = 2D (dense) and 20D (sparse, smooth limbs); point count N = 12000, 1500, 375; `d_i` = infinity (unlimited) or 8D (trees, gnarlier) and 17D (shrubs). Smaller `d_i` makes tips meander between points (gnarly); fewer points or smaller `d_k` give irregular branches; large `d_k` smooths them. The authors state they have no criterion for choosing `D`, and that runtime scaled with `D` (seconds to minutes on a 3 GHz CPU in 2007).
- **Emergent habit:** narrow envelopes give a clear trunk (excurrent), wide ones give heavily ramified main limbs (decurrent). No explicit apical control is needed for this correlation but it is not independently controllable (confirmed by Palubicki's critique below).
- **Point distribution tricks:** points near the envelope only give open crowns with twigs at the surface; dart-throwing (blue-noise) points plus adding new points during growth with shrinking spacing yields a branch-size hierarchy (small twigs filling gaps); neighbours compete and obstacles are handled by deleting points behind collision surfaces.
- **Post-processing pipeline (new, directly graph-node shaped):** (1) decimate skeleton nodes, (2) move each remaining node halfway toward its basal neighbour, which lowers branching angles, (3) curve subdivision extended to branching structures, (4) generalized cylinders (Bloomenthal 1985), (5) pipe-model radii with all tips at the same `r0` and `r^n = r1^n + r2^n`, `n` usually 2 to 3 (cites MacDonald 1983, pp. 131-135), (6) parallel-transport frames (Hanson 1998; Prusinkiewicz et al. 2001), (7) leaves/flowers placed with that frame, then pushed toward horizontal in world space.
- **Envelope:** a surface of revolution about the vertical axis was used, but any inside/outside test works.
- **Neighbour search:** the paper used a 3D Voronoi/Delaunay (CGAL); a uniform grid is an acceptable substitute (my recommendation, not from the paper).
- **Self-stated weakness:** generalized cylinders cannot shape branch junctions precisely; it points to BlobTree-based trees (Galbraith, MacMurchy, Wyvill, CGI 2004, pp. 78-85) as an alternative. No PDF of that paper was retrieved.

### A2. Self-organizing trees (Palubicki et al. 2009) — verified, with corrections
Source: http://algorithmicbotany.org/papers/selforg.sig2009.small.pdf
- **Cycle (Fig. 3, confirmed):** local bud environment, bud fate, append shoots, shed branches, update branch width. Metamer = internode + leaf + axillary bud; bud fates: new metamer, flower, dormant, abort.
- **Space colonization variant used for the environment (new numbers):** each bud has a spherical occupancy zone (radius about 2 internode lengths) and a conical perception volume (angle about 90 degrees, distance 4 to 6 internode lengths). Markers inside any occupancy zone are deleted; the rest go to the closest bud that perceives them; `Q = 1` if a bud has any marker, else 0. Direction `V` = normalized sum of normalized vectors to its markers. Spatial cells of about 10x10x10 speed it up; markers range from about 1 to about a million.
- **Shadow-propagation variant (new, the one the paper favours for speed):** voxel grid with a "shadow value" per cell. A bud adds `a * b^(-q)` (a>0, b>1) to cells in a downward pyramid under it, depth `q = 0..qmax`; exposure `Q = max(C - s + a, 0)` (the `+a` so a bud does not shade itself). Typical grid 200x200x200 with cell size about one internode; `qmax` 4 to 8. Growth direction is the negative gradient of shadow or the darkest neighbouring cell inside the perception volume.
- **Extended Borchert-Honda (corrected/complete formulas):** basipetal pass accumulates light `Q = Qm + Ql` per branching point; root resource `v_base = alpha * Q_base`; acropetal split `v_m = v * lambda*Qm / (lambda*Qm + (1-lambda)*Ql)`, `v_l = v - v_m`. A bud receiving `v` makes `n = floor(v)` metamers of length `l = v / n`. **Sensitivity (new, important for UI):** the paper's habit progression is shown for `lambda` = 0.46, 0.48, 0.50, 0.52, 0.54, so the whole decurrent-to-excurrent range lives in a narrow band around 0.5; a UI slider should be about 0.4 to 0.6, not 0 to 1.
- **Priority model (corrected):** axes are ranked by average light per bud (total light / number of buds); the terminal bud is put first regardless of its light (that is the apical control); each supported branch/bud `i` gets `v_i = v * Q_i*w_i / sum_j(Q_j*w_j)` with weights from a piecewise-linear function of rank. Example weights `w1=2, w2=1, w3=0.5` for three items; tree figures use `wmax=1, wmin=0.006, kappa=0.5 or 0.35`. Smaller kappa (fewer favoured branches) gives more excurrent shapes. Removing apical control over time (main stem early/late, laterals separately) gives the young-excurrent to old-decurrent progression.
- **Orientation of new metamers:** weighted sum of default direction, optimal growth direction (weight `xi`) and tropism vector (weight `eta`). Strong downward `eta` plus strong `xi` gives gnarled decurrent crowns; `eta` can vary with time or branch order.
- **Shedding (confirmed + caveat):** shed a branch when total light gathered divided by its internode count falls under a threshold (Takenaka / Mech-Prusinkiewicz). The authors warn this suits shadow propagation, not space colonization, because `Q` is binary there and branches would be shed the moment they stop growing.
- **Radii:** `d^n = d1^n + d2^n`, `n` "usually between 2 and 3" (MacDonald 1983); **width is not reduced when branches are shed or pruned**, so the structure needs a memory of removed organs. Our `RadiusRule` should therefore run on the pre-shedding skeleton or keep a "ghost" contribution.
- **Cost:** 700,000 internodes took 82 s on a 2.4 GHz Pentium 4 with shadow propagation; space colonization was about 3x slower for similar trees. Tree sizes ranged from about 1,000 metamers (young) to 700,000 (old).
- **Procedural brush (confirms Section 6 idea):** the user paints marker points in a plane at the depth of the stroke start; pressure sets the sphere size; a stroke starting at an existing bud restricts growth to that bud's descendants. This is the cleanest known recipe for the "guide brush" node.

### A3. Weber & Penn 1995 — original NOT retrieved; implementation facts only
- The original paper PDF could not be scraped (ACM returns an anti-bot block; Bing discovery returned only spam results). Only the secondary descriptions already in this file stand.
- Verified via the Blender Sapling manual that Sapling states it implements Weber and Penn's method (https://docs.blender.org/manual/nb/3.5/addons/add_curve/sapling.html), and via the Sapling source (https://raw.githubusercontent.com/blender/blender-addons/main/add_curve_sapling/utils.py) these **implementation** details. They are Sapling's choices, which may differ from the paper's constants:
  - **Envelope shape ratio** (`ratio` = 0 at the stem base, 1 at the tip) by shape id: 0 conical `0.05+0.95r`; 1 spherical `0.2+0.8*sin(pi*r)`; 2 hemispherical `0.2+0.8*sin(pi*r/2)`; 3 cylindrical `1`; 4 tapered cylindrical `0.5+0.5r`; 5 flame (linear up to r=0.7 then linear down); 6 inverse conical `1-0.8r`; 7 tend flame (same two-piece shape with floor 0.5); 8 custom; 9 pruned envelope; 10 inverse tapered cylindrical. (The id-to-name mapping 0-7 is inferred from the formulas matching the paper's list of shape names.)
  - **Trunk radius:** `scale * Ratio * scale0 * rand(1 +- scaleV0)`; a `min radius` clamp; `root flare` multiplies the first point.
  - **Child radius:** parent radius at the attachment point times `(childLength / parentLength)^RatioPower`, times a per-level tweak, capped by the parent's radius there. Per-level `taper` shortens the end radius. (The end-radius expression in the code also applies `RatioPower`; that looks like a Sapling quirk, do not copy it.)
  - **Per-level inputs** used by the code: `curve`, `curveRes`, `curveV`, `downAngle`, `downAngleV`, `rotate`, `rotateV`, `length`, `lengthV`, `taper`, `segSplits`, `attractUp`, `radiusTweak`, `baseSize` (fraction of the trunk that stays bare, shrinks per level by `baseSize_s`), plus global `Shape`, `ratio`, `ratioPower`, `scale`, `scaleV`, `prune*`.
  - **Split bookkeeping:** fractional split counts are rounded with an accumulating error term (`splits(n)`), a stochastic variant and a floor-plus-probability variant exist. Good pattern for `nBranches` non-integers.
- Citation detail: Runions 2007 cites the paper as WP96 (SIGGRAPH '95 proceedings, volume 29, published 1996, pp. 119-128), so both "1995" and "1996" appear in the literature.

### A4. Radius exponent — source correction
- The page used earlier for "measured exponents between 2 and 3" (https://arxiv.org/abs/2603.13687, v3) is a physics paper on **arterial** trees: measured diameter exponent about 2.7 to 2.9 (cardiovascular mean about 2.70), Murray's cubic law = 3. It says nothing about tree branches. For woody trees the supportable statement is the one in Runions 2007 and Palubicki 2009: the exponent `n` is "usually between 2 and 3" (MacDonald 1983). Both papers use the same formula without giving a single value. Keep `n` as a parameter; 2 (da Vinci) is the natural default, 2.5 a sensible artistic alternative. Still no measured-tree dataset found.

### A5. Junction meshing / Bloomenthal
- Bloomenthal, "Modeling the Mighty Maple", SIGGRAPH '85, Computer Graphics 19(3), 305-311 is the reference for generalized-cylinder trees (cited by both Calgary papers). Full text not found; no SweepMesh or convolution-surface tree paper was reachable. The only verified junction statement is the self-critique in A1 (cylinders cannot shape branch points; BlobTree trees as an alternative).

### Not verified in this pass
Original Weber-Penn paper constants and child-length formulas; Bloomenthal 1985 text; SweepMesh / convolution surfaces; any measured tree-radius exponent; learned/neural tree generators (still no source).
