# Crowns that fill a shape

Branches nodes place children by rules: so many per parent, at such an angle. Sometimes you want the opposite: say
**where the crown is** and let branches grow to fill it. That is what **Volume** and **Space colonization** do.

## Volume {#volume}

A [Volume](../reference/nodes#volume_shape) node makes a closed shape. It does nothing alone; it feeds a Space
colonization node (where to grow) or a Prune node (what to keep).

| Shape | `size` means | `center` means |
| --- | --- | --- |
| `ellipsoid` | the three radii | the centre |
| `box` | half sizes | the centre |
| `cone`, `cylinder` | radius, height, radius | the **base** centre |
| `profile` | radius, height, radius, with the **Profile** curve giving the radius at each height | the **base** centre |

Note the difference: an ellipsoid is placed by its centre, a cone by its base. A cone with the same `center` as an
ellipsoid floats above the trunk and nothing grows.

## Space colonization {#space-colonization}

[Space colonization](../reference/nodes#space_colonization) (Runions et al., 2007) scatters **attractors**, points
inside the volume. Starting from the stems it receives, it grows short segments toward the nearby attractors, and
an attractor is used up when a branch comes close. The result is a crown that fills the shape with branches that
compete for space.

| Field | Key | What it does |
| --- | --- | --- |
| **Attractors** | `attractors` | points scattered in the volume; more gives denser crowns |
| **Step** | `step` | length of each new segment (D), meters |
| **Influence radius** | `influence_radius` | how far an attractor pulls, in multiples of the step |
| **Kill radius** | `kill_radius` | an attractor this close to a branch is used up, in multiples of the step |
| **Bias direction** / **Bias strength** | `bias`, `bias_strength` | a direction added to every step (up by default) |
| **Start from** / **Start at** | `start_from`, `start_at` | which stems may sprout, and only above this fraction of each |
| **Pipe exponent** | `grow_radius_by` | radii from tips to root, as in the radius rule |

The `colonized` preset is a short trunk, an ellipsoid volume and a space colonization node.

### The shape of the volume {#volume-shapes}

![Ellipsoid, cone and a profile with two bulges](/images/renders/colonization-volume.png)

### Attractors {#attractors}

![200, 900 and 2500 attractors](/images/renders/colonization-attractors.png)

More attractors make more, finer branches and take longer to build.

## Prune to a shape: topiary {#prune}

Connect a volume to a [Prune](../reference/nodes#prune) node to remove stems that leave it. With colonization into
the same volume, a high attractor count and small dense leaves, you get clipped shapes: the boxwood ball, the
hedge block and the cone topiary of the [species library](../guide/library#learn) are built this way.

## Mixing both {#mixing}

The two approaches combine. `mango` and `acacia_umbrella` start with a Branches node for a few scaffold limbs,
then colonize a volume from them: strong main limbs from rules, a dense crown from the volume.
