# Uma floresta distante com impostores

De longe, uma árvore pode ser um cartão pequeno em vez de milhares de triângulos. Aqui você gera esse cartão, confere e exporta.

## TL;DR

1. Abra uma árvore e clique em **Impostor**, o último botão da linha de LODs.
2. Gire a câmera e compare com a malha em **Lado a lado**.
3. Aperte `Ctrl+E`, ligue **Incluir impostor** e escolha a **Qualidade do impostor**.
4. Exporte: o impostor é o último LOD.
5. Na Unity, deixe o **Askr Forest** desenhar milhares deles.

## 1. Veja o impostor {#see}

Abra uma árvore. Na linha de LOD da vista 3D, clique no último botão, **Impostor**. A barra de status mostra que ele está sendo gerado.

![A malha (esquerda) e seu impostor (direita) no editor](/images/impostor.png)

**Lado a lado** mostra a malha junto. Gire a câmera: os dois devem parecer iguais de qualquer direção.

## 2. A placa de vídeo faz o trabalho {#card}

A placa de vídeo desenha o impostor em cerca de um segundo depois de aberta; o primeiro de cada sessão leva alguns segundos a mais.

Se o computador não tem uma placa compatível, uma janela avisa. O processador então desenha o impostor (10 a 25 s), e a opção fica desligada para os próximos. Para tentar a placa de novo: **Preferências → Geral → Desenhar impostores com a placa de vídeo**.

![A janela mostrada quando não há placa de vídeo compatível](/images/editor/gpu-notice.png)

## 3. Escolha o tamanho {#size}

Na janela de exportação, **Qualidade do impostor**:

| Para | Qualidade |
| --- | --- |
| celular, ou árvores sempre distantes | **Leve** |
| a maioria das árvores | **Padrão** |
| árvores para as quais o jogador olha | **Alta** |
| poucas árvores de destaque, vistas em 4K | **Máxima** |

Para guardar a escolha no projeto, use **Vistas por lado** e **Pixels por vista** em **Saída da árvore → Impostor**. Os números de cada qualidade estão em [Impostores mais nítidos](../building/impostors#quality).

## 4. Exporte {#export}

Ligue **Incluir impostor** na janela de exportação, ou:

```sh
askrgarden-cli export oak.askrgarden -f fbx -o out/oak --impostor
```

O impostor é o último LOD. Ele entra quando a árvore ocupa cerca de 12% da altura da tela.

## 5. Muitas árvores {#many}

Na Unity, o pacote desenha grandes conjuntos pela placa de vídeo: [Impostores e florestas grandes na Unity](../engines/unity-impostors).

## Solução de problemas

| O que você vê | Por quê | Solução |
| --- | --- | --- |
| O primeiro impostor demora alguns segundos | A placa de vídeo está sendo aberta | Os próximos levam cerca de um segundo |
| Uma janela diz que não há placa de vídeo compatível | O processador desenha no lugar, em 10 a 25 s | Siga em frente: o impostor funciona do mesmo jeito |
| O impostor antigo continua depois de uma edição | Um novo só é feito quando você pede | Clique em **Gerar impostor de novo** |
| A exportação saiu sem impostor | **Incluir impostor** ou **Incluir texturas** está desligado | Ligue os dois |

## Relacionados

- [Impostores](../building/impostors.md)
- [Impostores e florestas grandes na Unity](../engines/unity-impostors.md)
- [A janela de exportação](../export/dialog.md)
