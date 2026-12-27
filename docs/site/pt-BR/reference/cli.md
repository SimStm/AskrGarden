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
| [`import`](#import) | inspeciona uma malha, um manifesto do PBRGenerator ou um pacote de texturas (.pbrpack, .zip), ou converte um arquivo do SpeedTree (.spm, .stt) |
| [`spm-patch`](#spm-patch) | grava as edições de um projeto importado de volta no arquivo .spm |
| [`pack-textures`](#pack-textures) | grava um .pbrpack a partir de um manifesto do PBRGenerator e dos mapas que ele lista |
| [`pbrgen`](#pbrgen) | mostra onde o PBrokkR foi encontrado (programa instalado ou pasta do código) e a sua versão (saída 1: não encontrado) |
| [`make-textures`](#make-textures) | cria um conjunto de texturas PBR a partir de uma imagem com o PBrokkR |
| [`pack`](#pack) | compacta um projeto e os seus arquivos num .treegenz |
| [`unpack`](#unpack) | descompacta um .treegenz numa pasta |
| [`serve`](#serve) | abre o editor local |
| [`mcp`](#mcp) | roda o servidor MCP pelo stdio (para agentes de IA) |
| [`manifest`](#manifest) | mostra o manifesto deste app: nome, versão e features (contrato dos apps do Forge) |
| [`call`](#call) | roda uma feature (uma tool do MCP) com argumentos em JSON e mostra o resultado em JSON (contrato dos apps do Forge) |

## Opções gerais {#global}

| Argumento | Padrão | Opções | O que faz |
| --- | --- | --- | --- |
| `--version` | — | — | mostra a versão do programa e sai |

## `new` {#new}

Grava um projeto a partir de um preset.

**Uso**

```text
askrgarden-cli new [-h] [--preset {acacia_umbrella,araucaria,bald_cypress,bamboo_clump,banana_plant,baobab,beech,birch,broadleaf,bush,cedar_of_lebanon,cherry_blossom,coconut_palm,colonized,cone_topiary,conifer,date_palm_small,dead_snag,dragon_tree,embauba,english_oak,eucalyptus,fern,forked_oak,giant_sequoia,grass_tuft,italian_cypress,italian_stone_pine,jabuticaba,jacaranda,joshua_tree,larch,lombardy_poplar,mango,mangrove,maple_autumn,norway_spruce,olive,round_boxwood_ball,royal_palm,rubber_tree_kapok,scots_pine,silver_birch,spiral_or_cloud_topiary,square_hedge_block,strangler_fig,weeping_willow,wild_bush,yellow_ipe}] [--name NAME] [--seed SEED] [--force] path
```

| Argumento | Padrão | Opções | O que faz |
| --- | --- | --- | --- |
| `path` (obrigatório) | — | — | arquivo de projeto a gravar (`.askrgarden`) |
| `--preset` | `broadleaf` | 49 … |  |
| `--name` | — | — |  |
| `--seed` | — | — |  |
| `--force` | — | — |  |

**Exemplos**

```sh
askrgarden-cli new out/oak.askrgarden --preset broadleaf --seed 7
askrgarden-cli new out/spruce.askrgarden --preset norway_spruce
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
askrgarden-cli validate out/oak.askrgarden
askrgarden-cli validate out/oak.askrgarden --json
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
askrgarden-cli build out/oak.askrgarden
```

## `export` {#export}

Gera a árvore e grava os arquivos.

**Uso**

```text
askrgarden-cli export [-h] [-f FORMAT] [--all-formats] [-o OUT] [--spm-write-back] [--impostor] [--impostor-quality {light,standard,high,max}] [--season {none,spring,summer,autumn,winter,all}] [--variants LIST] [--fbx-via {native,blender}] [--no-textures] [--atlas] [--cards N] [--card-px CARD_PX] [--card-back {mirror,render}] [--cards-only] path
```

| Argumento | Padrão | Opções | O que faz |
| --- | --- | --- | --- |
| `path` (obrigatório) | — | — | arquivo de projeto a exportar |
| `-f`, `--format` | — | — | glb, gltf, fbx, obj, usda, spm (separados por vírgula) |
| `--all-formats` | — | — |  |
| `-o`, `--out` | — | — | pasta de saída (padrão out/exports/&lt;nome&gt;) |
| `--spm-write-back` | — | — | com -f spm: grava as mudanças de volta no arquivo .spm original |
| `--impostor` | — | — | gera o impostor mesmo que o tree_output esteja com ele desligado |
| `--impostor-quality` | — | `light`, `standard`, `high`, `max` | gera o impostor com esta nitidez, qualquer que seja o tree_output: atlas de 1024, 2048, 4096 ou 8192 px |
| `--season` | — | `none`, `spring`, `summer`, `autumn`, `winter`, `all` | gera a árvore nesta estação; all = uma pasta por estação |
| `--variants` `LIST` | — | — | exporta várias árvores em classes de tamanho, ex.: sapling:1,young:2,mature:3,dead:1 (só um número = tantas adultas), com os pesos em &lt;name&gt;_variants.json |
| `--fbx-via` | `native` | `native`, `blender` |  |
| `--no-textures` | — | — | não grava texturas; os materiais ficam só com os fatores (o impostor fica de fora) |
| `--atlas` | — | — | junta todos os materiais num só material com um conjunto de texturas (uma malha por LOD, UVs refeitas) |
| `--cards` `N` | — | `1`, `2`, `3`, `4` | grava também cartões de vegetação: N planos cruzados com textura (1 = billboard), &lt;nome&gt;_Card.&lt;ext&gt; + &lt;nome&gt;_Card_BaseColor.png / _Normal.png |
| `--card-px` | `512` | — | lado maior de um quadro do cartão, em pixels, 128-2048 |
| `--card-back` | `mirror` | `mirror`, `render` | verso de cada plano: espelha o quadro da frente (padrão) ou desenha um quadro próprio (a planta vista do outro lado; 2N quadros, material de um lado só) |
| `--cards-only` | — | — | grava só os arquivos dos cartões e o manifesto |

**Exemplos**

```sh
askrgarden-cli export out/oak.askrgarden -f glb,fbx -o out/oak
askrgarden-cli export out/oak.askrgarden --all-formats --impostor
askrgarden-cli export out/oak.askrgarden --atlas
askrgarden-cli export out/grass.askrgarden -f glb --cards 2 --card-px 512 --cards-only
askrgarden-cli export out/tree.askrgarden -f spm -o out/tree
askrgarden-cli export out/tree.askrgarden -f spm --spm-write-back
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

Inspeciona uma malha, um manifesto do PBRGenerator ou um pacote de texturas (.pbrpack, .zip), ou converte um arquivo do SpeedTree (.spm, .stt).

**Uso**

```text
askrgarden-cli import [-h] [--project PROJECT] [--extract DIR] [-o OUT] [--scale SCALE] path
```

| Argumento | Padrão | Opções | O que faz |
| --- | --- | --- | --- |
| `path` (obrigatório) | — | — | uma malha (GLB, glTF, OBJ, FBX), um `<prefixo>_manifest.json`, um pacote de texturas ou um arquivo do SpeedTree `.spm`/`.stt` |
| `--project` | — | — | arquivo de projeto a que os caminhos do manifesto se referem |
| `--extract` `DIR` | — | — | pacote de texturas: descompacta em DIR/&lt;nome do pacote&gt; e mostra os parâmetros do pbr_material, em vez de só descrevê-lo |
| `-o`, `--out` | — | — | SpeedTree .spm/.stt: grava o projeto .askrgarden convertido neste caminho (as texturas e malhas referenciadas são copiadas para &lt;nome&gt;_textures/ e &lt;nome&gt;_meshes/ ao lado) |
| `--scale` | — | — | só para SpeedTree: fator de unidade para metros (padrão 0.3048) |

**Exemplos**

```sh
askrgarden-cli import some_mesh.fbx
askrgarden-cli import bark_manifest.json
askrgarden-cli import bark.pbrpack --extract textures
askrgarden-cli import tree.spm -o out/tree.askrgarden
```

## `spm-patch` {#spm-patch}

Grava as edições de um projeto importado de volta no arquivo .spm.

**Uso**

```text
askrgarden-cli spm-patch [-h] [-o OUT] [--in-place] original project
```

| Argumento | Padrão | Opções | O que faz |
| --- | --- | --- | --- |
| `original` (obrigatório) | — | — | arquivo .spm de onde o projeto foi convertido |
| `project` (obrigatório) | — | — | projeto do AskrGarden (.askrgarden) convertido a partir desse arquivo |
| `-o`, `--out` | — | — | arquivo .spm de saída (padrão &lt;pasta do projeto&gt;/&lt;nome do projeto&gt;_edited.spm) |
| `--in-place` | — | — | sobrescreve ORIGINAL.spm em vez de gravar uma cópia |

**Exemplos**

```sh
askrgarden-cli spm-patch tree.spm out/tree.askrgarden -o out/tree_edited.spm
askrgarden-cli spm-patch tree.spm out/tree.askrgarden --in-place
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

Mostra onde o PBrokkR foi encontrado (programa instalado ou pasta do código) e a sua versão (saída 1: não encontrado).

**Uso**

```text
askrgarden-cli pbrgen [-h] [--pbrgen DIR]
```

| Argumento | Padrão | Opções | O que faz |
| --- | --- | --- | --- |
| `--pbrgen` `DIR` | — | — | pasta do programa ou do código do PBrokkR (padrão: $TREEGEN_PBRGEN, senão o PBrokkR instalado ou ../PBRGenerator) |

**Exemplos**

```sh
askrgarden-cli pbrgen
askrgarden-cli pbrgen --pbrgen D:/tools/PBRGenerator
```

## `make-textures` {#make-textures}

Cria um conjunto de texturas PBR a partir de uma imagem com o PBrokkR.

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
| `--preset` | — | — | nome de um preset do PBrokkR |
| `--size` | — | — | trabalha neste tamanho quadrado, em pixels |
| `--tile-size` | — | — | tamanho físico de uma repetição da textura, em metros |
| `--seam-mode` | — | — | como a foto vira uma textura que se repete (padrão: periodic para casca e chão) |
| `--normal-strength` | — | — |  |
| `--timeout` | `300.0` | — | segundos até a execução ser interrompida |
| `--pbrgen` `DIR` | — | — | pasta do programa ou do código do PBrokkR (padrão: $TREEGEN_PBRGEN, senão o PBrokkR instalado ou ../PBRGenerator) |

**Exemplos**

```sh
askrgarden-cli make-textures photos/oak_bark.jpg --kind bark --project out/oak.askrgarden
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
askrgarden-cli pack out/oak.askrgarden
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
| `--root` | — | — | pasta do app (exemplos, texturas que vêm junto; padrão: a pasta de onde o AskrGarden roda) |
| `--library` | — | — | pasta das árvores salvas e das exportações (padrão: a configuração salva, senão Documentos/AskrGarden) |
| `--open` | — | — | abre o navegador |
| `--app` | — | — | abre o editor numa janela de aplicativo (Edge ou Chrome --app); se não houver, usa o navegador |
| `--exit-when-closed` | — | — | para o servidor quando a página do editor fecha (o que o programa askrgarden faz) |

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

## `manifest` {#manifest}

Mostra o manifesto deste app: nome, versão e features (contrato dos apps do Forge).

**Uso**

```text
askrgarden-cli manifest [-h]
```

| Argumento | Padrão | Opções | O que faz |
| --- | --- | --- | --- |

## `call` {#call}

Roda uma feature (uma tool do MCP) com argumentos em JSON e mostra o resultado em JSON (contrato dos apps do Forge).

**Uso**

```text
askrgarden-cli call [-h] [--args JSON] [--root ROOT] [--library LIBRARY] name
```

| Argumento | Padrão | Opções | O que faz |
| --- | --- | --- | --- |
| `name` (obrigatório) | — | — | nome da feature, como o `manifest` lista (por exemplo pbrgen_status) |
| `--args` `JSON` | `{}` | — | argumentos como um objeto JSON, ou @arquivo.json |
| `--root` | `.` | — | pasta de onde partem os caminhos relativos (padrão: a pasta atual) |
| `--library` | — | — | pasta da biblioteca do usuário (padrão: a configuração salva, senão Documentos/AskrGarden) |
