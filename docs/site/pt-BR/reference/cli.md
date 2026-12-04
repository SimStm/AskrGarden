---
title: Linha de comando
---

# Linha de comando

::: info
Esta página é gerada a partir do próprio parser da linha de comando por `scripts/docs_cli.py`. `askrgarden-cli <comando> --help` mostra o mesmo texto, em inglês.
:::

O comando é o `askrgarden-cli` (`askrgarden-cli.exe` no Windows), o programa de linha de comando do [download](../desktop); os instaladores podem colocá-lo no PATH. A partir do código-fonte rode `.\askrgarden-cli.cmd` (Windows) ou `./askrgarden-cli.sh` (macOS, Linux). Os caminhos podem ser relativos à pasta atual.

## Comandos {#commands}

| Comando | O que faz |
| --- | --- |
| [`new`](#new) | grava um projeto a partir de um preset |
| [`validate`](#validate) | confere um arquivo de projeto |
| [`nodes`](#nodes) | lista os tipos de node (--json: catálogo completo com schemas) |
| [`build`](#build) | gera a árvore e mostra os números |
| [`export`](#export) | gera a árvore e grava os arquivos |
| [`engine-package`](#engine-package) | instala o pacote de suporte de Unity / Godot / Unreal num projeto ou pasta, ou salva como zip |
| [`import`](#import) | mostra o que há numa malha, num manifesto do PBRGenerator ou num pacote de texturas (.pbrpack, .zip) |
| [`pack-textures`](#pack-textures) | grava um .pbrpack a partir de um manifesto do PBRGenerator e dos mapas que ele lista |
| [`pbrgen`](#pbrgen) | mostra onde o PBRGenerator (PBrokkR) foi encontrado e a sua versão (saída 1: não encontrado) |
| [`make-textures`](#make-textures) | cria um conjunto de texturas PBR a partir de uma imagem com o PBRGenerator |
| [`pack`](#pack) | compacta um projeto e os seus arquivos num .treegenz |
| [`unpack`](#unpack) | descompacta um .treegenz numa pasta |
| [`serve`](#serve) | abre o editor local |
| [`mcp`](#mcp) | roda o servidor MCP pelo stdio (para agentes de IA) |

## Opções gerais {#global}

| Argumento | Padrão | Opções | O que faz |
| --- | --- | --- | --- |
| `--version` | — | — | mostra a versão do programa e sai |

## `new` {#new}

Grava um projeto a partir de um preset.

**Uso**

```text
askrgarden-cli new [-h] [--preset {acacia_umbrella,araucaria,bald_cypress,bamboo_clump,banana_plant,baobab,beech,birch,broadleaf,bush,cedar_of_lebanon,cherry_blossom,coconut_palm,colonized,cone_topiary,conifer,date_palm_small,dead_snag,dragon_tree,embauba,english_oak,eucalyptus,giant_sequoia,italian_cypress,italian_stone_pine,jabuticaba,jacaranda,joshua_tree,larch,lombardy_poplar,mango,mangrove,maple_autumn,norway_spruce,olive,round_boxwood_ball,royal_palm,rubber_tree_kapok,scots_pine,silver_birch,spiral_or_cloud_topiary,square_hedge_block,strangler_fig,weeping_willow,wild_bush,yellow_ipe}] [--name NAME] [--seed SEED] [--force] path
```

| Argumento | Padrão | Opções | O que faz |
| --- | --- | --- | --- |
| `path` (obrigatório) | — | — | arquivo de projeto a gravar (`.treegen.json`) |
| `--preset` | `broadleaf` | 46 … |  |
| `--name` | — | — |  |
| `--seed` | — | — |  |
| `--force` | — | — |  |

**Exemplos**

```sh
askrgarden-cli new out/oak.treegen.json --preset broadleaf --seed 7
askrgarden-cli new out/spruce.treegen.json --preset norway_spruce
```

## `validate` {#validate}

Confere um arquivo de projeto.

**Uso**

```text
askrgarden-cli validate [-h] [--json] path
```

| Argumento | Padrão | Opções | O que faz |
| --- | --- | --- | --- |
| `path` (obrigatório) | — | — | arquivo de projeto a conferir |
| `--json` | — | — |  |

**Exemplos**

```sh
askrgarden-cli validate out/oak.treegen.json
askrgarden-cli validate out/oak.treegen.json --json
```

## `nodes` {#nodes}

Lista os tipos de node (--json: catálogo completo com schemas).

**Uso**

```text
askrgarden-cli nodes [-h] [--json] [--lang {en,pt}] [-v]
```

| Argumento | Padrão | Opções | O que faz |
| --- | --- | --- | --- |
| `--json` | — | — |  |
| `--lang` | `en` | `en`, `pt` |  |
| `-v`, `--verbose` | — | — |  |

**Exemplos**

```sh
askrgarden-cli nodes
askrgarden-cli nodes -v --lang pt
askrgarden-cli nodes --json > catalog.json
```

## `build` {#build}

Gera a árvore e mostra os números.

**Uso**

```text
askrgarden-cli build [-h] path
```

| Argumento | Padrão | Opções | O que faz |
| --- | --- | --- | --- |
| `path` (obrigatório) | — | — | arquivo de projeto a gerar |

**Exemplos**

```sh
askrgarden-cli build out/oak.treegen.json
```

## `export` {#export}

Gera a árvore e grava os arquivos.

**Uso**

```text
askrgarden-cli export [-h] [-f FORMAT] [--all-formats] [-o OUT] [--impostor] [--fbx-via {native,blender}] [--no-textures] [--atlas] [--cards N] [--card-px CARD_PX] [--card-back {mirror,render}] [--cards-only] path
```

| Argumento | Padrão | Opções | O que faz |
| --- | --- | --- | --- |
| `path` (obrigatório) | — | — | arquivo de projeto a exportar |
| `-f`, `--format` | — | — | glb, gltf, fbx, obj, usda (separados por vírgula) |
| `--all-formats` | — | — |  |
| `-o`, `--out` | — | — | pasta de saída (padrão out/exports/&lt;nome&gt;) |
| `--impostor` | — | — | gera o impostor mesmo que o tree_output esteja com ele desligado |
| `--fbx-via` | `native` | `native`, `blender` |  |
| `--no-textures` | — | — | não grava texturas; os materiais ficam só com os fatores (o impostor fica de fora) |
| `--atlas` | — | — | junta todos os materiais num só material com um conjunto de texturas (uma malha por LOD, UVs refeitas) |
| `--cards` `N` | — | `1`, `2`, `3`, `4` | grava também cartões de vegetação: N planos cruzados com textura (1 = billboard), &lt;nome&gt;_Card.&lt;ext&gt; + &lt;nome&gt;_Card_BaseColor.png / _Normal.png |
| `--card-px` | `512` | — | lado maior de um quadro do cartão, em pixels, 128-2048 |
| `--card-back` | `mirror` | `mirror`, `render` | verso de cada plano: espelha o quadro da frente (padrão) ou desenha um quadro próprio (a planta vista do outro lado; 2N quadros, material de um lado só) |
| `--cards-only` | — | — | grava só os arquivos dos cartões e o manifesto |

**Exemplos**

```sh
askrgarden-cli export out/oak.treegen.json -f glb,fbx -o out/oak
askrgarden-cli export out/oak.treegen.json --all-formats --impostor
askrgarden-cli export out/oak.treegen.json --atlas
askrgarden-cli export out/grass.treegen.json -f glb --cards 2 --card-px 512 --cards-only
```

## `engine-package` {#engine-package}

Instala o pacote de suporte de Unity / Godot / Unreal num projeto ou pasta, ou salva como zip.

**Uso**

```text
askrgarden-cli engine-package [-h] [--zip] [--list] [{unity,godot,unreal}] [dest]
```

| Argumento | Padrão | Opções | O que faz |
| --- | --- | --- | --- |
| `engine` (obrigatório) | — | `unity`, `godot`, `unreal` | qual engine |
| `dest` (obrigatório) | — | — | pasta do projeto da engine (o pacote vai onde a engine procura), qualquer outra pasta, ou com --zip a pasta do zip |
| `--zip` | — | — | grava AskrGarden-&lt;Engine&gt;-&lt;versão&gt;.zip em vez de copiar |
| `--list` | — | — | lista as engines e se cada uma está presente nesta versão |

**Exemplos**

```sh
askrgarden-cli engine-package --list
askrgarden-cli engine-package unity D:/Projects/MyGame
askrgarden-cli engine-package godot out/packages --zip
```

## `import` {#import}

Mostra o que há numa malha, num manifesto do PBRGenerator ou num pacote de texturas (.pbrpack, .zip).

**Uso**

```text
askrgarden-cli import [-h] [--project PROJECT] [--extract DIR] path
```

| Argumento | Padrão | Opções | O que faz |
| --- | --- | --- | --- |
| `path` (obrigatório) | — | — | uma malha (GLB, glTF, OBJ, FBX), um `<prefixo>_manifest.json` ou um pacote de texturas |
| `--project` | — | — | arquivo de projeto a que os caminhos do manifesto se referem |
| `--extract` `DIR` | — | — | pacote de texturas: descompacta em DIR/&lt;nome do pacote&gt; e mostra os parâmetros do pbr_material, em vez de só descrevê-lo |

**Exemplos**

```sh
askrgarden-cli import some_mesh.fbx
askrgarden-cli import bark_manifest.json
askrgarden-cli import bark.pbrpack --extract textures
```

## `pack-textures` {#pack-textures}

Grava um .pbrpack a partir de um manifesto do PBRGenerator e dos mapas que ele lista.

**Uso**

```text
askrgarden-cli pack-textures [-h] [-o OUT] [--kind {bark,leaf,ground,generic}] [--name NAME] [--tile-size TILE_SIZE] [--alpha-mode {opaque,mask}] [--alpha-cutoff ALPHA_CUTOFF] [--double-sided {yes,no}] manifest
```

| Argumento | Padrão | Opções | O que faz |
| --- | --- | --- | --- |
| `manifest` (obrigatório) | — | — | &lt;prefixo&gt;_manifest.json (os mapas ficam ao lado) |
| `-o`, `--out` | — | — | arquivo de saída (padrão: &lt;prefixo&gt;.pbrpack ao lado do manifesto) |
| `--kind` | `generic` | `bark`, `leaf`, `ground`, `generic` |  |
| `--name` | — | — | nome do pacote e do material (padrão: o prefixo do manifesto) |
| `--tile-size` | — | — | tamanho físico de uma repetição da textura, em metros |
| `--alpha-mode` | — | `opaque`, `mask` |  |
| `--alpha-cutoff` | — | — |  |
| `--double-sided` | — | `yes`, `no` |  |

**Exemplos**

```sh
askrgarden-cli pack-textures bark_manifest.json --kind bark --tile-size 0.8
```

## `pbrgen` {#pbrgen}

Mostra onde o PBRGenerator (PBrokkR) foi encontrado e a sua versão (saída 1: não encontrado).

**Uso**

```text
askrgarden-cli pbrgen [-h] [--pbrgen DIR]
```

| Argumento | Padrão | Opções | O que faz |
| --- | --- | --- | --- |
| `--pbrgen` `DIR` | — | — | pasta do PBRGenerator (padrão: $TREEGEN_PBRGEN, senão ../PBRGenerator) |

**Exemplos**

```sh
askrgarden-cli pbrgen
askrgarden-cli pbrgen --pbrgen D:/tools/PBRGenerator
```

## `make-textures` {#make-textures}

Cria um conjunto de texturas PBR a partir de uma imagem com o PBRGenerator.

**Uso**

```text
askrgarden-cli make-textures [-h] [--kind {bark,leaf,ground,generic}] [--name NAME] [--project PROJECT] [-o OUT] [--input-kind {photo,height,normal}] [--preset PRESET] [--size SIZE] [--tile-size TILE_SIZE] [--seam-mode SEAM_MODE] [--normal-strength NORMAL_STRENGTH] [--timeout TIMEOUT] [--pbrgen DIR] image
```

| Argumento | Padrão | Opções | O que faz |
| --- | --- | --- | --- |
| `image` (obrigatório) | — | — | foto (ou mapa de altura / normal) |
| `--kind` | `generic` | `bark`, `leaf`, `ground`, `generic` | para que serve o conjunto (padrões do material) |
| `--name` | — | — | nome do material e da pasta (padrão: o nome da imagem) |
| `--project` | — | — | arquivo de projeto: o conjunto vai para &lt;pasta dele&gt;/textures/&lt;nome&gt;/ (padrão: ./textures) |
| `-o`, `--out` | — | — | pasta de texturas (o conjunto vai para OUT/&lt;nome&gt;/); tem prioridade sobre a pasta de --project |
| `--input-kind` | `photo` | `photo`, `height`, `normal` |  |
| `--preset` | — | — | nome de um preset do PBRGenerator |
| `--size` | — | — | trabalha neste tamanho quadrado, em pixels |
| `--tile-size` | — | — | tamanho físico de uma repetição da textura, em metros |
| `--seam-mode` | — | — | como a foto vira uma textura que se repete (padrão: periodic para casca e chão) |
| `--normal-strength` | — | — |  |
| `--timeout` | `300.0` | — | segundos até a execução ser interrompida |
| `--pbrgen` `DIR` | — | — | pasta do PBRGenerator (padrão: $TREEGEN_PBRGEN, senão ../PBRGenerator) |

**Exemplos**

```sh
askrgarden-cli make-textures photos/oak_bark.jpg --kind bark --project out/oak.treegen.json
```

## `pack` {#pack}

Compacta um projeto e os seus arquivos num .treegenz.

**Uso**

```text
askrgarden-cli pack [-h] [-o OUT] path
```

| Argumento | Padrão | Opções | O que faz |
| --- | --- | --- | --- |
| `path` (obrigatório) | — | — | arquivo de projeto a empacotar |
| `-o`, `--out` | — | — |  |

**Exemplos**

```sh
askrgarden-cli pack out/oak.treegen.json
```

## `unpack` {#unpack}

Descompacta um .treegenz numa pasta.

**Uso**

```text
askrgarden-cli unpack [-h] [-o OUT] path
```

| Argumento | Padrão | Opções | O que faz |
| --- | --- | --- | --- |
| `path` (obrigatório) | — | — | o pacote `.treegenz` |
| `-o`, `--out` | — | — |  |

**Exemplos**

```sh
askrgarden-cli unpack oak.treegenz -o shared/oak
```

## `serve` {#serve}

Abre o editor local.

**Uso**

```text
askrgarden-cli serve [-h] [--host HOST] [--port PORT] [--root ROOT] [--library LIBRARY] [--open] [--app] [--exit-when-closed]
```

| Argumento | Padrão | Opções | O que faz |
| --- | --- | --- | --- |
| `--host` | `127.0.0.1` | — |  |
| `--port` | `8770` | — |  |
| `--root` | — | — | app folder (examples, bundled textures; default: the folder AskrGarden runs from) *(texto em inglês: falta tradução)* |
| `--library` | — | — | pasta das árvores salvas e das exportações (padrão: a configuração salva, senão Documentos/AskrGarden) |
| `--open` | — | — | abre o navegador |
| `--app` | — | — | abre o editor numa janela de aplicativo (Edge ou Chrome --app); se não houver, usa o navegador |
| `--exit-when-closed` | — | — | stop the server once the editor page is closed (what the askrgarden program does) *(texto em inglês: falta tradução)* |

**Exemplos**

```sh
askrgarden-cli serve --open
askrgarden-cli serve --app --library D:/Trees
```

## `mcp` {#mcp}

Roda o servidor MCP pelo stdio (para agentes de IA).

**Uso**

```text
askrgarden-cli mcp [-h] [--root ROOT] [--library LIBRARY] [--allow DIR]
```

| Argumento | Padrão | Opções | O que faz |
| --- | --- | --- | --- |
| `--root` | `.` | — | pasta de trabalho: caminhos relativos partem daqui (padrão: a pasta atual) |
| `--library` | — | — | pasta da biblioteca do usuário (padrão: a configuração salva, senão Documentos/AskrGarden) |
| `--allow` `DIR` | — | — | mais uma pasta que as ferramentas podem ler e gravar (pode repetir) (pode repetir) |

**Exemplos**

```sh
askrgarden-cli mcp --root D:/Projects/MyGame --allow D:/Shared/Textures
```
