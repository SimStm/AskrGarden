# Gallery and species library

AskrGarden comes with ready trees, from five simple presets to 41 textured species. The gallery is where you find them, together with the trees you save.

## TL;DR

1. Press `Ctrl+O` to open the gallery.
2. Open **Templates** for a new tree from a preset, or **Examples** for the textured species.
3. Double-click a card, change the tree and **Save** your own copy.
4. Rename, duplicate, move or delete from the menu of a card.

## The gallery {#gallery}

`Ctrl+O` (**File → Open project…**) opens the gallery: a file browser for your trees.

![The gallery, with folders on the left and a thumbnail of every tree](/images/gallery.png)

- **Left:** the folder tree of your library (all projects, recent, and **Examples**, the trees that ship with the program), each folder with its count, and **Open from the computer** for any `.askrgarden` elsewhere.
- **Right:** a card per tree with its thumbnail, name, species and folder. Grid or list, thumbnail size, sort by name, date or folder, and a search box.
- **A card's menu:** rename, duplicate, move to another folder, delete. Deleted trees go to `.trash` in the library, not to oblivion. You can also create folders.
- Double-click a card (or press `Enter`) to open it.

**Examples** are read-only. Open one, change it, and **Save** asks where to put your own copy; its textures are copied along.

## Templates {#templates}

The **Templates** tab starts a new tree from a preset, grouped by category, each with its own thumbnail. From the command line, `askrgarden-cli new <file> --preset <id>` does the same.

![The five base trees, as they ship in Examples with textures: broadleaf, conifer, birch, bush, colonized](/images/renders/presets.png)

| Preset | What it is | LOD0 triangles |
| --- | --- | --- |
| `broadleaf` | deciduous tree, about 9 m, open crown | about 12k |
| `conifer` | spruce-like, whorled boughs, cross-card needles, about 13 m | about 17.5k |
| `birch` | slender, pale bark, light crown with hanging twigs, about 10.5 m | about 12.5k |
| `bush` | six stems from the ground, dense small leaves, about 2 m | about 5k |
| `colonized` | crown grown by space colonization inside an ellipsoid | about 18k |

## The species library {#species}

41 more trees, palms and shrubs, from a 1 m boxwood ball to a 75 m sequoia (5k to 100k triangles at LOD0). Each is built only from the same nodes you can edit, sized from botanical references. As templates they come with plain colours; `samples/library/<category>/` holds the same trees with PBR bark and leaf textures, which you open from **Examples** in the gallery.

![Some trees of the species library](/images/species.jpg)

| Category | Species (preset ids) |
| --- | --- |
| Broadleaf | `english_oak`, `mango`, `strangler_fig`, `baobab`, `jacaranda`, `yellow_ipe`, `acacia_umbrella`, `maple_autumn`, `cherry_blossom`, `weeping_willow`, `lombardy_poplar`, `silver_birch`, `olive`, `beech`, `rubber_tree_kapok`, `embauba`, `jabuticaba`, `eucalyptus` |
| Conifers | `norway_spruce`, `scots_pine`, `italian_stone_pine`, `italian_cypress`, `giant_sequoia`, `araucaria`, `cedar_of_lebanon`, `larch` |
| Palms | `coconut_palm`, `royal_palm`, `date_palm_small` |
| Swamp and dead | `bald_cypress`, `mangrove`, `dead_snag` |
| Shrubs and topiary | `round_boxwood_ball`, `square_hedge_block`, `cone_topiary`, `spiral_or_cloud_topiary`, `wild_bush`, `bamboo_clump` |
| Exotic shapes | `dragon_tree`, `banana_plant`, `joshua_tree` |

### Leaves are whole twigs {#twigs}

One card per leaf would need far too many triangles. In the textured trees each card shows a small **twig**: a stalk with ten to twenty leaves. The picture holds four different twigs, and every card takes one of them. The mesh is cut close to the leaves, so little empty picture is drawn. To do the same in your own tree:

1. In the leaf **PBR material**, choose a picture with four twigs and set the atlas to four cells.
2. In **Leaves**, give the four variants the same weight and make the size that of a twig (0.5 to 1 m on a large tree).
3. Lower the count: a twig stands for many leaves.

### Learn from a species {#learn}

Each species is a good lesson in one idea. Open it and look at its graph:

| Species | The idea to look at |
| --- | --- |
| `lombardy_poplar` | 50 branches at a narrow angle (12–24°) make a column |
| `weeping_willow` | a third branch level with strong gravity and a **Bend** node makes hanging whips |
| `mango`, `acacia_umbrella` | a few scaffold limbs, then **Space colonization** into a volume |
| `round_boxwood_ball`, `cone_topiary` | colonization plus **Prune** to the volume: a clipped shape |
| `baobab` | a very thick trunk with a high tip ratio: a bottle |
| `bald_cypress` | a second **Trunk** node makes the knees around the base |
| `coconut_palm` | a **Bend** on the trunk and rows of frond cards |

### Known compromises {#compromises}

Some shapes are approximations, because a node they would need does not exist yet:

- **Kapok buttresses** are ridges of the root flare, softer than the real planks.
- **Mangrove prop roots**, **bald cypress knees** and some **strangler fig** aerial roots are approximate.
- The **cloud topiary** is stacked pads, not a spiral.
- The **bamboo clump** and the **oak** are heavy (90k to 100k triangles) and topiaries take several seconds to build.

## Troubleshooting

| What you see | Why | Fix |
| --- | --- | --- |
| The species has plain colours | It was started from **Templates** | Open the same tree from **Examples**, which has the textures |
| **Save** asks for a name | **Examples** are read-only | Save your own copy; its textures go along |
| A deleted tree is needed again | Deleting moves it | Look in `.trash` inside the library folder |
| The preview takes several seconds | Topiaries, the bamboo clump and the oak are heavy | Work on a lower LOD, or lower the number of leaves or attractors |

## Related

- [Saving and files](files.md)
- [Crowns that fill a shape](../building/crown-shapes.md)
- [Leaves and leaf shape](../building/leaves.md)
