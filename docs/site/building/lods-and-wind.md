# LODs and wind data

The **Tree output** node holds what a game engine needs beyond the mesh: the levels of detail (LODs), the wind data, shadow meshes, collision capsules and the impostor.

## TL;DR

1. Select **Tree output** and list the detail of each LOD in **LODs**; the default is 1.0, 0.5 and 0.2.
2. Check each level with the LOD buttons of the preview.
3. Keep **Wind data** on for an engine, and turn it off for a render or a plain viewer.
4. Set how much the tree moves in the **Wind** workspace.
5. Turn on **Shadow proxies**, **Collision capsules** and the **Impostor** when the scene needs them.

## Settings of the Tree output {#settings}

| Field | Key | What it does |
| --- | --- | --- |
| **LODs** | `lods` | detail fraction of each LOD, from 1.0 (everything) down; default `[1.0, 0.5, 0.2]` |
| **Switch sizes** | `lod_screen_sizes` | screen-height fraction where each LOD ends (empty = suggested) |
| **Wind data** | `wind_data` | writes the wind channels (on by default) |
| **Merge by material** | `merge_by_material` | one mesh part per material in each LOD |
| **Shadow proxies** | `shadow_proxy` | also writes a cheaper shadow-casting mesh per LOD |
| **Collision capsules** | `collision` | writes trunk and bough capsules into the export manifest |
| **Species tag** | `species` | a free tag in the export manifest, for scatter tools |
| **Impostor** | `impostor` | the octahedral impostor: see [Impostors](./impostors) |

## How the LODs are made {#lods}

Lower LODs are **not** made by decimating triangles. They are rebuilt from the **skeleton**:

- the thinnest stems are dropped first (by radius rank; **LOD stem drop** on the Bark mesher tunes how fast);
- fewer sides around each tube and fewer rings along it;
- leaves are merged into fewer, larger cards that keep the total leaf area within about 10 %, so the crown does not thin out; below **Clusters below** they become a few card clusters.

![The broadleaf preset at LOD 0 (1.0), LOD 1 (0.5) and LOD 2 (0.2)](/images/renders/lods.png)

| broadleaf | Detail | Triangles | Vertices |
| --- | --- | --- | --- |
| LOD 0 | 1.0 | 11,865 | 10,803 |
| LOD 1 | 0.5 | 3,147 | 3,818 |
| LOD 2 | 0.2 | 800 | 1,230 |

(Numbers from an export of `samples/broadleaf_textured.askrgarden`.)

Each LOD is its own mesh named `<name>_LOD<n>`, which is the name Unity uses to build an LOD Group. A suggested switch size for each is written in the export manifest. With an impostor, the last mesh gives way to it at 12 % of the screen height; without one, the last mesh stays until 2 %. Raise the last value for a lighter scene, lower it to keep the mesh closer to the horizon. Every mesh stays under 65,535 vertices per part.

Design the lean LOD first and add detail upward, so every LOD keeps the silhouette. Check each LOD in the preview with the LOD buttons.

## Shadow proxies {#shadow}

With **Shadow proxies** on, each LOD gets `<name>_LOD<n>_Shadow`: cheaper, no wind data, leaves as clusters. In an engine, set the proxy to cast shadows only and the LOD meshes to cast none.

## Wind data {#wind}

With **Wind data** on, every vertex carries the numbers a wind shader needs, in standard channels every importer keeps. The layout is called `treegen_wind_v1`.

| Channel | Meaning | Range |
| --- | --- | --- |
| `COLOR_0.r` | flutter weight: 0 on wood near the stem, 1 at leaf edges | 0–1 |
| `COLOR_0.g` | phase: random per stem (per leaf on cards), so neighbours do not move together | 0–1 |
| `COLOR_0.b` | branch bend weight: 0 at the stem base, growing to the tip | 0–1 |
| `COLOR_0.a` | crown ambient occlusion (darker inside the crown) | 0–1 |
| `TEXCOORD_1.xy` | pivot of the stem this vertex bends around: x, y (meters) | — |
| `TEXCOORD_2.x` | pivot z | — |
| `TEXCOORD_2.y` | hierarchy level: 0 trunk, 1 deepest level | 0–1 |

In Unity these are `color`, `uv1` and `uv2` (FBX: the vertex colour layer and UV sets 1 and 2). The meaning is also written into the export manifest.

A stem that survives into a lower LOD keeps exactly its LOD 0 pivot, phase and level, and a merged leaf card takes the values of a leaf it replaces, so wind does not jump at an LOD switch. Shaders should still fade the wind out before the last switch.

### How much this tree moves {#profile}

A stiff oak and a willow do not move alike. The **Wind** workspace has the numbers of the tree: how far and how fast the whole tree, the branches and the leaves move, with starting points such as **Stiff** or **Supple**. They are exported with the tree, and the engine shaders use them. **Conditions** (calm to storm) and **Gusts** only change what you see in the editor: in the game, the wind of the scene decides.

### See the channels in the preview {#channels}

The shading row of the preview shows one channel as grey: `R` flutter, `G` phase, `B` bend, `A` crown AO.

![The preview showing the R channel of the vertex colour](/images/editor/wind-channel.png)

Click **R** to see where leaves flutter in the wind. Click again to return to the shaded tree.

<video controls muted playsinline preload="metadata" src="/askrgarden/docs/videos/wind.mp4"></video>

::: warning Plain viewers tint the tree
glTF viewers (and Blender's default import) multiply the base colour by `COLOR_0`, where the wind data lives, so a tree with wind data looks dark or coloured there. For a render or a plain viewer, turn **Wind data** off. In an engine, the tree's shader reads the channels as data.
:::

The [shaders for Unity, Godot and Unreal](../engines/shaders) read this layout.

## Collision and placement data {#placement}

The export manifest also carries what a scatter tool needs: the species tag, the height, the crown radius, the trunk base radius and **collision capsules** along the trunk and main boughs.

## Troubleshooting

| What you see | Why | Fix |
| --- | --- | --- |
| The tree is dark or tinted in Blender or a viewer | It multiplies the colour by the wind data | Turn **Wind data** off for that export |
| The tree does not move in the engine | A normal material ignores the wind data | Use the [shaders of your engine](../engines/shaders) |
| Thin branches vanish too soon | Low LODs drop the thinnest stems first | Raise the fraction in **LODs**, or lower **LOD stem drop** in the **Bark mesher** |
| The mesh changes to the impostor too close | The last value of **Switch sizes** is high | Lower it to keep the mesh longer |

## Related

- [Tree output](../nodes/tree-output.md)
- [Impostors](impostors.md)
- [Engine shaders](../engines/shaders.md)
- [Formats compared](../export/index.md)
