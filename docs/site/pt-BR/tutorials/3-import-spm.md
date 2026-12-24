# Trazer um arquivo do SpeedTree

Um projeto `.spm` ou um modelo `.stt` vira uma árvore do AskrGarden que você edita e exporta como qualquer outra.

## 1. Importe {#import}

**Arquivo > Importar…**, depois **SpeedTree Modeler**, e escolha o arquivo. O original nunca é alterado: a árvore e as cópias das
texturas vão para `Imported/<nome>/` na sua biblioteca.

Na linha de comando:

```sh
askrgarden-cli import tree.spm -o out/tree.askrgarden
```

## 2. Leia o aviso {#notice}

Ele diz quantos geradores foram convertidos e quantos foram ignorados. Sem `-o`, o mesmo comando mostra o relatório completo e
não grava nada.

O que vem junto: o lugar do tronco, dos galhos, das folhas e das frondes, materiais e texturas, estações, vento, LODs e cápsulas de
colisão. O que não vem: zonas, trepadeiras, costuras e linhas do tempo de crescimento.

## 3. Edite {#edit}

Clique em **Galhos** ou **Folhas** e mude tamanho, grossura ou curvatura: eles valem sobre os lugares salvos. Para o node colocar as
partes pelas próprias regras, troque **Disposição**.

Para um galho só, use a ferramenta **Galho** ([Editar galhos um a um](../building/hand-editing)).

## 4. Luz {#light}

A prévia usa o sol e o céu do arquivo. Para comparar com suas outras árvores, desligue **Luz do arquivo importado** no menu
**Luz**.

## 5. Exporte {#export}

Aperte `Ctrl+E` e escolha o formato da sua engine ([Formatos comparados](../export/)).
