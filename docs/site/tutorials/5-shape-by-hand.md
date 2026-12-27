# Shape a tree by hand and trim its leaves

Fix one branch without losing the rules of the tree, then make the leaves cheaper to draw.

## TL;DR

1. Choose **Branch** and click a branch; drag its yellow dots, or press `Del` to hide it.
2. Choose **Draw** and pull a new branch out of the bark.
3. Check the number of changes in **Hand edits**.
4. In **Materials**, open **Cutout and mesh** and click **Outline** to trim the leaf.

## 1. Pick a branch {#pick}

Choose **Branch** at the left of the bar over the 3D view and click a branch.

![A branch chosen with the Branch tool, with its yellow dots](/images/editor/branch-tool.png)

Drag the yellow dots to bend it. `Del` hides it with all that grows on it. `Ctrl+Z` undoes.

## 2. Draw a new one {#draw}

Choose **Draw**, press on the bark and pull. The new branch gets twigs and leaves from the same rules.

## 3. Check the edits {#check}

**Hand edits**, in **Properties**, shows how many there are. Change the trunk height: the edited branches follow.

## 4. Trim the leaf {#trim}

Go to the **Materials** workspace, choose the leaf material and open **Cutout and mesh**. Click **Outline**.

![The outline of an oak leaf in the Cutout and mesh panel](/images/editor/leaf-cutout.png)

The mesh now hugs the leaf, so fewer transparent pixels are drawn. Drag the points to adjust it. Fewer corners cost fewer triangles; a closer outline costs fewer pixels.

## Troubleshooting

| What you see | Why | Fix |
| --- | --- | --- |
| A click does not choose a branch | The active tool is **Rules** | Choose **Branch** |
| The outline cuts the leaf | It has too few corners | Raise the number of corners, or drag the points |
| The leaf turned the wrong way | The picture is drawn at an angle | Set where it is attached and where it points with **Align** |

## Related

- [Edit single branches](../building/hand-editing.md)
- [Leaves and leaf shape](../building/leaves.md)
