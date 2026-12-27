# Bring in a SpeedTree file

A `.spm` project or a `.stt` template becomes an AskrGarden tree that you can edit and export like any other.

## TL;DR

1. Choose **File > Import…**, then **SpeedTree Modeler**, and pick the `.spm` or `.stt` file.
2. Read the notice: it says what was converted and what was skipped.
3. Change **Branches** and **Leaves** like in any other tree.
4. Export with `Ctrl+E`.

## 1. Import {#import}

**File > Import…**, then **SpeedTree Modeler**, and pick the file. The original is never changed: the tree and copies of its textures go to `Imported/<name>/` in your library.

On the command line:

```sh
askrgarden-cli import tree.spm -o out/tree.askrgarden
```

## 2. Read the notice {#notice}

It says how many generators were converted and how many were skipped. Without `-o`, the same command prints the full report and writes nothing.

What comes along: the places of trunk, branches, leaves and fronds, materials and textures, seasons, wind, LODs and collision capsules. What does not: zones, vines, stitches and growth timelines.

## 3. Edit {#edit}

Click **Branches** or **Leaves** and change size, thickness or bend: they apply on top of the saved places. To let the node place its parts by its own rules, change **Placement**.

For one branch only, use the **Branch** tool ([Edit single branches](../building/hand-editing)).

## 4. Light {#light}

The preview uses the sun and sky of the file. To compare with your other trees, turn off **Light of the imported file** in the **Light** menu.

## 5. Export {#export}

Press `Ctrl+E` and choose the format of your engine ([Formats compared](../export/)).

## Troubleshooting

| What you see | Why | Fix |
| --- | --- | --- |
| Zones, vines or stitches are missing | They are not converted | Rebuild them with nodes, or leave them out |
| A new **Count** does nothing | The node uses the saved places of the file | Change **Placement** to one of its own rules |
| The light differs from your other trees | The preview uses the sun of the file | Turn off **Light of the imported file** |

## Related

- [Edit single branches](../building/hand-editing.md)
- [Formats compared](../export/index.md)
- [Limitations and roadmap](../limitations.md)
