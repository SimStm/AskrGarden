# Volume

A closed shape used by space colonization (where branches may grow) and by prune.

![Volume: effect of its settings on the tree](/images/renders/colonization-volume.png)

## TL;DR

1. Drag **Volume** from **Nodes** to the **Graph**.
2. Link its `volume` output to **Space colonization**.
3. In **Properties**, start with **Shape**, **Size** and **Centre**.
4. Look at the result in the **Preview** and at the messages in **Problems**.

## How to use

In the `.askrgarden` file and in the MCP tools this node is `volume_shape`. A link only joins ports that carry the same type of value: see [How the graph works](../building/graph.md).

| Port | Direction | Carries | What it does |
| --- | --- | --- | --- |
| `volume` | output | `volume` | The shape. |

## Main {#main}

| Setting | Default | Range | What it does |
| --- | --- | --- | --- |
| **Shape** `shape` | `"ellipsoid"` | `ellipsoid`, `cone`, `cylinder`, `box`, `profile` | ellipsoid, cone, cylinder, box, or profile (radius by height). |
| **Size** `size` | `[3.0, 3.0, 3.0]` | — | Radii (ellipsoid), half sizes (box), or radius, height, radius (cone, cylinder, profile). |
| **Centre** `center` | `[0.0, 7.0, 0.0]` | — | Centre (ellipsoid, box) or base centre (cone, cylinder, profile), meters. |
| **Profile** `profile` | `[[0, 0.3], [0.4, 1.0], [1, 0.1]]` | — | For shape profile: [height 0-1, radius 0-1] points. |

## Advanced {#advanced}

| Setting | Default | Range | What it does |
| --- | --- | --- | --- |
| **Re-roll** `seed_offset` | `0` | `0 … 1000000` | Changes this node's random stream only; every other node keeps its result. |

## Related

- [Crowns that fill a shape](../building/crown-shapes.md)
- [Space colonization](./space-colonization.md)
- [All nodes](./index.md)
