# Trunk and branches

Most trees are a **Trunk** and two or three **Branches** nodes in a chain. This page shows what the main fields do, with pictures. Every field is listed in the [Node reference](../nodes/trunk.md).

All pictures on this page are the `broadleaf` preset with one field changed, rendered with the same camera.

## TL;DR

1. Set **Height** and **Base radius** in **Trunk**. Raise **Stems** for a bush.
2. Chain two or three **Branches** nodes: boughs, branches, twigs.
3. Shape the crown with a curve on **Length of parent**: falling for a cone, rising for a vase.
4. Set **Angle**, then **Bend up** or **Gravity** for the character of the tree.
5. Finish with a **Radius rule** for natural thickness.

## Trunk {#trunk}

The trunk makes level-0 stems that start at the ground (the origin) and grow up along +Y.

| Field | Key | What it does |
| --- | --- | --- |
| **Stems** | `count` | how many stems grow from the ground (1 to 12) |
| **Height** | `length` | length of each stem, meters (takes variance) |
| **Base radius** / **Tip radius** | `base_radius`, `tip_radius_ratio` | radius at the ground; radius at the top as a fraction of the base |
| **Lean** / **Lean direction** | `lean_angle`, `lean_direction` | tilt from vertical, and its compass direction, degrees |
| **Wobble** / **Wobble frequency** | `wobble`, `wobble_frequency` | how much the stem wanders sideways, and how many waves per meter |
| **Root flare** / **Flare height** | `flare`, `flare_height` | extra radius at the very base (0.6 = 60 % wider), fading over that height |
| **Spread** / **Spread angle** | `spread`, `spread_angle` | with several stems: distance of each base from the centre, and extra outward lean |

### Lean {#lean}

![Lean 0°, 12° and 25°](/images/renders/trunk-lean.png)

### Several stems {#count}

**Stems** above 1 makes a multi-stem tree or a bush. **Spread** moves the bases apart and **Spread angle** opens them outward.

![Stems 1, 3 and 5](/images/renders/trunk-count.png)

### Wobble {#wobble}

![Wobble 0, 0.15 and 0.4](/images/renders/trunk-wobble.png)

## Branches {#branches}

A Branches node grows child stems on the stems of the node before it. Chain two or three for boughs, branches and twigs.

| Field | Key | What it does |
| --- | --- | --- |
| **Grow on** | `select` | which stems receive children (default: the newest level) |
| **Placement** | `placement` | `spiral` (golden angle), `alternate`, `opposite` (pairs), `whorled` (rings of **Per whorl**), `random` |
| **Count** / **Density** | `count`, `density` | children per parent stem, or per meter of parent when density is above 0 |
| **Start** / **End** | `range_start`, `range_end` | the part of the parent that carries children, 0 = base, 1 = tip |
| **Angle** | `angle` | angle between child and parent, degrees |
| **Length** / **Length of parent** | `length`, `length_of_parent` | the child's length: meters plus a fraction of the parent's length |
| **Shorter near tip** | `limit_to_parent_rest` | children near the tip never outgrow the part of the parent above them |
| **Radius ratio** / **Tip radius** | `radius_ratio`, `tip_radius_ratio` | child base radius as a fraction of the parent's radius there; tip as a fraction of the base |
| **Bend up** / **Gravity** | `up_bend`, `gravity` | total bend toward the sky, or toward the ground, along the child, degrees |

**Count**, **Angle**, **Length**, **Length of parent**, **Bend up** and **Gravity** take variance or a curve ([Numbers that vary](./graph#varying)).

### Angle {#angle}

![Bough angle 30°, 55° and 85°](/images/renders/branch-angle.png)

The `broadleaf` preset uses a curve instead: 70° at the base of the trunk to 35° at the top, so low boughs spread and high ones climb.

### Count {#count-branches}

![Boughs per trunk: 5, 12 and 24](/images/renders/branch-count.png)

### Gravity {#gravity}

**Gravity** bends each child toward the ground along its length; **Bend up** toward the sky. Strong gravity on the last level makes hanging twigs (birch, weeping willow).

![Bough gravity 0°, 20° and 45°](/images/renders/branch-gravity.png)

### Length along the parent {#length}

A curve on **Length of parent** over `along_parent` sets the outline of the crown. Longer at the base and shorter at the top gives a cone (a spruce); the reverse gives an open vase.

![Length of parent: falling curve, constant 0.5, rising curve](/images/renders/branch-length-curve.png)

### Room around {#room}

**Room around** leaves out branches that would run into another one: 0.1 keeps 10 cm between their barks. The thicker branch stays. To bring one back, choose it with the [Branch tool](./hand-editing).

## Thickness: the radius rule {#radius-rule}

A **Radius rule** node after the branches rebuilds every radius from the tips down to the root with the pipe model: a parent's radius to the power *e* equals the sum of its children's radii to the same power. **Exponent** 2 is da Vinci's rule; between 2 and 3 in practice; higher makes parents thinner. It also sets the smallest tip radius and the root flare.

![Radius rule exponent 2.0, 2.3 and 3.0](/images/renders/radius-exponent.png)

## Tips {#tips}

- Design from the outline inward: trunk height and bough length curve first, twigs and leaves last.
- Keep **Grow on** at the newest level unless you want, for example, leaves on every level.
- For wide, forking crowns use the `stem_fork` node, or several branch levels with few, long first limbs (see `english_oak` in the [species library](../guide/library)).

## Troubleshooting

| What you see | Why | Fix |
| --- | --- | --- |
| Branches come out of the ground or low on the trunk | **Start** is too close to 0 | Raise it: 0 is the base, 1 is the tip |
| **Count** does nothing | **Density** is above 0 and takes its place | Set **Density** to 0 |
| Branches run into each other | Nothing keeps them apart | Raise **Room around**; 0.1 keeps 10 cm between the barks |
| The top looks too wide | Branches near the tip are long | Turn **Shorter near tip** on, or use a falling curve |

## Related

- [Trunk](../nodes/trunk.md)
- [Branches](../nodes/branches.md)
- [Radius rule](../nodes/radius-rule.md)
- [Crowns that fill a shape](crown-shapes.md)
- [Edit single branches](hand-editing.md)
