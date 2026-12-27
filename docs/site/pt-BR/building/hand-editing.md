# Editar galhos um a um

Os nodes fazem a árvore crescer. Quando um galho está no lugar errado, mude só ele: o resto continua como estava, e a árvore continua procedural.

## TL;DR

1. Escolha **Galho** à esquerda na barra sobre a vista 3D e clique em um galho.
2. Arraste os pontos amarelos para curvar, ou aperte `Del` para esconder.
3. Escolha **Desenhar**, aperte sobre a casca e puxe para um galho novo.
4. Ajuste números exatos em **Propriedades**, e volte atrás com **Desfazer todas** em **Edições à mão**.

## As três ferramentas {#tools}

![Um galho escolhido com a ferramenta Galho, com os pontos amarelos](/images/editor/branch-tool.png)

Elas ficam à esquerda na barra sobre a vista 3D.

| Ferramenta | O que faz |
| --- | --- |
| **Regras** | o mouse só gira a vista |
| **Galho** | clique em um galho para escolher; arraste os pontos amarelos para curvar; `Del` esconde o galho e tudo o que cresce nele |
| **Desenhar** | aperte sobre a casca e puxe: um galho novo cresce pela linha que você desenha |

## Os números de um galho {#numbers}

Com um galho escolhido, **Propriedades** ganha uma aba para ele: **Lugar no galho pai** (0 = base, 1 = ponta), **Girar em volta**, **Inclinar**, **Comprimento** e **Grossura** (vezes o que as regras deram). Cada número mudado pode voltar à regra sozinho.

**Edições à mão** mostra quantas existem na árvore, e **Desfazer todas** remove todas.

## O que acontece quando as regras mudam {#rules}

- Folhas e ramos que crescem depois acompanham o galho editado.
- Uma edição pertence a um galho de um node. Mudar outro node não a perde.
- Se as regras não geram mais aquele galho (menos galhos, por exemplo), a edição espera. Ela volta a valer se o galho voltar.
- Outra semente dá outra árvore: as edições ficam nos galhos de mesmo número, que podem estar em outro lugar.

As edições funcionam nos nodes **Tronco**, **Galhos**, **Colonização do espaço** e **Sistema-L**. Elas são salvas no projeto, e a linha de comando e o servidor MCP também as usam.

## Solução de problemas

| O que você vê | Por quê | Solução |
| --- | --- | --- |
| O mouse só gira a vista | A ferramenta ativa é **Regras** | Escolha **Galho** ou **Desenhar** |
| Uma edição sumiu | As regras não geram mais aquele galho | Traga o galho de volta: a edição espera por ele |
| As edições foram para outros galhos | A semente mudou | Volte para a **Semente** antiga, ou desfaça as edições |

## Relacionados

- [Moldar uma árvore à mão e recortar as folhas](../tutorials/5-shape-by-hand.md)
- [Tronco e galhos](trunk-and-branches.md)
