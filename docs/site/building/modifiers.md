# Modifiers

Modifiers take a skeleton and return it changed. Put them in the chain where they should act: a Bend before the next Branches node bends only the stems made so far.

## TL;DR

1. Put the modifier in the chain right after the stems it should change.
2. Use **Bend** for hanging or upturned branches and **Wobble** for irregular ones.
3. Use **Prune** to thin a crown or clip it to a volume.
4. End the branches with a **Radius rule**, so each parent is as thick as its children need.
5. Use **Age** for younger versions of the same tree.

## Which one do I need? {#choose}

| Node | What it does | Typical use |
| --- | --- | --- |
| [Bend](../nodes/bend.md) | bends stems toward gravity, up, the sun or a direction of your own | weeping whips, a curved palm stem, upturned branch ends |
| [Prune](../nodes/prune.md) | removes stems: too thin, too deep, at random, or outside a volume | thinning a crown, topiary |
| [Radius rule](../nodes/radius-rule.md) | rebuilds radii from the tips to the root (pipe model) and adds root flare | natural thickness after all branch levels |
| [Wobble](../nodes/wobble.md) | seeded noise along stems | less regular branches |
| [Age](../nodes/age.md) | shows the same tree when it was younger | saplings, growth stages |

## Bend {#bend}

| Field | Key | What it does |
| --- | --- | --- |
| **Toward** | `direction` | `gravity` (down), `up`, `sun` (up and slightly sideways) or `custom` |
| **Custom direction** | `custom_direction` | the vector used with `custom` |
| **Strength** | `strength` | bend angle at the tip, degrees; a curve over `along_stem` shapes it |
| **Stems** | `select` | which stems bend |

`weeping_willow` uses a 120° gravity bend on its last level; `araucaria` uses an along-stem bend that curls branch ends up; `coconut_palm` bends the trunk itself.

## Prune {#prune}

| Field | Key | What it does |
| --- | --- | --- |
| **Min radius** | `min_radius` | removes stems thinner than this at their base, meters |
| **Max level** | `max_level` | removes stems deeper than this level (0 = trunk) |
| **Knock out** | `knockout` | removes this fraction of stems at random |
| **Inside fraction** | `inside_fraction` | with a volume connected: keeps a stem when at least this share of its points is inside |

Removing a stem removes its children too.

## Radius rule {#radius-rule}

| Field | Key | What it does |
| --- | --- | --- |
| **Exponent** | `exponent` | 2 = da Vinci's rule; 2 to 3 in practice; higher makes parents thinner |
| **Min tip radius** | `min_tip_radius` | the smallest radius at any tip, meters |
| **Taper** | `taper` | multiplier along each stem (use a curve over `along_stem`) |
| **Root flare** / **Flare height** | `flare`, `flare_height` | extra radius at the base of trunk stems |
| **Scale** | `scale` | multiplies every radius at the end |

![Exponent 2.0, 2.3 and 3.0, seen from the side](/images/renders/radius-exponent.png)

## Wobble {#wobble}

| Field | Key | What it does |
| --- | --- | --- |
| **Amount** | `amount` | sideways offset as a fraction of the stem length |
| **Frequency** | `frequency` | waves per meter |
| **Stems** | `select` | which stems wobble |

The Trunk node has its own wobble; this node adds wobble to any level.

## Age {#age}

![The same tree at age 0.2, 0.4, 0.7 and 1](/images/renders/age.png)

Put it after the last Branches node and before the leaves. Drag **Age** to watch the tree grow.

| Field | Key | What it does |
| --- | --- | --- |
| **Age** | `age` | from 0 (just sprouted) to 1 (as the other nodes made it) |
| **Height first** | `height_first` | part of its life a stem takes to reach its full length; after that it only thickens |
| **Thickness** | `thickness` | how late stems thicken; above 1 a young tree is more slender |
| **Crown rises** | `crown_rises` | 0: branches appear where they will stay; 1: they are there from the start and climb with the trunk |

New wood is thin: each stretch thickens from the moment it is made, and branches keep their shape from one age to the next. For growth stages in a game, export the tree once per age. Leaves are placed again on the branches of each age, so they do not keep their places.

## Troubleshooting

| What you see | Why | Fix |
| --- | --- | --- |
| The twigs do not bend | They are made after the **Bend** node | Move **Bend** after them, or set **Stems** to their level |
| Twigs vanished with a branch | **Prune** removes what grows on a removed stem | Lower **Knock out** or **Min radius** |
| The branches are too thin | **Exponent** is high | Bring it closer to 2, or raise **Min tip radius** |
| The leaves stay when the tree gets younger | **Age** is after them | Put it before **Leaves** and the meshers |

## Related

- [Bend](../nodes/bend.md)
- [Prune](../nodes/prune.md)
- [Radius rule](../nodes/radius-rule.md)
- [Wobble](../nodes/wobble.md)
- [Age](../nodes/age.md)
