# Várias árvores e folhas como instâncias

Um projeto pode dar uma família inteira de árvores, e um arquivo pode guardar cada forma de folha uma vez só.

## TL;DR

1. Na janela de exportação, ligue **Várias árvores** e diga quantas de cada classe.
2. Exporte: cada árvore ganha o seu modelo e o seu manifesto, e todas dividem as texturas.
3. Espalhe as árvores com as proporções do `<name>_variants.json`.
4. Para folhas com muitos triângulos, ligue **Folhas como instâncias** no node Saída da árvore e exporte em GLB, glTF ou USD.

## Várias árvores {#variants}

**Para que serve:** uma floresta sem clones. Um projeto dá várias árvores, cada uma com o seu sorteio, em classes de tamanho.

![Um carvalho e uma bétula como muda, árvore jovem, adulta e morta](/images/renders/variants.png)

Cada árvore ocupa a imagem inteira: a muda tem mais ou menos um quarto da altura da adulta.

Na janela de exportação, ligue **Várias árvores** e diga quantas de cada. Pela linha de comando:

```sh
askrgarden-cli export oak.askrgarden -f glb -o out --variants sapling:1,young:2,mature:3,dead:1
askrgarden-cli export oak.askrgarden -f glb -o out --variants 4
```

| Classe | O que é |
| --- | --- |
| **Mudas** | a árvore nos primeiros anos: baixa, fina, com poucos galhos. As folhas têm o tamanho normal |
| **Jovens** | mais ou menos na metade do crescimento |
| **Adultas** | a árvore do projeto. A primeira é exatamente a que você vê no editor |
| **Mortas** | sem folhas e sem parte dos galhos finos |

Cada árvore é um modelo com o seu manifesto, `<name>_<classe>_<letra>`. Elas dividem os arquivos de textura, a não ser que você peça um atlas único. O seu projeto não muda. O SPM fica de fora: ele guarda um projeto só.

### Quanto plantar de cada uma {#weights}

`<name>_variants.json` lista as árvores para uma ferramenta de espalhamento:

| Chave | Conteúdo |
| --- | --- |
| `name`, `class`, `seed`, `age` | qual árvore é |
| `weight` | a parte dela dentro de uma floresta |
| `edge_weight` | a parte dela na borda, onde crescem as árvores jovens |
| `height_m`, `crown_radius_m` | de quanto espaço ela precisa |
| `export`, `files` | o manifesto e os arquivos dela |

Cada tipo de peso soma 1. Passe de `edge_weight` para `weight` nos primeiros metros da floresta e a borda desce sozinha.

## Folhas como instâncias {#instances}

**Para que serve:** folhas com muitos triângulos, numa engine que desenha instâncias. Ligue **Folhas como instâncias** no node [Saída da árvore](../reference/nodes#tree_output). O arquivo passa a guardar cada forma de folha uma vez, com a lista de lugares onde ela aparece.

| Formato | O que é gravado |
| --- | --- |
| **GLB**, **glTF** | a extensão `EXT_mesh_gpu_instancing`. Um programa que não a conhece recusa o arquivo |
| **USD** | um `PointInstancer` para cada forma |
| **FBX**, **OBJ** | todas as folhas na malha, como sempre |

Folhas todas diferentes continuam na malha: com **variação de forma**, ou dobradas ao longo do galho. Os números de vento de cada folha vão com a cópia, em `_TREEGEN_WIND` e `_TREEGEN_PIVOT`; os shaders dos pacotes das engines não os leem.

Na Unity você não precisa disto para uma floresta: o pacote desenha as árvores inteiras como instâncias.

## Solução de problemas

| O que você vê | Por quê | Solução |
| --- | --- | --- |
| Um programa recusa o GLB | Ele não conhece `EXT_mesh_gpu_instancing` | Desligue **Folhas como instâncias** |
| O arquivo não ficou menor | As folhas são todas diferentes | Deixe **Variação de forma** em 0, ou mantenha as folhas na malha |
| Não saiu SPM das outras árvores | Um SPM guarda um projeto só | Exporte em outro formato |
| Cada árvore veio com as próprias texturas | **Atlas único** está ligado | Use texturas separadas |

## Relacionados

- [A janela de exportação](dialog.md)
- [O manifesto de exportação](manifest.md)
- [Fases de crescimento](../tutorials/4-growth-stages.md)
- [Impostores e florestas grandes na Unity](../engines/unity-impostors.md)
