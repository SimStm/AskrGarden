# Several trees and leaf instances

One project can give a whole family of trees, and a file can hold each leaf shape only once.

## TL;DR

1. In the export dialog, turn on **Several trees** and say how many of each class.
2. Export: each tree gets its own model and manifest, and they share the textures.
3. Scatter them with the shares in `<name>_variants.json`.
4. For leaves with many triangles, turn on **Leaves as instances** in the Tree output node and export GLB, glTF or USD.

## Several trees {#variants}

**What it is for:** a forest without clones. One project gives several trees, each with its own seed, in size classes.

![An oak and a silver birch as sapling, young, mature and dead trees](/images/renders/variants.png)

Each tree fills its own picture: the sapling is about a quarter as tall as the mature one.

In the export dialog turn on **Several trees** and say how many of each. From the command line:

```sh
askrgarden-cli export oak.askrgarden -f glb -o out --variants sapling:1,young:2,mature:3,dead:1
askrgarden-cli export oak.askrgarden -f glb -o out --variants 4
```

| Class | What it is |
| --- | --- |
| **Saplings** | the tree in its first years: short, thin, with few branches. The leaves have their full size |
| **Young** | about half grown |
| **Mature** | the tree of the project. The first one is exactly the one you see in the editor |
| **Dead** | no leaves, and part of the thin branches gone |

Every tree is a model with its own manifest, `<name>_<class>_<letter>`. They share the texture files, unless you ask for a single atlas. Your project is not changed. SPM is left out: it holds one project.

### How many of each to plant {#weights}

`<name>_variants.json` lists the trees for a scatter tool:

| Key | Content |
| --- | --- |
| `name`, `class`, `seed`, `age` | which tree it is |
| `weight` | its share inside a forest |
| `edge_weight` | its share at the border, where young trees grow |
| `height_m`, `crown_radius_m` | how much room it needs |
| `export`, `files` | its manifest and its files |

Each kind of weight adds up to 1. Go from `edge_weight` to `weight` over the first metres of the forest and the border slopes down by itself.

## Leaves as instances {#instances}

**What it is for:** leaves with many triangles, in an engine that draws instances. Turn on **Leaves as instances** in the [Tree output](../reference/nodes#tree_output) node. The file then holds each leaf shape once, with the list of places where it is drawn.

| Format | What is written |
| --- | --- |
| **GLB**, **glTF** | the extension `EXT_mesh_gpu_instancing`. A program that does not know it refuses the file |
| **USD** | a `PointInstancer` for each shape |
| **FBX**, **OBJ** | every leaf in the mesh, as always |

Leaves that are all different stay in the mesh: with **Shape variation**, or bent along their branch. The wind numbers of each leaf go with its copy, as `_TREEGEN_WIND` and `_TREEGEN_PIVOT`; the shaders of the engine packages do not read them.

In Unity you do not need this for a forest: the package draws whole trees as instances.

## Troubleshooting

| What you see | Why | Fix |
| --- | --- | --- |
| A program refuses the GLB | It does not know `EXT_mesh_gpu_instancing` | Turn **Leaves as instances** off |
| The file did not get smaller | The leaves are all different | Set **Shape variation** to 0, or keep the leaves in the mesh |
| There is no SPM of the other trees | An SPM holds one project | Export another format |
| Each tree has its own textures | **Single atlas** is on | Use separate textures |

## Related

- [The export dialog](dialog.md)
- [The export manifest](manifest.md)
- [Growth stages](../tutorials/4-growth-stages.md)
- [Impostors and large forests in Unity](../engines/unity-impostors.md)
