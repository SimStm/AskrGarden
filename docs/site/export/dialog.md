# The export dialog

`Ctrl+E` (or **Export** in the title bar) opens the export dialog. Every choice in it has a command-line twin, and
**Copy CLI** copies the same export as a command. An export from the editor writes exactly the same bytes as the
command line.

## Formats {#formats}

Cards for **GLB** (one file, all LODs), **glTF** (JSON + .bin + textures), **FBX** (Unity / Unreal), **OBJ** (one
per LOD, no wind) and **USD** (USD as text). Pick one or several. See [Formats compared](./).

![The export dialog: formats, destination, textures, impostor and vegetation cards](/images/editor/export-dialog.png)

## Textures {#textures}

| Choice | Result | CLI |
| --- | --- | --- |
| **Include textures** on | the images go with the model | (default) |
| **Include textures** off | mesh only; materials keep their colours, no images, and no impostor | `--no-textures` |

With textures on, two more choices appear.

**Texture files**

| Choice | Result | CLI |
| --- | --- | --- |
| **Separate** | one set of maps per material (bark, leaves) | (default) |
| **Single atlas** | every material in one set of maps, with the UVs already remapped: one material, one draw call | `--atlas` |

**Vegetation cards (grass, foliage, detail)**

| Choice | Result | CLI |
| --- | --- | --- |
| **None** | no cards | (default) |
| **One plane** | a detail texture or a billboard | `--cards 1` |
| **Two planes in an X** | the classic crossed card | `--cards 2` |
| **Three** / **Four planes in a star** | rounder from every side | `--cards 3`, `--cards 4` |
| **Size of each frame** | long side of one frame, 128 to 2048 px | `--card-px 512` |
| **Cards only** | only the card files and the manifest | `--cards-only` |
| **Own back side** | renders the back of each plane as its own picture instead of mirroring the front | `--card-back render` |

Both are explained in [Single atlas and vegetation cards](./atlas-and-cards).

## Impostor {#impostor}

**Include impostor** bakes the impostor (a few seconds with the graphics card, 10 to 25 s without) and exports it as the last LOD. It starts on when the Tree output
node has **Export the impostor** on, or when it was on in your last export. CLI: `--impostor`. See
[Impostors](../building/impostors#when).

## Destination {#destination}

| Choice | Result |
| --- | --- |
| **Download** | your browser downloads the result. **Plain file when single**: one file downloads as it is, several become one `.zip`; **Always .zip** zips everything, manifest included |
| **Write to a folder** | default `Documents/AskrGarden/exports/<name>/`; **Choose…** picks another folder; **Open folder** shows it after the export |

Zips are deterministic: the same export gives the same zip bytes. The dialog remembers your last choices.

## The same export from the command line {#cli}

```powershell
.\askrgarden-cli.cmd export my.askrgarden -f glb,fbx -o out\my                 # two formats, separate textures
.\askrgarden-cli.cmd export my.askrgarden -f glb --atlas --impostor            # one atlas, plus the impostor
.\askrgarden-cli.cmd export grass.askrgarden -f glb --cards 2 --cards-only     # crossed cards only
```

All options: [`export`](../reference/cli#export).
