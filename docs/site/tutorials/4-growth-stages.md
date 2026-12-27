# Growth stages: from sapling to tree

Make the same tree at several ages, for a game where trees grow.

## TL;DR

1. Add **Age** after the last **Branches** node and before the leaves and the bark.
2. Drag it from 1 to 0 to see the tree at each age.
3. Save one file per stage, for example at 0.25, 0.5 and 1.
4. Export each file and swap the models in the game.

## 1. Add the Age node {#add}

Look for **Age** in the **Nodes** panel and drag it to the graph. Connect it after the last **Branches** node and before the leaves and the bark: both must read the skeleton that comes out of **Age**.

## 2. Watch it grow {#watch}

Drag **Age** from 1 down to 0.

![The same tree at age 0.2, 0.4, 0.7 and 1](/images/renders/age.png)

- The young tree is too stout? Raise **Thickness**.
- The branches should start low and climb with the trunk? Raise **Crown rises**.

## 3. One file per stage {#files}

Set **Age** to 0.25, save as `oak_1`, then 0.5 as `oak_2`, and 1 as `oak_3`. Export them:

```sh
askrgarden-cli export oak_1.askrgarden -f glb -o out/oak_1
askrgarden-cli export oak_2.askrgarden -f glb -o out/oak_2
askrgarden-cli export oak_3.askrgarden -f glb -o out/oak_3
```

## 4. In the game {#game}

Swap one model for the next. Trunk and branches keep their shape from one age to the next, so the change is small. Leaves are placed again at each age: hide the swap with a fade.

## Troubleshooting

| What you see | Why | Fix |
| --- | --- | --- |
| The leaves or the bark do not change | They read the skeleton from before **Age** | Connect both to the output of **Age** |
| The young tree is too stout | It thickens too early | Raise **Thickness** |
| The leaves jump at the swap | They are placed again at each age | Hide the swap with a fade |

## Related

- [Age](../nodes/age.md)
- [Modifiers](../building/modifiers.md)
- [Command line](../reference/cli.md)
