# Nodes

Cada node do AskrGarden tem a sua página, com o que recebe, o que entrega e todos os ajustes. Os nomes são os que o editor mostra.

## TL;DR

1. Encontre o node pela família nas tabelas abaixo, ou pelo nome na busca.
2. Leia o **TL;DR** da página dele para ver as ligações comuns e os primeiros ajustes a mudar.
3. No editor, clique no botão de informação ao lado de um campo para ler a mesma explicação.
4. Em um terminal, rode `askrgarden-cli nodes -v --lang pt` para a mesma lista.

## Crescimento {#generators}

| Node | O que faz |
| --- | --- |
| [Tronco](./trunk.md) | Cria os caules que saem do chão (um tronco ou vários). |
| [Galhos](./branches.md) | Cria caules filhos nos caules escolhidos: posição, ângulo, comprimento e raio podem variar ao longo do pai. |
| [Colonização do espaço](./space-colonization.md) | Faz galhos crescerem em direção a pontos espalhados num volume, disputando espaço (Runions et al. 2007). |
| [Sistema-L](./lsystem.md) | Cresce uma planta ramificada a partir de um sistema de Lindenmayer (L-system) com tartaruga: samambaias, arbustos e árvores ramificadas. Símbolos: F/G desenham um passo, f anda sem desenhar, + - giram, & ^ inclinam, / \ rolam, \| vira 180°, [ ] iniciam e terminam um ramo; outras letras são ignoradas. Baseado em Prusinkiewicz & Lindenmayer, The Algorithmic Beauty of Plants (1990). |
| [Volume](./volume-shape.md) | Uma forma fechada usada pela colonização do espaço (onde galhos podem crescer) e pela poda. |

## Forças e forma {#modifiers}

| Node | O que faz |
| --- | --- |
| [Curvar](./bend.md) | Curva os caules escolhidos em direção a uma direção, mais nas pontas. |
| [Podar](./prune.md) | Remove caules (e tudo que cresce neles) por nível, espessura, sorte ou volume. |
| [Regra do raio](./radius-rule.md) | Recalcula todos os raios das pontas para a base com o modelo de tubos, para o pai ter a grossura que os filhos pedem. |
| [Ondular](./wobble.md) | Adiciona ondas suaves e aleatórias aos caules escolhidos. |
| [Bifurcação do caule](./stem-fork.md) | Corta os caules escolhidos e divide cada um em vários ramos principais de mesma força, que começam com grossura contínua (carvalhos, figueiras, acácias, mangueira). |
| [Idade](./age.md) | A mesma árvore quando era mais nova: mais baixa e fina, sem os galhos que ainda não nasceram. Coloque depois dos últimos galhos e antes das folhas. |
| [Força](./force.md) | Algo fora da árvore que puxa os caules escolhidos enquanto crescem, passo a passo. Encadeie vários para uma forma mais complexa. |

## Folhagem {#foliage}

| Node | O que faz |
| --- | --- |
| [Folhas](./leaves.md) | Coloca cartões de folha nos caules escolhidos. |
| [Frondes](./fronds.md) | Coloca cartões de folíolos em pares ao longo dos caules escolhidos (pairs) ou um cartão inteiro por caule esticado e curvado ao longo dele (spine), como uma folha de palmeira, samambaia ou grama. |
| [Barbatanas](./fins.md) | Coloca cartões planos em forma de barbatana ao longo dos caules escolhidos, abraçando e saindo em volta deles (troncos de palmeira, franjas). |
| [Decalques](./decals.md) | Coloca cartões de mancha na casca dos caules escolhidos (musgo, líquen, casca quebrada), tangentes à superfície e com a normal apontando para fora. |

## Malha e detalhe {#meshers}

| Node | O que faz |
| --- | --- |
| [Malha da casca](./bark-mesher.md) | Transforma caules em tubos de casca com UV repetida (ladrilhos inteiros em volta, comprimento real ao longo). |
| [Malha das folhas](./leaf-mesher.md) | Transforma as posições de folha em cartões (quads, quads cruzados ou um cartão próprio). |
| [Malha importada](./mesh-input.md) | Lê uma malha GLB, glTF, OBJ ou FBX: um cartão de folha próprio, um fruto ou uma referência. |
| [Topo](./cap.md) | Fecha e alarga as pontas dos caules escolhidos com uma pequena cúpula (colar opcional abaixo da borda). |
| [Nós](./knots.md) | Adiciona protuberâncias e nós aos caules escolhidos. |

## Materiais {#materials}

| Node | O que faz |
| --- | --- |
| [Material PBR](./pbr-material.md) | Texturas e fatores de um material (casca ou folhas). Pode ser preenchido por um manifesto do PBRGenerator. |

## Saída {#output}

| Node | O que faz |
| --- | --- |
| [Saída da árvore](./tree-output.md) | O que é gerado e exportado: as malhas, a cadeia de LODs, os dados de vento e o impostor. |

## Relacionados

- [Como o grafo funciona](../building/graph.md)
- [Formato do arquivo de projeto](../reference/file-format.md)
- [Linha de comando](../reference/cli.md)
