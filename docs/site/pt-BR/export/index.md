# Formatos comparados

O AskrGarden grava quatro formatos com escritores próprios: não há nada mais para instalar. Toda exportação também
grava as texturas ao lado do modelo e um [manifesto de exportação](./manifest) (`<name>_export.json`).

## Qual usar? {#which}

| Você quer… | Use |
| --- | --- |
| Unity com glTFast, Godot, three.js, um visualizador web ou o arquivo mais completo | **GLB** (ou glTF) |
| Unity com o importador padrão, ou Unreal | **FBX** |
| Uma ferramenta DCC ou um renderizador que lê USD | **USD** (`.usda`) |
| Uma ferramenta que não lê nenhum outro | **OBJ** |

## O que cada formato carrega {#comparison}

| | GLB / glTF | FBX | OBJ + MTL | USD (`.usda`) |
| --- | --- | --- | --- | --- |
| Arquivos | um `.glb` (ou `.gltf` + `.bin`) | um `.fbx` | um `.obj` por LOD + um `.mtl` | um `.usda` por LOD |
| Todos os LODs | num só arquivo (`<name>_LOD0`, `_LOD1`…) | num só arquivo; a Unity monta um **LOD Group** | `<name>.obj`, `<name>_LOD1.obj`… | `<name>.usda`, `<name>_LOD1.usda`… |
| Cor base, alpha | sim | sim | sim | sim |
| Mapa de normais | sim (OpenGL) | sim | sim (`norm`) | sim |
| Rugosidade / metálico | empacotados num só mapa | ligados como arquivos | `map_Pr`, `map_Pm` | sim |
| Oclusão | sim | gravada, não ligada | — | sim |
| Altura | gravada, listada em `extras` | gravada | `disp` | `displacement` |
| Translucência | gravada, listada em `extras` | gravada | — | — |
| **Dados de vento** | `COLOR_0`, `TEXCOORD_1`, `TEXCOORD_2` | cores de vértice + conjuntos de UV 1–2 | **não** | primvars |
| Atlas do impostor | sim | sim | sim | sim |
| Cartão do impostor | sim | sim | sim (*) | sim (*) |
| Dados extras da árvore | `extras.treegen` | — | — | — |

(*) Implementado, ainda não conferido numa engine (roadmap `impostor-other-formats`). O cartão em FBX foi conferido na Unity.

Todos os formatos usam metros e Y para cima (FBX: Y para cima, 1 unidade = 1 m). O glTF é a saída de referência: os
outros são conferidos contra ele, lendo cada arquivo de volta com leitores independentes.

## GLB e glTF {#gltf}

- Uma malha por LOD, uma primitiva por material. As folhas usam `alphaMode: MASK`, `alphaCutoff` e `doubleSided`.
- O ladrilhamento da casca é gravado nas UVs, então nenhuma extensão de transformação de textura é necessária.
- O que o glTF não tem onde guardar (tamanhos de troca de LOD, significado dos canais de vento, texturas de altura e
  translucência) vai em `extras.treegen`.
- `glb` é um arquivo binário só; `gltf` é JSON + `.bin` + texturas.

## FBX {#fbx}

- FBX binário 7.4 do escritor próprio do AskrGarden: sem SDK da Autodesk, sem Blender.
- Um objeto raiz `<name>` com um modelo por LOD, `<name>_LOD<n>`: os nomes que a Unity transforma em LOD Group.
- Casca e folhas são dois materiais de uma só malha por LOD (dois submeshes na Unity).
- Os materiais ligam os arquivos de cor base (com alpha nas folhas recortadas), normal, rugosidade e metálico; as
  texturas ficam ao lado do FBX. Os mapas de oclusão e de translucidez também vão para lá, para os pacotes da
  [Unity](../engines/unity-package) e do Unreal.
- `--fbx-via blender` gera o FBX com o Blender, quando ele está instalado. Conferido com o
  Blender 5.3; os ossos e o cartão do impostor ficam de fora.

## OBJ {#obj}

Um recurso para ferramentas que não leem nenhum outro formato: um `.obj` por LOD, compartilhando um `.mtl` com
palavras-chave PBR. O OBJ não tem cores de vértice nem segundo conjunto de UV, então **não há dados de vento**.

## USD {#usd}

Um `.usda` em texto por LOD, com materiais `UsdPreviewSurface` e os dados de vento como primvars, `upAxis = "Y"`,
`metersPerUnit = 1`. Sem dependência de `usd-core`. O USDZ não é gravado.

## O que não é exportado {#not-exported}

- **Animações** e juntas de física. O esqueleto pode ser exportado: veja [Ossos](./bones).
- Uma árvore como malha base mais tufos de folhas instanciados (roadmap `assembly-export`).

## Importar malhas {#import}

O AskrGarden também **lê** GLB, glTF, OBJ e FBX binário, para trazer uma malha para um node
[Malha importada](../reference/nodes#mesh_input) (um cartão de folha próprio, uma fruta, um modelo de referência).
Uma árvore importada continua sendo uma malha: ela não vira um grafo editável.

```powershell
.\askrgarden-cli.cmd import some_mesh.fbx     # o que uma malha contém
```

Um arquivo do SpeedTree (`.spm`, `.stt`) é diferente: ele vira uma árvore editável. Veja [Trazer um arquivo do
SpeedTree](../tutorials/3-import-spm).
