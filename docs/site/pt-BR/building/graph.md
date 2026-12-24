# Como o grafo funciona

Uma árvore no AskrGarden é um **grafo**: caixas (nodes) ligadas por links. Cada node faz um trabalho. Os links levam
o que um node gerou para o próximo. O node **Saída da árvore** no fim é o que é gerado e exportado.

## Nodes e famílias {#families}

| Família | Nodes | Função |
| --- | --- | --- |
| Geradores | [Tronco](../reference/nodes#trunk), [Galhos](../reference/nodes#branches), [Colonização do espaço](../reference/nodes#space_colonization), [Volume](../reference/nodes#volume_shape) | criam caules |
| Modificadores | [Curvar](../reference/nodes#bend), [Podar](../reference/nodes#prune), [Regra do raio](../reference/nodes#radius_rule), [Ondular](../reference/nodes#wobble), [Idade](../reference/nodes#age) | alteram caules que já existem |
| Folhagem | [Folhas](../reference/nodes#leaves) | colocam cartões de folha nos caules |
| Malhas | [Malha da casca](../reference/nodes#bark_mesher), [Malha das folhas](../reference/nodes#leaf_mesher), [Malha importada](../reference/nodes#mesh_input) | transformam caules e folhas em triângulos, ou trazem um arquivo de malha |
| Materiais | [Material PBR](../reference/nodes#pbr_material) | texturas e cores |
| Saída | [Saída da árvore](../reference/nodes#tree_output) | LODs, dados de vento, impostor, configurações de exportação; um por grafo |

## O que viaja em um link {#value-types}

Um link leva um **tipo** de valor, e as portas são coloridas por tipo. Você não consegue ligar uma saída de esqueleto
a uma entrada de material: o editor recusa enquanto você arrasta.

| Tipo | O que é |
| --- | --- |
| `skeleton` | todos os caules até aqui: uma linha com um raio em cada ponto, o caule pai, o nível e onde ele começa no pai |
| `foliage` | posições das folhas: posição, orientação, tamanho, variante do atlas |
| `volume` | uma forma fechada: elipsoide, cone, cilindro, caixa ou um perfil |
| `mesh` | triângulos com normais, UVs, dados de vento e um material |
| `material` | um material PBR |

Uma porta desenhada como **quadrado** aceita vários links (as malhas da Saída da árvore). Uma entrada redonda guarda
só o link mais novo.

## O esqueleto cresce da esquerda para a direita {#skeleton}

O esqueleto é **cumulativo**. Cada gerador recebe os caules feitos até ali e devolve esses caules com os seus novos
caules somados. Uma cadeia se lê como a árvore:

```text
Trunk ──► Branches "boughs" ──► Branches "twigs" ──► Radius rule ──► (meshers)
level 0      level 1               level 2
```

Por padrão cada gerador nasce no **nível mais novo** (os ramos finos nascem nos galhos grossos, não no tronco). Mude
**Nascer em** (`select`) para nascer em todos os caules, em todos menos o tronco, ou em um nível.

Como todo gerador cria o mesmo tipo de caule, o resto do pipeline nunca precisa saber qual node criou um caule. Uma
copa gerada por colonização do espaço recebe a mesma casca, os mesmos LODs e os mesmos dados de vento que galhos
colocados à mão.

## Números que variam {#varying}

Muitos campos numéricos aparecem na referência como *aceita ± variação ou uma curva*. No painel Propriedades eles têm
um seletor de modo com três formas:

| Modo | No arquivo | Significado |
| --- | --- | --- |
| **Fixo** | `0.5` | o mesmo valor em todo lugar |
| **± variação** | `{"value": 0.5, "variance": 0.1}` | um valor aleatório entre 0,4 e 0,6, sorteado por caule a partir da sequência aleatória do próprio node |
| **Curva** | `{"curve": [[0, 1.0], [0.6, 0.7], [1, 0.2]], "domain": "along_parent"}` | o valor segue uma curva; também pode ter variação |

O **domínio** de uma curva (**Ao longo de** no editor) diz o que o eixo de 0 a 1 significa:

| Domínio | Palavra no editor | 0 → 1 significa |
| --- | --- | --- |
| `along_parent` | pai | onde o filho nasce no pai, da base à ponta |
| `along_stem` | caule | a posição ao longo do próprio caule |
| `level` | nível | o nível da hierarquia |

No widget de curva, arraste os pontos, dê duplo clique para adicionar um e clique com o botão direito para remover.

Esse único mecanismo cobre muitas necessidades clássicas. "Os galhos são mais longos na base e mais curtos no topo" é
uma curva de `length_of_parent` ao longo do pai; "os galhos nascem inclinados e vão se nivelando" é uma curva de
`angle`.

![Comprimento do galho ao longo do tronco: uma curva descendente (cone), um valor fixo, uma curva ascendente](/images/renders/branch-length-curve.png)

## Sementes e novos sorteios {#seeds}

O projeto tem uma **semente** (**Propriedades → Árvore**). Cada node tira seus números aleatórios de uma sequência própria,
feita a partir da semente e do id do node. Duas consequências:

- Mudar a semente do projeto dá uma árvore irmã: mesmo jeito, detalhes diferentes.
- Mudar um node sorteia de novo só esse node e o que vem depois dele. **Sortear de novo** em um node muda só a
  sequência desse node (`seed_offset`), deixando o resto da árvore como estava.

## Quando a árvore é gerada de novo {#rebuild}

Cada edição envia o documento ao núcleo, depois de uma espera curta (Preferências → *Espera antes de regenerar*). O
núcleo guarda um cache por node, então só o node alterado e o que depende dele são calculados de novo. Enquanto uma
geração roda, a barra de progresso se move, os links que chegam à saída são animados e cada preview mostra um
indicador de carregamento.

## Nodes soltos não quebram a árvore {#detached}

Um node que não está ligado à Saída da árvore, direta ou indiretamente, ganha uma **borda amarela tracejada**. Os
problemas dele são **avisos** ("não está ligado à saída"), não erros, então você pode montar uma parte nova do grafo
ao lado de uma árvore que funciona e ligá-la quando estiver pronta. Erros que bloqueiam em nodes ligados ganham uma
**borda vermelha**, aparecem em **Problemas** e impedem salvar até serem corrigidos.
