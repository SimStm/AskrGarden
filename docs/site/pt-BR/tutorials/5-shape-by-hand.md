# Moldar uma árvore à mão e recortar as folhas

Acerte um galho sem perder as regras da árvore e depois deixe as folhas mais leves de desenhar.

## TL;DR

1. Escolha **Galho** e clique em um galho; arraste os pontos amarelos, ou aperte `Del` para esconder.
2. Escolha **Desenhar** e puxe um galho novo da casca.
3. Confira o número de mudanças em **Edições à mão**.
4. Em **Materiais**, abra **Recorte e malha** e clique em **Contorno** para aparar a folha.

## 1. Escolha um galho {#pick}

Escolha **Galho** à esquerda da barra sobre a vista 3D e clique em um galho.

![Um galho escolhido com a ferramenta Galho, com seus pontos amarelos](/images/editor/branch-tool.png)

Arraste os pontos amarelos para curvá-lo. `Del` o esconde com tudo que cresce nele. `Ctrl+Z` desfaz.

## 2. Desenhe um novo {#draw}

Escolha **Desenhar**, aperte sobre a casca e puxe. O galho novo ganha ramos e folhas pelas mesmas regras.

## 3. Confira as edições {#check}

**Edições à mão**, em **Propriedades**, mostra quantas existem. Mude a altura do tronco: os galhos editados acompanham.

## 4. Recorte a folha {#trim}

Vá ao ambiente **Materiais**, escolha o material das folhas e abra **Recorte e malha**. Clique em **Contorno**.

![O contorno de uma folha de carvalho no painel Recorte e malha](/images/editor/leaf-cutout.png)

A malha agora fica justa na folha, e menos pixels transparentes são desenhados. Arraste os pontos para ajustar. Menos cantos custam menos triângulos; um contorno mais justo custa menos pixels.

## Solução de problemas

| O que você vê | Por quê | Solução |
| --- | --- | --- |
| Um clique não escolhe o galho | A ferramenta ativa é **Regras** | Escolha **Galho** |
| O contorno corta a folha | Ele tem cantos de menos | Aumente o número de cantos, ou arraste os pontos |
| A folha virou para o lado errado | A imagem está desenhada em ângulo | Diga onde ela prende e para onde aponta em **Alinhar** |

## Relacionados

- [Editar galhos um a um](../building/hand-editing.md)
- [Folhas e forma da folha](../building/leaves.md)
