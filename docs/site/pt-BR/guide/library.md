# Galeria e biblioteca de espécies

## A galeria {#gallery}

`Ctrl+O` (**Arquivo → Abrir projeto…**) abre a galeria: um navegador de arquivos para as suas árvores.

![A galeria, com pastas à esquerda e uma miniatura de cada árvore](/images/gallery.png)

- **Esquerda:** a árvore de pastas da sua biblioteca (todos os projetos, recentes e **Exemplos**, as árvores que
  acompanham o programa), cada pasta com sua contagem, e **Abrir do computador** para qualquer `.treegen.json` em
  outro lugar.
- **Direita:** um cartão por árvore com miniatura, nome, espécie e pasta. Grade ou lista, tamanho das miniaturas,
  ordenação por nome, data ou pasta, e uma caixa de busca.
- **O menu de um cartão:** renomear, duplicar, mover para outra pasta, apagar. As árvores apagadas vão para `.trash`
  na biblioteca, não somem de vez. Você também pode criar pastas.
- Dê duplo clique em um cartão (ou pressione `Enter`) para abri-lo.

Os **Exemplos** são somente leitura. Abra um, mude-o, e **Salvar** pergunta onde colocar a sua própria cópia; as
texturas dele são copiadas junto.

## Modelos {#templates}

A aba **Modelos** começa uma árvore nova a partir de uma predefinição, agrupada por categoria, cada uma com sua
própria miniatura. Pela linha de comando, `askrgarden-cli new <arquivo> --preset <id>` faz o mesmo.

![As cinco predefinições base: broadleaf, conifer, birch, bush, colonized](/images/renders/presets.png)

| Predefinição | O que é | Triângulos do LOD0 |
| --- | --- | --- |
| `broadleaf` | árvore decídua, cerca de 9 m, copa aberta | cerca de 12k |
| `conifer` | parecida com um abeto, galhos em anéis, agulhas em cartões cruzados, cerca de 13 m | cerca de 17,5k |
| `birch` | esguia, casca clara, copa leve com ramos pendentes, cerca de 10,5 m | cerca de 12,5k |
| `bush` | seis caules saindo do chão, folhas pequenas e densas, cerca de 2 m | cerca de 5k |
| `colonized` | copa gerada por colonização do espaço dentro de um elipsoide | cerca de 18k |

## A biblioteca de espécies {#species}

Mais 41 árvores, palmeiras e arbustos, de uma bola de buxo de 1 m a uma sequoia de 75 m (3k a 100k triângulos no
LOD0). Cada uma é feita só com os mesmos nodes que você pode editar, com tamanhos tirados de referências botânicas.
Como modelos, vêm com cores lisas; `samples/library/<categoria>/` guarda as mesmas árvores com texturas PBR de casca
e folha, que você abre em **Exemplos** na galeria.

![Algumas árvores da biblioteca de espécies](/images/species.jpg)

| Categoria | Espécies (ids das predefinições) |
| --- | --- |
| Folhosas | `english_oak`, `mango`, `strangler_fig`, `baobab`, `jacaranda`, `yellow_ipe`, `acacia_umbrella`, `maple_autumn`, `cherry_blossom`, `weeping_willow`, `lombardy_poplar`, `silver_birch`, `olive`, `beech`, `rubber_tree_kapok`, `embauba`, `jabuticaba`, `eucalyptus` |
| Coníferas | `norway_spruce`, `scots_pine`, `italian_stone_pine`, `italian_cypress`, `giant_sequoia`, `araucaria`, `cedar_of_lebanon`, `larch` |
| Palmeiras | `coconut_palm`, `royal_palm`, `date_palm_small` |
| Pântano e árvores mortas | `bald_cypress`, `mangrove`, `dead_snag` |
| Arbustos e topiaria | `round_boxwood_ball`, `square_hedge_block`, `cone_topiary`, `spiral_or_cloud_topiary`, `wild_bush`, `bamboo_clump` |
| Formas exóticas | `dragon_tree`, `banana_plant`, `joshua_tree` |

### Aprenda com uma espécie {#learn}

Cada espécie é uma boa lição sobre uma ideia. Abra uma e olhe o grafo dela:

| Espécie | A ideia a observar |
| --- | --- |
| `lombardy_poplar` | 50 galhos em ângulo estreito (12–24°) formam uma coluna |
| `weeping_willow` | um terceiro nível de galhos com gravidade forte e um node **Curvar** fazem chicotes pendentes |
| `mango`, `acacia_umbrella` | poucos galhos mestres e depois **Colonização do espaço** dentro de um volume |
| `round_boxwood_ball`, `cone_topiary` | colonização mais **Podar** ao volume: uma forma aparada |
| `baobab` | um tronco muito grosso com proporção de ponta alta: uma garrafa |
| `bald_cypress` | um segundo node **Tronco** faz os joelhos em volta da base |
| `coconut_palm` | um **Curvar** no tronco e fileiras de cartões de fronde |

### Concessões conhecidas {#compromises}

Algumas formas são aproximações, porque um node de que elas precisariam ainda não existe:

- A **araucária** parece mais uma copa em tufo sobre um mastro nu do que um candelabro de topo plano.
- Os **contrafortes da sumaúma** são um alargamento cônico alto; aletas em forma de tábua exigem um tronco não
  redondo.
- As **raízes-escora do mangue**, os **joelhos do cipreste-calvo** e algumas raízes aéreas da **figueira-mata-pau**
  são aproximadas.
- A **topiaria em nuvem** é feita de almofadas empilhadas, não de uma espiral.
- O **salgueiro-chorão** é pesado (cerca de 100k triângulos) e as topiarias levam alguns segundos para serem
  geradas.
