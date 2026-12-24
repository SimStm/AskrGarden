# Uma floresta distante com impostores

De longe, uma árvore pode ser um cartão pequeno em vez de milhares de triângulos. Aqui você gera esse cartão, confere e exporta.

## 1. Veja o impostor {#see}

Abra uma árvore. Na linha de LOD da vista 3D, clique no último botão, **Impostor**. A barra de status mostra que ele está sendo
gerado.

![A malha (esquerda) e seu impostor (direita) no editor](/images/impostor.png)

**Lado a lado** mostra a malha junto. Gire a câmera: os dois devem parecer iguais de qualquer direção.

## 2. A placa de vídeo faz o trabalho {#card}

A placa de vídeo desenha o impostor em cerca de um segundo depois de aberta; o primeiro de cada sessão leva alguns segundos a
mais.

Se o computador não tem uma placa compatível, uma janela avisa. O processador então desenha o impostor (10 a 25 s), e a opção fica
desligada para os próximos. Para tentar a placa de novo: **Preferências → Geral → Desenhar impostores com a placa de vídeo**.

![A janela mostrada quando não há placa de vídeo compatível](/images/editor/gpu-notice.png)

## 3. Escolha o tamanho {#size}

Em **Saída da árvore → Impostor**:

| Para | Vistas por lado | Pixels por vista |
| --- | --- | --- |
| celular | 6 | 128 |
| a maioria dos jogos | 8 | 256 |
| uma árvore de que o jogador chega perto | 12 | 512 |

## 4. Exporte {#export}

Ligue **Incluir impostor** na janela de exportação, ou:

```sh
askrgarden-cli export oak.askrgarden -f fbx -o out/oak --impostor
```

O impostor é o último LOD. Ele entra quando a árvore ocupa cerca de 12% da altura da tela.

## 5. Muitas árvores {#many}

Na Unity, o pacote desenha grandes conjuntos pela placa de vídeo: [Impostores e florestas grandes na
Unity](../engines/unity-impostors).
