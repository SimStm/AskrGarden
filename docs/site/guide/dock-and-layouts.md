# Panels and layouts

Every block of the editor is a panel: **Nodes**, **Graph**, **Preview** (up to 6), **Properties** and
**Problems**. You arrange them like in a desktop program, and the editor remembers your arrangement.

![Four previews, each with its own LOD and angle](/images/editor-layout.png)

## Move a panel {#move}

Drag a panel by its **tab**. While you drag, a translucent block shows where it will go:

| Drop on… | Result |
| --- | --- |
| another tab or a tab bar | the panel joins that group as a tab |
| the middle of a panel | joins that group as a tab |
| the outer part of a panel (left, right, top, bottom) | splits that panel in two on that side |
| the edge band of the window | takes that whole side: a full-height column or a full-width row |

## Resize {#resize}

Drag the border between two panels. The border moves the panel before it and **pushes** the panels after it,
starting from the last one, instead of squeezing only its neighbour. With the keyboard, focus a border and use the
arrow keys. Double-click a border to make its two panels equal.

## Maximise, close and bring back {#maximise}

Double-click a tab to maximise its panel; double-click again to restore. Close a panel with its tab's close button
and bring it back from **View → Panels**.

## Ready-made layouts {#presets}

**View → Layout** (or the command palette):

| Layout | Arrangement |
| --- | --- |
| **Default** | Nodes + Scene \| Preview over Graph + Problems \| Properties |
| **Large graph** | Preview \| Properties + Nodes \| Graph + Problems |
| **Classic** | Nodes \| Graph \| Preview, over Properties + Problems |
| **Big preview** | a large preview with the other panels around it |
| **Side by side** | the graph and the preview in two columns |
| **Four views** | four previews at once |

**Reset to the default layout** puts everything back. Each [workspace](./editor-tour#workspaces) keeps its own layout.

## Your own layouts {#saved}

| Command | What it does |
| --- | --- |
| **Save layout as** | asks a name and stores the current arrangement, with each preview's settings |
| **Import layout** | reads a layout `.json` from your computer, checks it, applies and stores it |
| **Export layout** | downloads the current arrangement as `askrgarden.layout.json` |
| **Rename layout**, **Delete layout** | from the same menu |

Saved layouts are files in `Documents/AskrGarden/layouts/<name>.json`, so you can copy them to another computer. A
file that is not an AskrGarden layout, comes from a newer editor, or names an unknown panel is refused with a
message.
