---
title: Command line
---

# Command line

::: info
This page is generated from the CLI's own parser by `scripts/docs_cli.py`. `askrgarden-cli <command> --help` prints the same text.
:::

The command is `askrgarden-cli` (`askrgarden-cli.exe` on Windows), the command-line program of the [download](../desktop); the installers can put it on the PATH. From a source checkout run `.\askrgarden-cli.cmd` (Windows) or `./askrgarden-cli.sh` (macOS, Linux). Paths may be relative to the current folder.

## Commands {#commands}

| Command | What it does |
| --- | --- |
| [`new`](#new) | write a sample project |
| [`validate`](#validate) | check a project file |
| [`nodes`](#nodes) | list node types (--json: full catalog with schemas) |
| [`build`](#build) | build and print stats |
| [`export`](#export) | build and write files |
| [`engine-package`](#engine-package) | install the Unity / Godot / Unreal support package into a project or folder, or save it as a zip |
| [`import`](#import) | inspect a mesh, a PBRGenerator manifest or a texture pack (.pbrpack, .zip), or convert a SpeedTree file (.spm, .stt) |
| [`spm-patch`](#spm-patch) | write an imported project's edits back into its .spm file |
| [`pack-textures`](#pack-textures) | write a .pbrpack from a PBRGenerator manifest and the maps it lists |
| [`pbrgen`](#pbrgen) | show where PBrokkR is found (installed program or source folder) and its version (exit 1: not found) |
| [`make-textures`](#make-textures) | make a PBR texture set from an image with PBrokkR |
| [`pack`](#pack) | zip a project and its files into .treegenz |
| [`unpack`](#unpack) | unzip a .treegenz into a folder |
| [`serve`](#serve) | run the local editor |
| [`mcp`](#mcp) | run the MCP server on stdio (for AI agents; see knowledge/product/mcp-server.md) |
| [`manifest`](#manifest) | print this app's manifest: name, version and features (Forge app contract) |
| [`call`](#call) | run one feature (an MCP tool) with JSON arguments and print its JSON result (Forge app contract) |

## Global options {#global}

| Argument | Default | Choices | What it does |
| --- | --- | --- | --- |
| `--version` | — | — | show program's version number and exit |

## `new` {#new}

Write a sample project.

**Usage**

```text
askrgarden-cli new [-h] [--preset {acacia_umbrella,araucaria,bald_cypress,bamboo_clump,banana_plant,baobab,beech,birch,broadleaf,bush,cedar_of_lebanon,cherry_blossom,coconut_palm,colonized,cone_topiary,conifer,date_palm_small,dead_snag,dragon_tree,embauba,english_oak,eucalyptus,fern,forked_oak,giant_sequoia,grass_tuft,italian_cypress,italian_stone_pine,jabuticaba,jacaranda,joshua_tree,larch,lombardy_poplar,mango,mangrove,maple_autumn,norway_spruce,olive,round_boxwood_ball,royal_palm,rubber_tree_kapok,scots_pine,silver_birch,spiral_or_cloud_topiary,square_hedge_block,strangler_fig,weeping_willow,wild_bush,yellow_ipe}] [--name NAME] [--seed SEED] [--force] path
```

| Argument | Default | Choices | What it does |
| --- | --- | --- | --- |
| `path` (required) | — | — | project file to write (`.askrgarden`) |
| `--preset` | `broadleaf` | 49 … |  |
| `--name` | — | — |  |
| `--seed` | — | — |  |
| `--force` | — | — |  |

**Examples**

```sh
askrgarden-cli new out/oak.askrgarden --preset broadleaf --seed 7
askrgarden-cli new out/spruce.askrgarden --preset norway_spruce
```

## `validate` {#validate}

Check a project file.

**Usage**

```text
askrgarden-cli validate [-h] [--json] path
```

| Argument | Default | Choices | What it does |
| --- | --- | --- | --- |
| `path` (required) | — | — | project file to check |
| `--json` | — | — |  |

**Examples**

```sh
askrgarden-cli validate out/oak.askrgarden
askrgarden-cli validate out/oak.askrgarden --json
```

## `nodes` {#nodes}

List node types (--json: full catalog with schemas).

**Usage**

```text
askrgarden-cli nodes [-h] [--json] [--lang {en,pt}] [-v]
```

| Argument | Default | Choices | What it does |
| --- | --- | --- | --- |
| `--json` | — | — |  |
| `--lang` | `en` | `en`, `pt` |  |
| `-v`, `--verbose` | — | — |  |

**Examples**

```sh
askrgarden-cli nodes
askrgarden-cli nodes -v --lang pt
askrgarden-cli nodes --json > catalog.json
```

## `build` {#build}

Build and print stats.

**Usage**

```text
askrgarden-cli build [-h] path
```

| Argument | Default | Choices | What it does |
| --- | --- | --- | --- |
| `path` (required) | — | — | project file to build |

**Examples**

```sh
askrgarden-cli build out/oak.askrgarden
```

## `export` {#export}

Build and write files.

**Usage**

```text
askrgarden-cli export [-h] [-f FORMAT] [--all-formats] [-o OUT] [--spm-write-back] [--impostor] [--impostor-quality {light,standard,high,max}] [--season {none,spring,summer,autumn,winter,all}] [--variants LIST] [--fbx-via {native,blender}] [--no-textures] [--atlas] [--cards N] [--card-px CARD_PX] [--card-back {mirror,render}] [--cards-only] path
```

| Argument | Default | Choices | What it does |
| --- | --- | --- | --- |
| `path` (required) | — | — | project file to export |
| `-f`, `--format` | — | — | glb, gltf, fbx, obj, usda, spm (comma separated) |
| `--all-formats` | — | — |  |
| `-o`, `--out` | — | — | output folder (default out/exports/&lt;name&gt;) |
| `--spm-write-back` | — | — | with -f spm: write the changes back into the original .spm file |
| `--impostor` | — | — | bake the impostor even if tree_output has it off |
| `--impostor-quality` | — | `light`, `standard`, `high`, `max` | bake the impostor this sharp, whatever tree_output says: atlas of 1024, 2048, 4096 or 8192 px |
| `--season` | — | `none`, `spring`, `summer`, `autumn`, `winter`, `all` | build the tree in this season; all = one folder per season |
| `--variants` `LIST` | — | — | export several trees in size classes, e.g. sapling:1,young:2,mature:3,dead:1 (a number alone = that many mature ones), with their weights in &lt;name&gt;_variants.json |
| `--fbx-via` | `native` | `native`, `blender` |  |
| `--no-textures` | — | — | write no texture files; materials keep their factors only (the impostor is left out) |
| `--atlas` | — | — | merge all materials into one material with one texture set (one mesh per LOD, UVs remapped) |
| `--cards` `N` | — | `1`, `2`, `3`, `4` | also write vegetation cards: N crossed textured planes (1 = billboard), &lt;name&gt;_Card.&lt;ext&gt; + &lt;name&gt;_Card_BaseColor.png / _Normal.png |
| `--card-px` | `512` | — | long side of one card frame in pixels, 128-2048 |
| `--card-back` | `mirror` | `mirror`, `render` | back of each card plane: mirror the front frame (default) or render its own frame (the plant seen from the other side; 2N frames, single-sided material) |
| `--cards-only` | — | — | write only the card files and the manifest |

**Examples**

```sh
askrgarden-cli export out/oak.askrgarden -f glb,fbx -o out/oak
askrgarden-cli export out/oak.askrgarden --all-formats --impostor
askrgarden-cli export out/oak.askrgarden --atlas
askrgarden-cli export out/grass.askrgarden -f glb --cards 2 --card-px 512 --cards-only
askrgarden-cli export out/tree.askrgarden -f spm -o out/tree
askrgarden-cli export out/tree.askrgarden -f spm --spm-write-back
```

## `engine-package` {#engine-package}

Install the Unity / Godot / Unreal support package into a project or folder, or save it as a zip.

**Usage**

```text
askrgarden-cli engine-package [-h] [--zip] [--list] [{unity,godot,unreal}] [dest]
```

| Argument | Default | Choices | What it does |
| --- | --- | --- | --- |
| `engine` (required) | — | `unity`, `godot`, `unreal` | which engine |
| `dest` (required) | — | — | engine project folder (the package goes where the engine looks for it), any other folder, or with --zip the folder for the zip |
| `--zip` | — | — | write AskrGarden-&lt;Engine&gt;-&lt;version&gt;.zip instead of copying |
| `--list` | — | — | list the engines and whether each is present in this build |

**Examples**

```sh
askrgarden-cli engine-package --list
askrgarden-cli engine-package unity D:/Projects/MyGame
askrgarden-cli engine-package godot out/packages --zip
```

## `import` {#import}

Inspect a mesh, a PBRGenerator manifest or a texture pack (.pbrpack, .zip), or convert a SpeedTree file (.spm, .stt).

**Usage**

```text
askrgarden-cli import [-h] [--project PROJECT] [--extract DIR] [-o OUT] [--scale SCALE] path
```

| Argument | Default | Choices | What it does |
| --- | --- | --- | --- |
| `path` (required) | — | — | a mesh (GLB, glTF, OBJ, FBX), a `<prefix>_manifest.json`, a texture pack or a SpeedTree `.spm`/`.stt` file |
| `--project` | — | — | project file the manifest paths are relative to |
| `--extract` `DIR` | — | — | texture pack: unpack into DIR/&lt;pack name&gt; and print the pbr_material params, instead of only describing it |
| `-o`, `--out` | — | — | SpeedTree .spm/.stt: write the converted .askrgarden project to this path (referenced textures and meshes are copied into &lt;name&gt;_textures/ and &lt;name&gt;_meshes/ beside it) |
| `--scale` | — | — | SpeedTree only: unit scale to meters (default 0.3048) |

**Examples**

```sh
askrgarden-cli import some_mesh.fbx
askrgarden-cli import bark_manifest.json
askrgarden-cli import bark.pbrpack --extract textures
askrgarden-cli import tree.spm -o out/tree.askrgarden
```

## `spm-patch` {#spm-patch}

Write an imported project's edits back into its .spm file.

**Usage**

```text
askrgarden-cli spm-patch [-h] [-o OUT] [--in-place] original project
```

| Argument | Default | Choices | What it does |
| --- | --- | --- | --- |
| `original` (required) | — | — | .spm file the project was converted from |
| `project` (required) | — | — | AskrGarden project (.askrgarden) converted from that file |
| `-o`, `--out` | — | — | output .spm (default &lt;project folder&gt;/&lt;project name&gt;_edited.spm) |
| `--in-place` | — | — | overwrite ORIGINAL.spm instead of writing a copy |

**Examples**

```sh
askrgarden-cli spm-patch tree.spm out/tree.askrgarden -o out/tree_edited.spm
askrgarden-cli spm-patch tree.spm out/tree.askrgarden --in-place
```

## `pack-textures` {#pack-textures}

Write a .pbrpack from a PBRGenerator manifest and the maps it lists.

**Usage**

```text
askrgarden-cli pack-textures [-h] [-o OUT] [--kind {bark,leaf,ground,generic}] [--name NAME] [--tile-size TILE_SIZE] [--alpha-mode {opaque,mask}] [--alpha-cutoff ALPHA_CUTOFF] [--double-sided {yes,no}] manifest
```

| Argument | Default | Choices | What it does |
| --- | --- | --- | --- |
| `manifest` (required) | — | — | &lt;prefix&gt;_manifest.json (the maps sit beside it) |
| `-o`, `--out` | — | — | output file (default: &lt;prefix&gt;.pbrpack beside the manifest) |
| `--kind` | `generic` | `bark`, `leaf`, `ground`, `generic` |  |
| `--name` | — | — | pack and material name (default: the manifest's output prefix) |
| `--tile-size` | — | — | physical size of one tile in meters |
| `--alpha-mode` | — | `opaque`, `mask` |  |
| `--alpha-cutoff` | — | — |  |
| `--double-sided` | — | `yes`, `no` |  |

**Examples**

```sh
askrgarden-cli pack-textures bark_manifest.json --kind bark --tile-size 0.8
```

## `pbrgen` {#pbrgen}

Show where PBrokkR is found (installed program or source folder) and its version (exit 1: not found).

**Usage**

```text
askrgarden-cli pbrgen [-h] [--pbrgen DIR]
```

| Argument | Default | Choices | What it does |
| --- | --- | --- | --- |
| `--pbrgen` `DIR` | — | — | PBrokkR program folder or source folder (default: $TREEGEN_PBRGEN, else the installed PBrokkR or ../PBRGenerator) |

**Examples**

```sh
askrgarden-cli pbrgen
askrgarden-cli pbrgen --pbrgen D:/tools/PBRGenerator
```

## `make-textures` {#make-textures}

Make a PBR texture set from an image with PBrokkR.

**Usage**

```text
askrgarden-cli make-textures [-h] [--kind {bark,leaf,ground,generic}] [--name NAME] [--project PROJECT] [-o OUT] [--input-kind {photo,height,normal}] [--preset PRESET] [--size SIZE] [--tile-size TILE_SIZE] [--seam-mode SEAM_MODE] [--normal-strength NORMAL_STRENGTH] [--timeout TIMEOUT] [--pbrgen DIR] image
```

| Argument | Default | Choices | What it does |
| --- | --- | --- | --- |
| `image` (required) | — | — | photo (or height / normal map) |
| `--kind` | `generic` | `bark`, `leaf`, `ground`, `generic` | what the set is for (material defaults) |
| `--name` | — | — | material and folder name (default: the image name) |
| `--project` | — | — | project file: the set goes to &lt;its folder&gt;/textures/&lt;name&gt;/ (default: ./textures) |
| `-o`, `--out` | — | — | textures folder (the set goes to OUT/&lt;name&gt;/); overrides --project's folder |
| `--input-kind` | `photo` | `photo`, `height`, `normal` |  |
| `--preset` | — | — | a PBrokkR preset name |
| `--size` | — | — | work at this square size in pixels |
| `--tile-size` | — | — | physical size of one tile in meters |
| `--seam-mode` | — | — | how the photo is made to tile (default: periodic for bark and ground) |
| `--normal-strength` | — | — |  |
| `--timeout` | `300.0` | — | seconds before the run is stopped |
| `--pbrgen` `DIR` | — | — | PBrokkR program folder or source folder (default: $TREEGEN_PBRGEN, else the installed PBrokkR or ../PBRGenerator) |

**Examples**

```sh
askrgarden-cli make-textures photos/oak_bark.jpg --kind bark --project out/oak.askrgarden
```

## `pack` {#pack}

Zip a project and its files into .treegenz.

**Usage**

```text
askrgarden-cli pack [-h] [-o OUT] path
```

| Argument | Default | Choices | What it does |
| --- | --- | --- | --- |
| `path` (required) | — | — | project file to bundle |
| `-o`, `--out` | — | — |  |

**Examples**

```sh
askrgarden-cli pack out/oak.askrgarden
```

## `unpack` {#unpack}

Unzip a .treegenz into a folder.

**Usage**

```text
askrgarden-cli unpack [-h] [-o OUT] path
```

| Argument | Default | Choices | What it does |
| --- | --- | --- | --- |
| `path` (required) | — | — | the `.treegenz` bundle |
| `-o`, `--out` | — | — |  |

**Examples**

```sh
askrgarden-cli unpack oak.treegenz -o shared/oak
```

## `serve` {#serve}

Run the local editor.

**Usage**

```text
askrgarden-cli serve [-h] [--host HOST] [--port PORT] [--root ROOT] [--library LIBRARY] [--open] [--app] [--exit-when-closed]
```

| Argument | Default | Choices | What it does |
| --- | --- | --- | --- |
| `--host` | `127.0.0.1` | — |  |
| `--port` | `8770` | — |  |
| `--root` | — | — | app folder (examples, bundled textures; default: the folder AskrGarden runs from) |
| `--library` | — | — | folder for saved trees and exports (default: the saved setting, else Documents/AskrGarden) |
| `--open` | — | — | open the browser |
| `--app` | — | — | open the editor in an app window (Edge or Chrome --app); falls back to the browser |
| `--exit-when-closed` | — | — | stop the server once the editor page is closed (what the askrgarden program does) |

**Examples**

```sh
askrgarden-cli serve --open
askrgarden-cli serve --app --library D:/Trees
```

## `mcp` {#mcp}

Run the MCP server on stdio (for AI agents; see knowledge/product/mcp-server.md).

**Usage**

```text
askrgarden-cli mcp [-h] [--root ROOT] [--library LIBRARY] [--allow DIR]
```

| Argument | Default | Choices | What it does |
| --- | --- | --- | --- |
| `--root` | `.` | — | workspace folder: relative paths start here (default: the current one) |
| `--library` | — | — | user library folder (default: the saved setting, else Documents/AskrGarden) |
| `--allow` `DIR` | — | — | one more folder tools may read and write (repeatable) (repeatable) |

**Examples**

```sh
askrgarden-cli mcp --root D:/Projects/MyGame --allow D:/Shared/Textures
```

## `manifest` {#manifest}

Print this app's manifest: name, version and features (Forge app contract).

**Usage**

```text
askrgarden-cli manifest [-h]
```

| Argument | Default | Choices | What it does |
| --- | --- | --- | --- |

## `call` {#call}

Run one feature (an MCP tool) with JSON arguments and print its JSON result (Forge app contract).

**Usage**

```text
askrgarden-cli call [-h] [--args JSON] [--root ROOT] [--library LIBRARY] name
```

| Argument | Default | Choices | What it does |
| --- | --- | --- | --- |
| `name` (required) | — | — | feature name, as `manifest` lists them (for example pbrgen_status) |
| `--args` `JSON` | `{}` | — | arguments as a JSON object, or @file.json |
| `--root` | `.` | — | folder relative paths start at (default: the current one) |
| `--library` | — | — | user library folder (default: the saved setting, else Documents/AskrGarden) |
