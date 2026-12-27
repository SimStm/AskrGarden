# Leaves and leaf shape

Leaves are **cards**: small textured rectangles with a cut-out leaf (or a sprig of needles, a blossom spray, a palm frond) in their texture. Two nodes make them, one for the places and one for the cards.

## TL;DR

1. Add **Leaves** after the last **Branches** node, then a **Leaf mesher** and link it to **Tree output**.
2. Set **Count** and **Size** in **Leaves**, and **Start** to keep the inside of the twigs bare.
3. Connect a **PBR material** with the leaf picture, **Alpha** on `mask` and **Two-sided** on.
4. Raise **Fold** and **Curl** a little, so the cards do not look like paper.
5. Trim the empty part of the picture with **Outline** in **Cutout and mesh**.

## How it works {#how}

```text
(skeleton) ──► Leaves ──► Leaf mesher ──► Tree output
                              ▲
             PBR material ────┘   (leaf texture, alpha mask, two-sided)
```

- [Leaves](../nodes/leaves.md) decides **where** the cards go: on which stems, how many, how big, facing where.
- [Leaf mesher](../nodes/leaf-mesher.md) decides **what** each card is: one plane or two crossed, how its normals shade, and how it is folded and curled.

## Placing leaves {#placing}

| Field | Key | What it does |
| --- | --- | --- |
| **Grow on** | `select` | which stems carry leaves (default: the newest level) |
| **Placement** | `placement` | as for branches; `random` uses a low-discrepancy sequence, so changing the count does not reshuffle the leaves already there |
| **Count** / **Density** | `count`, `density` | leaves per stem, or per meter of stem when density is above 0 |
| **Start** / **End** | `range_start`, `range_end` | the part of each stem that carries leaves |
| **Size** | `size` | card height, meters (takes variance) |
| **Angle** | `angle` | angle between leaf and stem, degrees |
| **Facing** | `orientation` | `follow_stem` keeps the stem in the card plane; `face_up` turns cards to the sky; `face_out` away from the stem |
| **Tilt jitter** | `tilt` | random turn of each card around its own axis, degrees |
| **Atlas variants** | `atlas_variants` | weight of each region of the leaf texture (one number per region) |
| **Tip cluster** | `tip_cluster` | extra leaves at the tip of each stem |

### Count {#count}

![Leaves per twig: 4, 12 and 30](/images/renders/leaves-count.png)

### Size {#size}

![Leaf size 0.18 m, 0.34 m and 0.6 m](/images/renders/leaves-size.png)

## Cards and normals {#cards}

| Field | Key | What it does |
| --- | --- | --- |
| **Card** | `card` | `quad` = one plane; `cross` = two crossed planes (needles, grass); `custom` = the mesh connected to the optional input |
| **Pivot** | `pivot` | where the card attaches: its base or its centre |
| **Normals** | `normals` | `flat` = the card's own normal; `crown` = blended toward the outside of the crown |
| **Crown blend** | `crown_amount` | how much crown normals replace card normals |
| **Clusters below** | `cluster_below` | LODs with less detail than this merge leaves into a few larger cards |

**Crown normals** fit an ellipsoid around the foliage and bend each card's normal toward the outside of it, so the canopy shades as one soft volume instead of many flat cards. It is the default.

Whether a card shows both faces is a **material** setting (**Two-sided** on the PBR material), not a mesher one.

## Leaf shape {#leaf-shape}

Flat cards look like paper from the side. The **Leaf shape** fields subdivide each `quad` or `cross` card and bend it. With all of them at 0 the card stays a flat 4-vertex plane, exactly as before.

![Flat, fold 0.6, curl 0.7, cup 0.7, twist 0.7](/images/renders/leaf-shape.png)

| Field | Key | Range | What it does |
| --- | --- | --- | --- |
| **Columns** / **Rows** | `subdiv_x`, `subdiv_y` | 1–8 | quads across and along each card; raised automatically when a shape needs them |
| **Fold** | `fold` | −1 … 1 | V-fold along the midrib; the sides lift toward the card normal (about 60° per side at 1) |
| **Curl** | `curl` | −1 … 1 | bends the card along its length, tip toward the normal (up to 90° at 1) |
| **Cup** | `cup` | −1 … 1 | bends the card across its width, a rounder fold (up to 120° in total at 1) |
| **Twist** | `twist` | −1 … 1 | twists the card around its midrib, up to 90° at the tip |
| **Shape variation** | `shape_jitter` | 0 … 1 | random variation of fold, curl, cup and twist per leaf, from the node's seeded stream |

Things to know:

- Each shape adds triangles: fold needs 2 columns, cup 4, curl, twist and variation 3 rows. Lower LODs use fewer rows and columns, and leaves merged into clusters stay flat.
- Normals and tangents follow the bent surface, so lighting and normal maps stay right.
- `custom` cards are never deformed.
- The wind flutter weight runs from 0.5 at the base of a leaf to 1 at its tip, so curled tips move more.

## The leaf texture {#texture}

A leaf texture is usually an **atlas**: several leaves in one image, each a rectangle. Set the rectangles in the leaf material's **Atlas regions** (the inspector draws them over the texture; **Split as a grid** fills a grid) and the mix in **Atlas variants** on the Leaves node. In each region the leaf base is at the bottom edge.

The leaf material uses **Alpha** `mask` with an **Alpha cutoff** (0.5 by default) and **Two-sided** on. More in [Materials and textures](./materials#leaves).

## Cut the card to the leaf {#cutout}

![The outline of an oak leaf in the Cutout and mesh panel](/images/editor/leaf-cutout.png)

A rectangle around a leaf is mostly empty, and the graphics card still pays for the empty part. A cutout is a mesh that hugs the picture. In the **Materials** workspace, open **Cutout and mesh**:

- **Outline** finds it in the picture, with the number of corners you choose;
- **Points**: drag them, double click to add one, `Del` to delete it;
- **Divide** adds points on the midrib, where the leaf folds and curls;
- **Align** says where the leaf is attached (green) and where it points (yellow), for pictures drawn at an angle;
- **Whole card** goes back to the rectangle.

More corners mean less empty space and more triangles: a leaf with 8 corners and a fold has 8 triangles instead of 2. The panel shows how much of the mesh is leaf. Each region of the atlas has its own cutout. Far LODs use the outline without the points inside.

## Leaves that run into each other {#room}

Two fields of the **Leaves** node, both off at first, leave out leaves that land in the wrong place:

- **Room between leaves**: how close two leaves may be, in leaf sizes. 0.5 can take more than half of a dense crown.
- **Keep out of the bark**: no leaf inside another branch.

## Leaves on custom meshes, fruits {#custom}

Connect a [Mesh input](../nodes/mesh-input.md) node (GLB, glTF, OBJ or FBX) to the leaf mesher's optional mesh input and set **Card** to `custom`: every leaf placement then gets a copy of that mesh. Use it for hand-made leaf clusters, fruits or flowers.

## Troubleshooting

| What you see | Why | Fix |
| --- | --- | --- |
| The leaves are solid rectangles | The material is `opaque`, or the picture has no alpha | Set **Alpha** to `mask` and use a picture with a transparent background |
| The leaves vanish from one side | **Two-sided** is off | Turn it on in the PBR material |
| The crown looks like flat cards | **Normals** is `flat` | Use `crown`, the default, and raise **Crown blend** |
| There are too many triangles | One card per leaf, or a high **Fold** and **Curl** on many cards | Draw a twig on each card and lower **Count** |
| The leaf shape does nothing | `custom` cards are never deformed | Shape the mesh itself, or use `quad` or `cross` |

## Related

- [Leaves](../nodes/leaves.md)
- [Leaf mesher](../nodes/leaf-mesher.md)
- [Materials and textures](materials.md)
- [Seasons](seasons.md)
