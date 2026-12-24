# Edit single branches

The nodes grow the tree. When one branch is in the wrong place, change only that one: the rest stays as it was, and the
tree is still procedural.

## The three tools {#tools}

![A branch chosen with the Branch tool, with its yellow dots](/images/editor/branch-tool.png)

They are at the left of the bar over the 3D view.

| Tool | What it does |
| --- | --- |
| **Rules** | the mouse only turns the view |
| **Branch** | click a branch to choose it; drag its yellow dots to bend it; `Del` hides it and all that grows on it |
| **Draw** | press on the bark and pull: a new branch grows along the line you draw |

## The numbers of a branch {#numbers}

With a branch chosen, **Properties** has a tab for it: **Place on its parent** (0 = base, 1 = tip), **Turn around**,
**Tilt**, **Length** and **Thickness** (times what the rules gave). A changed number can go back to the rule on its own.

**Hand edits** shows how many there are in the tree, and **Undo all** removes them.

## What happens when the rules change {#rules}

- Leaves and twigs that grow later follow the edited branch.
- An edit belongs to one branch of one node. Changing another node keeps it.
- If the rules no longer grow that branch (fewer branches, for example), the edit waits. It applies again if the branch
  comes back.
- Another seed gives another tree: the edits stay on the branches with the same number, which may be elsewhere.

Edits work on the **Trunk**, **Branches**, **Space colonization** and **L-system** nodes. They are saved in the project,
and the command line and the MCP server build them too.
