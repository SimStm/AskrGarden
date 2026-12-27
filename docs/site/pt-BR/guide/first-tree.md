# Sua primeira árvore

Este passo a passo parte de um modelo e termina em um arquivo GLB que você abre em qualquer lugar. Leva cerca de dez minutos. Você precisa do editor rodando ([Instalar e executar](./install)).

## TL;DR

1. Pressione `Ctrl+O`, abra **Modelos** e escolha **broadleaf**.
2. Clique em **Tronco** e mude a **Inclinação**; clique no primeiro node **Galhos** e mude o **Ângulo**.
3. Clique em **Folhas** para a quantidade e o tamanho, e em **Malha das folhas** para a forma.
4. Pressione `R` para uma árvore irmã com o mesmo jeito.
5. Confira os botões de **LOD** e o **Impostor** na barra do preview.
6. Salve com `Ctrl+S` e exporte um **GLB** com `Ctrl+E`.

## 1. Comece de um modelo {#start}

Pressione `Ctrl+O` (ou **Arquivo → Novo a partir de um modelo…**) e abra a aba **Modelos**. Escolha **broadleaf**: uma árvore decídua de cerca de 9 m com copa aberta. A árvore aparece no preview e seu grafo no painel Grafo.

![As cinco predefinições, da esquerda para a direita: broadleaf, conifer, birch, bush, colonized](/images/renders/presets.png)

O grafo de `broadleaf` se lê da esquerda para a direita, como a árvore cresce:

```text
Trunk ─► Branches (boughs) ─► Branches (twigs) ─► Radius rule ─┬─► Leaves ─► Leaf mesher ─┐
                                                              └─► Bark mesher ───────────┴─► Tree output
                                       PBR material (bark) ──► Bark mesher
                                       PBR material (leaves) ─► Leaf mesher
```

## 2. Dê forma ao tronco {#trunk}

Clique no node **Tronco**. O painel Propriedades mostra seus campos. Mude **Inclinação** para cerca de 12 graus e veja o preview ser gerado de novo. Cada campo tem um pequeno botão de informação que o explica.

![Inclinação do tronco 0°, 12° e 25°](/images/renders/trunk-lean.png)

Defina **Quantidade** acima de 1 para ter vários caules saindo do chão, como em um arbusto ou em uma árvore podada rente.

## 3. Dê forma aos galhos {#branches}

Clique no primeiro node **Galhos** (`boughs`). O **Ângulo** dele não é um número único: é uma **curva** ao longo do pai, mais inclinada na base (70°) e mais vertical no topo (35°). Clique no seletor de modo do campo para ver as três formas que um número pode ter: **Fixo**, **± variação** e **Curva** ([Como o grafo funciona](../building/graph#varying)).

Experimente um ângulo fixo de 85° e depois volte a curva com `Ctrl+Z`.

![Ângulo dos galhos principais 30°, 55° e 85°](/images/renders/branch-angle.png)

## 4. Folhas {#leaves}

Clique em **Folhas**. **Quantidade** é o número de folhas por caule; **Tamanho** é a altura do cartão em metros. Na **Malha das folhas**, os campos de **Forma da folha** dobram, encurvam, afundam e torcem cada cartão para que as folhas deixem de parecer papel liso ([Folhas e forma da folha](../building/leaves)).

## 5. Uma árvore irmã {#seed}

A caixa **Semente** em **Propriedades → Árvore** guarda a semente do projeto. Pressione `R` (ou o botão de dado) para uma nova semente: você obtém uma árvore diferente com o mesmo caráter. Cada node também tem seu próprio **Sortear de novo**, que muda só aquele node e o que depende dele.

## 6. Confira como uma engine vai ver {#check}

Na barra de ferramentas do preview:

- os botões de **LOD** `0 1 2` mostram cada nível de detalhe; o último botão mostra o **Impostor**;
- os botões de **sombreamento** mostram os canais de vento `R G B A` que um shader de engine lê;
- as chaves mostram o aramado, o esqueleto, a grade e as sombras.

![Os três LODs de broadleaf: 1,0, 0,5 e 0,2 do detalhe](/images/renders/lods.png)

## 7. Salve {#save}

Pressione `Ctrl+S`. O primeiro salvamento pede um **nome**, um **tipo** (árvore, arbusto, grama) e uma **categoria**, e arquiva a árvore como `Documents/AskrGarden/trees/<categoria>/<nome>.askrgarden` ([Salvar e arquivos](./files)).

## 8. Exporte {#export}

Pressione `Ctrl+E`. Escolha **GLB**, deixe **Incluir texturas** ligado e escolha **Baixar** ou uma pasta. Você recebe `<nome>.glb` com todos os LODs, as texturas e `<nome>_export.json`. **Copiar CLI** copia a mesma exportação como um comando:

```powershell
.\askrgarden-cli.cmd export "C:\Users\me\Documents\AskrGarden\trees\oak\my_oak.askrgarden" -f glb -o out\my_oak
```

Próximo passo: [Formatos comparados](../export/) diz qual formato escolher para a sua engine.

## Solução de problemas

| O que você vê | Por quê | Solução |
| --- | --- | --- |
| Uma mudança não aparece no preview | O node não chega à **Saída da árvore** (borda amarela tracejada) | Ligue-o à cadeia que termina na **Saída da árvore** |
| A árvore inteira mudou | O `R` muda a semente do projeto | `Ctrl+Z` e depois **Sortear de novo** em um node só |
| O GLB fica escuro ou tingido em um visualizador | O visualizador mostra os [dados de vento](../building/lods-and-wind#channels) como cor | Desligue **Dados de vento** para renders e visualizadores simples |

## Relacionados

- [Como o grafo funciona](../building/graph.md)
- [Tronco e galhos](../building/trunk-and-branches.md)
- [Folhas e forma da folha](../building/leaves.md)
- [Formatos comparados](../export/index.md)
