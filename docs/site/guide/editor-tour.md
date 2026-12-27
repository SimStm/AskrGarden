# Tour of the editor

The editor works like a desktop program inside the browser: a menu bar, panels you arrange, shortcuts and dialogs. `askrgarden-cli serve --app` opens it in its own window. It is available in **Portuguese** and **English** (**View** menu or **Preferences**).

![The editor, dark theme](/images/editor.png)

## TL;DR

1. Pick a workspace in the title bar: **Model**, **Materials** or **Wind** (keys `1`, `2`, `3`).
2. Drag a node from **Nodes** to **Graph** and link it to its neighbours.
3. Select a node and change it in **Properties**. The info button explains each field.
4. Orbit the **Preview** with the left button, and check the light, the wind, the season and the LODs in its bar.
5. Press `Ctrl+K` to find any command by its name.
6. Look at **Problems** when a node has a coloured border.

## Welcome window {#welcome}

![The welcome window](/images/editor/welcome.png)

It opens with the app: a new tree, open a project, import, or continue where you left off; ready trees to start from; and your recent projects. Turn it off in the window or in **Preferences**; the File menu opens it again.

AskrGarden keeps an automatic draft of the tree you are editing. After a crash or a closed window, **Recover draft** brings it back.

## Title bar {#title-bar}

From left to right: the AskrGarden icon, the menus (**File**, **Edit**, **View**, **Help**), the [workspaces](#workspaces), undo / redo / save, the name of the tree and whether it is saved, the command palette, the preferences and **Export**. A thin bar under the title bar runs while the tree is being built, baked, saved or exported.

On a narrow window the labels drop away in steps; each one stays as a tooltip and in the menus.

## Workspaces {#workspaces}

The switch in the title bar (or the keys `1`, `2`, `3`) changes what is around the 3D view. The tree and the camera stay.

| Workspace | For |
| --- | --- |
| **Model** | the nodes, the **Scene** (what grows on what), the graph and the properties |
| **Materials** | the materials, their **Maps**, the [leaf cutout](../building/leaves#cutout) and the [seasons](../building/seasons) |
| **Wind** | wind **Conditions**, **Gusts** in time, the wind numbers of the tree and its [skeleton](../export/bones) |

Each one keeps its own arrangement of panels.

## The panels {#panels}

| Panel | What it holds |
| --- | --- |
| **Nodes** | the node library, grouped by family, with a search box; hover an entry for its help |
| **Graph** | the nodes and their links |
| **Preview** | the 3D view of the tree; you can open up to 6 |
| **Properties** | the fields of the selected node |
| **Problems** | errors and warnings, each with its node and field |

You can move, split, stack and resize every panel: see [Panels and layouts](./dock-and-layouts).

## Nodes panel {#nodes-panel}

Drag a node onto the graph, double-click it or press `+` to add it near the centre of the view. Each kind of node has its own icon, also in the right-click menu of the graph.

## Graph {#graph}

- Ports are coloured by the type of value they carry; a link between different types is refused while you drag.
- `Shift` + drag selects several nodes; `Ctrl` / `Shift` + click adds to the selection. A selection moves, copies (`Ctrl+C` / `Ctrl+V`), duplicates (`Ctrl+D`) and deletes together. Copy and paste also work between projects.
- `L` (or **Auto layout**) arranges the graph left to right.
- A node shows what it holds: a texture thumbnail on a material, a colour swatch, its main numbers.
- A node that does not reach the **Tree output** gets a **yellow dashed border**: its problems are warnings, so a half-built part never blocks the tree. A node with a blocking error gets a **red border** and its message.
- Right-click a node for duplicate, copy, disconnect and delete; right-click the empty graph to add a node, paste, select all, arrange or fit the view.

## Properties {#properties}

Three tabs: **Node** (the selected node), **Tree** (name, **Seed**, facts about the tree) and **Output** (LODs, engine, impostor). The Wind workspace adds **Wind**.

The fields are in collapsible groups (Main, Advanced, Textures, LODs, Engine, Impostor…) with a filter box. Next to each field:

![Properties of a Branches node, with the info card of Angle open](/images/editor/inspector.png)

- an **info button** with what it does, its range and its default (the text comes from the node registry, the same text as the [Node reference](../reference/nodes));
- a mark when the value differs from the default, with **Reset to default**.

A wrong value is shown in red under the field and is not sent. Numbers that can vary have a mode switch: **Constant**, **± variance** or **Curve** ([How the graph works](../building/graph#varying)). Texture fields show the picture, with **Browse**, drop a file, or pick from the project ([Materials and textures](../building/materials)).

## Preview {#preview}

Orbit with the left mouse button, zoom with the wheel. The **axis gizmo** at the top right turns with the camera: click X, Y or Z to look from that side, click the centre for perspective, drag it to orbit.

The bar over the view:

| Button | What it holds |
| --- | --- |
| **Rules**, **Branch**, **Draw** | [edit single branches](../building/hand-editing) |
| **Light** | direction, height and strength of the sun, shadows, background; for an imported tree, **Light of the imported file** |
| **Wind** | on or off, strength, gusts, direction |
| **Season** | [spring to winter](../building/seasons) |
| **Show** | the surface (**Lit**, **Color**, **Normals**, **Occlusion**, **UV**, **Parts**), one [wind channel](../building/lods-and-wind#channels), wireframe, skeleton, grid, scale, turntable |
| **LOD** | one per LOD, then **Impostor** |
| **Photo**, **Frame** | save a picture (PNG); fit the tree in the view |

In a narrow view the names go away and stay as tooltips.

With the impostor shown, more toggles appear: **Blend 3 views**, **Parallax**, **Show views**, **Side by side**, **Debug** and **Bake impostor again** ([Impostors](../building/impostors#preview)).

Each preview has its own settings. **View → Add preview** opens another one, for example LOD 0 and LOD 2 side by side; four previews of the same LOD cost one build.

## Status bar {#status-bar}

The build state with a spinner, then the numbers of the LOD on screen: vertices, triangles, stems, leaves and the build time, and the count of problems.

## Command palette and shortcuts {#shortcuts}

`Ctrl+K` opens the **command palette**: type part of a command, a panel, a layout or a recent file. `F1` lists every shortcut.

![The command palette](/images/editor/palette.png)

| Keys | Does |
| --- | --- |
| `Ctrl+S` / `Ctrl+Shift+S` | save / save as |
| `Ctrl+O` | open (gallery) |
| `Ctrl+Shift+O` | open from the computer |
| `Ctrl+E` | export |
| `Ctrl+,` | preferences |
| `Ctrl+Z` / `Ctrl+Y` | undo / redo (edits of one field within 0.8 s merge) |
| `Ctrl+C` / `Ctrl+V` / `Ctrl+D` | copy / paste / duplicate nodes |
| `Ctrl+A`, `Delete` | select all, delete |
| `F` | fit the view |
| `L` | auto layout |
| `R` | re-roll the seed |
| `+` / `-` | zoom |
| `1`, `2`, `3` | workspace: Model, Materials, Wind |
| `F1` | keyboard shortcuts |

## Preferences {#preferences}

`Ctrl+,` opens **Preferences**: language; theme (dark, light, system), accent colour and density; autosave after each change; warn before discarding changes; the wait before rebuilding; how many cores, or the graphics card, draw the impostors; graph options (snap to grid, minimap, thumbnails and values on nodes, animated links, link style, background); inline help under each field; the technical key of each parameter; under **Files**, the default folder for your trees; and, under **Forge apps**, the other Forge apps found on this computer, such as PBrokkR. Preferences are stored in the browser; the default folder is stored for your user account.

![The Preferences dialog](/images/editor/preferences.png)

![The light theme](/images/editor-light.png)

## Leave your feedback {#feedback}

**Help > Leave your feedback** sends a note to the author: your name and e-mail, the kind (general, bug report, feature idea, other suggestion, complaint, other), 1 to 5 stars and your comments, plus optional "what you liked" and "what you did not like". It is the only time AskrGarden talks to the internet, and only when you press **Send**. Your name and e-mail are remembered on this computer for the next time. If there is no connection, the text stays in the form and you can try again.

## Troubleshooting

| What you see | Why | Fix |
| --- | --- | --- |
| A node has a yellow dashed border | It does not reach the **Tree output** | Connect it, or leave it: it does not block the tree |
| A node has a red border | It has a blocking error | Read it in **Problems** and fix the field |
| A value is red and nothing changes | It is outside the range, so it was not sent | Type a value inside the range shown by the info button |
| The work was lost in a crash | It was not saved | **Recover draft** in the welcome window |

## Related

- [Panels and layouts](dock-and-layouts.md)
- [How the graph works](../building/graph.md)
- [Your first tree](first-tree.md)
