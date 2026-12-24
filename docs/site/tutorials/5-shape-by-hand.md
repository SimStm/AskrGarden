# Shape a tree by hand and trim its leaves

Fix one branch without losing the rules of the tree, then make the leaves cheaper to draw.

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

The mesh now hugs the leaf, so fewer transparent pixels are drawn. Drag the points to adjust it. Fewer corners cost fewer triangles;
a closer outline costs fewer pixels.
