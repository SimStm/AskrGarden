# Seasons

One tree can be built in spring, summer, autumn or winter. The bark and the branches stay the same; the leaves change
colour, and part of them falls.

## See a season {#see}

![The Season menu and an oak in autumn](/images/editor/seasons.png)

Open **Season** in the bar over the 3D view and pick one. The choice belongs to the project: it is saved, it can be
undone, and the export uses it. **None** is the tree as the material describes it.

The deciduous species of the library already have their seasons. If no leaf material has them yet, **Suggest colours**
fills in a usual set to start from.

## Describe a season {#describe}

Select the leaf material and open **Leaves by season**. For each season:

| Field | What it does |
| --- | --- |
| **Colour of the leaves** | repaints the leaf picture; its light and dark parts stay |
| **Leaves** | how many stay on the tree (0% = none) |
| **Use another picture** | a leaf picture of your own for that season |

What you leave alone stays as the material is.

The leaves left in autumn are some of the summer ones, in the same places, so two exports of the same tree match.

## Export {#export}

The export writes the season chosen in the project. To write all four at once, one folder for each:

```sh
askrgarden-cli export oak.askrgarden -f glb -o out --season all
```

Each season is its own model with its own textures: there is no slider in the engine that goes from one to the next.
Snow, flowers and fruit are not made by the season.
