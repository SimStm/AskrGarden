# Saving and files

Your trees live in one library folder, apart from the program. This page shows what goes where, how to save, open and share a tree.

## TL;DR

1. Press `Ctrl+S`. The first time, give the tree a **Name**, a **Kind** and a **Category**.
2. Find it in `Documents/AskrGarden/trees/<category>/<name>.askrgarden`.
3. Open it again with `Ctrl+O`, or any other file with `Ctrl+Shift+O`.
4. Change the library folder in **Preferences → Files → Default folder for trees**.
5. To send a tree with its textures, run `askrgarden-cli pack`.

## Two folders, never mixed {#two-folders}

| Folder | What is in it | Who writes there |
| --- | --- | --- |
| **App folder** (where AskrGarden runs; `serve --root`) | the Examples (`samples/`), bundled textures, caches | nobody: Examples are read-only |
| **Library** (default `Documents/AskrGarden`) | your trees, textures, exports, layouts | you |

Change the library in **Preferences → Files → Default folder for trees**, or for one run with `askrgarden-cli serve --library <folder>`.

## Inside the library {#library-layout}

```text
AskrGarden/
  trees/<category>/<name>.askrgarden     bushes/<category>/…     grass/<category>/…
  textures/        shared texture sets and imported packs
  exports/<name>/  exports (the default destination)
  layouts/         saved window layouts
  .cache/          caches (impostor bakes)
  .trash/          deleted trees
```

Folders are created when the first save or export needs them.

## The Save tree dialog {#save-dialog}

The first **Save** of a new tree (or of an Example, or **Save as**) asks:

![The Save tree dialog](/images/editor/save-dialog.png)

| Field | Meaning |
| --- | --- |
| **Name** | the file name, without `.askrgarden` |
| **Kind** | tree, bush or grass; guessed from the species and the name, change it if needed |
| **Category** | pick an existing folder or type a new one (it becomes a folder, as in `trees/tropical/`) |

The dialog shows the resulting path and asks before replacing a file. **Other folder…** opens a file dialog to save anywhere on your computer. After that, `Ctrl+S` writes straight to the same file.

About a second after each save, AskrGarden adds a small picture of the tree to the project file itself. The gallery shows it, and it goes along when you copy or send the file.

## Textures when you save somewhere else {#textures-move}

A project stores **relative paths** to its textures. When you save into another folder, AskrGarden keeps the paths that still resolve and **copies** the others into `<new folder>/textures` (or `/meshes`), rewriting the paths. The editor tells you how many files were copied. Rename, move and duplicate in the gallery do the same.

## Open {#open}

- `Ctrl+O`: the gallery ([Gallery and species library](./library)).
- `Ctrl+Shift+O` or **Open from the computer**: any `.askrgarden`. A tree opened this way saves back to its own file.
- Files made before version 1.6 end in `.treegen.json`. They open and save as before; **Save as** gives the new extension.
- **File → Open recent**.
- On Windows, with the installer: double-click the file in Explorer, which also shows the picture of the tree.
- `?project=<path>` in the editor's address opens a project directly.

![Open / New: the Examples folder](/images/editor/gallery.png)

Leaving with unsaved changes asks first (switch it off in Preferences). **Autosave** saves after each change, for a project that already has a file.

## Share a tree: `.treegenz` {#bundle}

A project references its textures; to send it to someone, bundle it:

```powershell
.\askrgarden-cli.cmd pack my.askrgarden                 # writes my.treegenz: the project + every file it uses
.\askrgarden-cli.cmd unpack my.treegenz -o shared\my      # back to a folder
```

Files from outside the project's folder go under `external/<n>/` inside the bundle, and the document is rewritten to point there. Unpacking refuses unsafe paths. The project file itself is described in [Project file format](../reference/file-format).

## Troubleshooting

| What you see | Why | Fix |
| --- | --- | --- |
| **Save** asks for a place again | The tree came from **Examples**, which are read-only | Choose where to keep your own copy |
| The textures are missing on another computer | Only the `.askrgarden` file was sent; it holds paths, not pictures | Send a `.treegenz` made with [`pack`](#bundle) |
| Autosave does nothing | The project has no file yet | Save it once with `Ctrl+S` |
| An old project ends in `.treegen.json` | It was made before version 1.6 | Use it as it is, or **Save as** for the new extension |

## Related

- [Gallery and species library](library.md)
- [Project file format](../reference/file-format.md)
- [Formats compared](../export/index.md)
