# Texture packs and PBrokkR

**PBrokkR** (formerly PBRGenerator, command `pbrgen`) is a separate tool that makes tileable PBR texture sets from a photo, a height map or a normal map. AskrGarden reads what it writes in three ways, listed below.

## TL;DR

1. Select a **PBR material** node.
2. Click **Import texture pack…** and pick a `.pbrpack`, or drop it on the node.
3. With a loose set, choose its `<prefix>_manifest.json` in **PBRGenerator manifest**.
4. With a photo only, click **Make with PBrokkR…** and press **Make**.
5. **Undo** reverts the whole import in one step.

## Three ways to bring a set in {#routes}

| Route | You give AskrGarden | Fills |
| --- | --- | --- |
| Manifest | the folder's `<prefix>_manifest.json` | every slot, colour space, channel, normal convention, tile size |
| Texture pack | one `.pbrpack` file (or a `.zip` of a set) | the same, plus material settings (alpha, two-sided, atlas…) |
| Make textures | a photo; AskrGarden runs PBrokkR for you | the same as a pack |

## A manifest {#manifest}

Set the material's **PBRGenerator manifest** field to `<prefix>_manifest.json` (or drop the manifest on the node). For each map the manifest lists the file, its channels, bit depth, colour space and normal convention, and AskrGarden takes them from there, never guessing.

- The first matching row per slot wins, so a loose `roughness` map beats a packed channel of the same set.
- Maps a tree material has no slot for (`curvature`, `cavity`) are skipped quietly; an unknown map gives a warning.
- A slot you set by hand on the node always wins over the manifest.
- Engine-profile sets of PBrokkR (`unity_urp`, `unity_hdrp`, `unreal`, `godot`) work too: packed channels are mapped through the manifest. For bark, the `standalone` profile is the simplest: loose maps, and AskrGarden packs them for each export target.

## A texture pack: `.pbrpack` {#pbrpack}

One file instead of a folder: a zip holding the manifest, every map it lists and a small `pbrpack.json` with the material settings a manifest does not carry.

```json
{
  "format": "pbrpack",
  "pack_version": 1,
  "name": "bark_ropes",
  "kind": "bark",
  "manifest": "bark_ropes_manifest.json",
  "material": { "tile_size_m": 0.8, "alpha_mode": "opaque", "double_sided": false }
}
```

`kind` is `bark`, `leaf`, `ground` or `generic` and only chooses defaults: bark and ground are opaque and one-sided; leaf is `mask`, cutoff 0.5, two-sided. The `material` keys are the PBR material's own fields: `tile_size_m`, `alpha_mode`, `alpha_cutoff`, `double_sided`, `atlas`, `normal_scale`, `translucency_factor`.

### Import a pack in the editor {#import}

On a PBR material, under the manifest field, click **Import texture pack…** and pick a `.pbrpack` or a `.zip` — or drop the pack on the material node in the graph. The maps are unpacked into `<project folder>/textures/<pack name>/`, and the manifest and settings are applied as **one** undoable edit. A message lists what was set.

### From the command line {#cli}

```powershell
.\askrgarden-cli.cmd import bark.pbrpack                              # describe it, write nothing
.\askrgarden-cli.cmd import bark.pbrpack --extract textures           # unpack into textures\<pack name>\
.\askrgarden-cli.cmd pack-textures bark_manifest.json --kind bark --tile-size 0.8   # make a pack from a set
```

### What a pack may not contain {#safety}

Readers refuse packs with absolute or `..` paths, sub-folders, links, files that are not `.png` or `.json`, a PNG without the PNG signature, more than 64 files, a file over 64 MiB or more than 256 MiB in total, two manifests, or a version newer than the reader. Notes such as `*_IMPORT_NOTES.md` and OS clutter are skipped. The same set always gives the same bytes.

## Make textures with PBrokkR {#make-textures}

AskrGarden can run PBrokkR for you: it starts PBrokkR's own program as a separate process, takes the pack it writes and imports it as above. It works with the **installed PBrokkR** (the program you downloaded) and with PBrokkR's **source folder**; you do not need both.

The simplest way:

1. Install PBrokkR 1.1.1 or later.
2. Open it once (or run `pbrokkr-cli --version`). PBrokkR then leaves a note saying where it is (`%APPDATA%\SIMSDEV Forge\apps\pbrokkr.json` on Windows).
3. In AskrGarden, **Make with PBrokkR…** finds it by itself.

PBrokkR is found, first hit wins, in:

| Order | Where | Example |
| --- | --- | --- |
| 1 | the folder saved in **Preferences > Forge apps** | `C:\Users\you\AppData\Local\Programs\PBrokkR` |
| 2 | the `TREEGEN_PBRGEN` environment variable | the same kinds of folder as above |
| 3 | the note every PBrokkR run leaves (Forge apps registry) | `%APPDATA%\SIMSDEV Forge\apps\pbrokkr.json` |
| 4 | `pbrokkr-cli` on the PATH | ticked by default in PBrokkR's installer |
| 5 | the usual install folders | `%LOCALAPPDATA%\Programs\PBrokkR`, `%ProgramFiles%\PBrokkR`, `/Applications/PBrokkR.app` |
| 6 | a folder beside AskrGarden's source folder | `../PBRGenerator`, `../PBrokkR`, `../pbr-generator` |

For 1 and 2, any of these is accepted:

- the **program folder**, the one with `pbrokkr.exe` and `pbrokkr-cli.exe` (on macOS, `PBrokkR.app`);
- `pbrokkr-cli.exe` itself;
- the **source folder** (the `PBRGenerator` checkout with the `pbrgen` package and its `.venv`), or one of its `pbrgen.cmd` / `pbrgen.sh` launchers.

A wrong saved folder is reported as an error; AskrGarden never silently uses another PBrokkR instead.

```powershell
.\askrgarden-cli.cmd pbrgen                                            # where PBrokkR was found, and its version
.\askrgarden-cli.cmd make-textures photos\oak_bark.jpg --kind bark --project my.askrgarden
```

The new set goes to `<project folder>/textures/<name>/`. See [`make-textures`](../reference/cli#make-textures) for every option.

### In the editor {#make-textures-editor}

Select a **PBR material** node. Under its manifest field, next to **Import texture pack…**, click **Make with PBrokkR…**. In the dialog:

![The Make textures with PBrokkR dialog](/images/editor/pbrokkr-dialog.png)

1. Choose an image from your computer. It is copied to `<project folder>/textures/source/` when you press **Make**.
2. Say what the image is: a **photo**, a **height** map or a **normal** map.
3. Pick the texture kind (bark, leaf, ground or generic), the set name and, if you want, a PBrokkR preset.
4. Adjust the options PBrokkR offers: size, seam mode, tile size in metres and normal strength. Their choices and help come from PBrokkR itself. For a bark or ground photo the seam mode starts on *periodic*, so the set tiles.

While PBrokkR works, the dialog shows the time spent and the last lines it printed. When it finishes, the manifest and the material's textures are set in one step that **Undo** reverts, like an imported pack. If it fails, the message and the log stay in the dialog.

When PBrokkR is not found, the dialog says why and lets you pick its folder (the program folder or the source folder) or **Detect by itself**. The same location is in **Preferences > Forge apps**.

Limits: the input is an image, not a text description; one run at a time; no cancel button (the dialog stays open while it runs); a run stops after 300 seconds.

## Troubleshooting

| What you see | Why | Fix |
| --- | --- | --- |
| PBrokkR is not found | It was never opened, or it is in another folder | Open PBrokkR once, or pick its folder in **Preferences > Forge apps** |
| A saved folder gives an error | PBrokkR is no longer there | Pick the folder again or click **Detect by itself** |
| A pack is refused | It breaks a [safety rule](#safety): paths, file types or size | Make the pack again with PBrokkR or `pack-textures` |
| Making the textures stops | A run ends after 300 seconds | Choose a smaller size, or make the set in PBrokkR and import it |

## Related

- [Materials and textures](materials.md)
- [PBR material](../nodes/pbr-material.md)
- [Command line](../reference/cli.md)
