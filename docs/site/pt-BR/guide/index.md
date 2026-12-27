# O que é o AskrGarden

O AskrGarden cria árvores, arbustos e grama em 3D para jogos e para render. Você descreve uma árvore como um **grafo de nodes**: um tronco, um ou mais níveis de galhos, folhas, as malhas que transformam tudo isso em triângulos, materiais PBR e uma saída. O AskrGarden gera a árvore a partir desse grafo e a grava nos formatos que as engines de jogos leem.

![O editor com uma árvore, seu grafo e suas propriedades](/images/editor.png)

AskrGarden é o nome do produto; a linha de comando dele é o `askrgarden-cli` (`askrgarden-cli export`). Os arquivos de projeto mantêm o nome curto **treegen**: `oak.askrgarden`.

## TL;DR

1. Descreva a árvore como um grafo: tronco, galhos, folhas, malhas, materiais e uma saída.
2. Comece de uma das 47 árvores prontas e mude o que quiser: veja [Sua primeira árvore](./first-tree).
3. Use o editor para ver e ajustar, e a linha de comando para scripts. Os dois dão os mesmos bytes.
4. Exporte para GLB, glTF, FBX, OBJ ou USD, com LODs, dados de vento e um impostor para a engine.

## O que você recebe {#what-you-get}

- **Um editor local** no navegador (ou em uma janela própria): o grafo, um preview 3D ao vivo e as propriedades do node selecionado, com a explicação de cada campo em português ou inglês.
- **Uma linha de comando** que faz tudo o que o editor faz, para scripts de build e trabalho em lote.
- **Exportações** para GLB/glTF, FBX, OBJ e USD, com as texturas gravadas ao lado do modelo.
- **Dados para engine**: vários níveis de detalhe (LODs), dados de vento em canais de vértice que um shader pode ler e um **impostor** octaédrico para árvores distantes.
- **47 árvores prontas** para começar: 5 predefinições e uma biblioteca de espécies com 41 árvores, palmeiras e arbustos.

## Como funciona, em uma imagem {#how-it-works}

```text
  oak.askrgarden  ──►  treegen core (Python)  ──►  GLB · glTF · FBX · OBJ · USD
  (the graph)             builds the skeleton,         + textures, LODs, wind data,
                          the meshes, the LODs         impostor, _export.json
        ▲                         ▲
        │                         │
   editor (browser)          command line
```

Todo front end chama o mesmo núcleo. O editor nunca gera geometria por conta própria: ele pede ao núcleo e mostra o resultado. Por isso uma exportação do editor e o `askrgarden-cli export` no mesmo arquivo dão os mesmos bytes.

## Três ideias para guardar {#three-ideas}

1. **O mesmo arquivo sempre gera a mesma árvore.** O acaso vem só da semente do projeto e de um fluxo por node. Mude a semente para obter uma árvore irmã com o mesmo caráter.
2. **Todo gerador cria caules.** Tronco, galhos e colonização do espaço adicionam caules a um mesmo **esqueleto**. A geração de malha, os LODs, os dados de vento e a exportação não se importam com qual node criou um caule.
3. **Metros, +Y para cima.** As árvores crescem a partir da origem ao longo de +Y. Cada gravador converte para o que seu formato espera.

## Para onde ir depois {#next}

| Você quer… | Leia |
| --- | --- |
| Instalar e abrir o editor | [Instalar e executar](./install) |
| Montar uma árvore a partir de um modelo, passo a passo | [Sua primeira árvore](./first-tree) |
| Seguir um exemplo completo | [Tutoriais](../tutorials/1-autumn-oak) |
| Conhecer os painéis do editor | [Tour pelo editor](./editor-tour) |
| Entender nodes, ligações e valores variáveis | [Como o grafo funciona](../building/graph) |
| Levar a árvore para Unity, Unreal ou Godot | [Formatos comparados](../export/) e [Engines](../engines/unity) |
| Consultar um node ou um parâmetro | [Referência de nodes](../reference/nodes) |

## Relacionados

- [Sua primeira árvore](first-tree.md)
- [Como o grafo funciona](../building/graph.md)
- [Formatos comparados](../export/index.md)
- [Limitações e roadmap](../limitations.md)
