# Tronco e galhos

A maioria das árvores é um **Tronco** e dois ou três nodes **Galhos** em cadeia. Esta página mostra, com imagens, o que os principais campos fazem. Todos os campos estão listados na [referência dos nodes](../nodes/trunk.md).

Todas as imagens desta página são a predefinição `broadleaf` com um campo alterado, geradas com a mesma câmera.

## TL;DR

1. Ajuste **Altura** e **Raio da base** em **Tronco**. Aumente **Caules** para um arbusto.
2. Encadeie dois ou três nodes **Galhos**: galhos principais, galhos e ramos finos.
3. Dê forma à copa com uma curva em **Comprimento do pai**: descendente para um cone, ascendente para um vaso.
4. Ajuste o **Ângulo**, e depois **Curvar para cima** ou **Gravidade** para o jeito da árvore.
5. Termine com uma **Regra do raio** para uma espessura natural.

## Tronco {#trunk}

O tronco cria caules de nível 0 que começam no chão (a origem) e crescem para cima, no eixo +Y.

| Campo | Chave | O que faz |
| --- | --- | --- |
| **Caules** | `count` | quantos caules nascem do chão (1 a 12) |
| **Altura** | `length` | comprimento de cada caule, em metros (aceita variação) |
| **Raio da base** / **Raio da ponta** | `base_radius`, `tip_radius_ratio` | raio no chão; raio no topo como fração da base |
| **Inclinação** / **Direção da inclinação** | `lean_angle`, `lean_direction` | inclinação em relação à vertical e sua direção na bússola, em graus |
| **Ondulação** / **Frequência da ondulação** | `wobble`, `wobble_frequency` | quanto o caule se desvia para o lado e quantas ondas por metro |
| **Alargamento da raiz** / **Altura do alargamento** | `flare`, `flare_height` | raio extra na base (0,6 = 60 % mais largo), diminuindo ao longo dessa altura |
| **Afastamento** / **Ângulo de abertura** | `spread`, `spread_angle` | com vários caules: distância de cada base ao centro e inclinação extra para fora |

### Inclinação {#lean}

![Inclinação 0°, 12° e 25°](/images/renders/trunk-lean.png)

### Vários caules {#count}

**Caules** acima de 1 cria uma árvore de vários troncos ou um arbusto. **Afastamento** separa as bases e **Ângulo de abertura** as abre para fora.

![Caules 1, 3 e 5](/images/renders/trunk-count.png)

### Ondulação {#wobble}

![Ondulação 0, 0,15 e 0,4](/images/renders/trunk-wobble.png)

## Galhos {#branches}

Um node Galhos cria caules filhos nos caules do node anterior. Encadeie dois ou três para ter galhos grossos, galhos e ramos finos.

| Campo | Chave | O que faz |
| --- | --- | --- |
| **Nascer em** | `select` | quais caules recebem filhos (padrão: o nível mais novo) |
| **Disposição** | `placement` | `spiral` (ângulo áureo), `alternate`, `opposite` (pares), `whorled` (anéis de **Por anel**), `random` |
| **Quantidade** / **Densidade** | `count`, `density` | filhos por caule pai, ou por metro de pai quando a densidade é maior que 0 |
| **Início** / **Fim** | `range_start`, `range_end` | a parte do pai que carrega filhos, 0 = base, 1 = ponta |
| **Ângulo** | `angle` | ângulo entre filho e pai, em graus |
| **Comprimento** / **Comprimento do pai** | `length`, `length_of_parent` | o comprimento do filho: metros mais uma fração do comprimento do pai |
| **Menor perto da ponta** | `limit_to_parent_rest` | filhos perto da ponta nunca passam da parte do pai que está acima deles |
| **Proporção do raio** / **Raio da ponta** | `radius_ratio`, `tip_radius_ratio` | raio da base do filho como fração do raio do pai naquele ponto; ponta como fração da base |
| **Curvar para cima** / **Gravidade** | `up_bend`, `gravity` | curvatura total em direção ao céu, ou ao chão, ao longo do filho, em graus |

**Quantidade**, **Ângulo**, **Comprimento**, **Comprimento do pai**, **Curvar para cima** e **Gravidade** aceitam variação ou curva ([Números que variam](./graph#varying)).

### Ângulo {#angle}

![Ângulo do galho 30°, 55° e 85°](/images/renders/branch-angle.png)

A predefinição `broadleaf` usa uma curva: 70° na base do tronco e 35° no topo, então os galhos baixos se abrem e os altos sobem.

### Quantidade {#count-branches}

![Galhos por tronco: 5, 12 e 24](/images/renders/branch-count.png)

### Gravidade {#gravity}

**Gravidade** curva cada filho em direção ao chão ao longo do seu comprimento; **Curvar para cima**, em direção ao céu. Gravidade forte no último nível cria ramos pendentes (bétula, salgueiro-chorão).

![Gravidade do galho 0°, 20° e 45°](/images/renders/branch-gravity.png)

### Comprimento ao longo do pai {#length}

Uma curva em **Comprimento do pai** sobre `along_parent` define o contorno da copa. Mais longo na base e mais curto no topo dá um cone (um abeto); o inverso dá um vaso aberto.

![Comprimento do pai: curva descendente, fixo 0,5, curva ascendente](/images/renders/branch-length-curve.png)

### Espaço em volta {#room}

**Espaço em volta** tira galhos que entrariam em outro: 0,1 deixa 10 cm entre as cascas. O galho mais grosso fica. Para trazer um de volta, escolha-o com a [ferramenta Galho](./hand-editing).

## Espessura: a regra do raio {#radius-rule}

Um node **Regra do raio** depois dos galhos refaz todos os raios das pontas até a raiz com o pipe model (modelo do tubo): o raio de um pai elevado a *e* é igual à soma dos raios dos filhos elevados à mesma potência. **Expoente** 2 é a regra de da Vinci; entre 2 e 3 na prática; mais alto deixa os pais mais finos. Ele também define o menor raio de ponta e o alargamento da raiz.

![Expoente da regra do raio 2,0, 2,3 e 3,0](/images/renders/radius-exponent.png)

## Dicas {#tips}

- Projete do contorno para dentro: primeiro a altura do tronco e a curva de comprimento dos galhos, por último os ramos finos e as folhas.
- Deixe **Nascer em** no nível mais novo, a menos que você queira, por exemplo, folhas em todos os níveis.
- Para copas largas e bifurcadas, use o node `stem_fork`, ou vários níveis de galhos com poucos galhos primários longos (veja `english_oak` na [biblioteca de espécies](../guide/library)).

## Solução de problemas

| O que você vê | Por quê | Solução |
| --- | --- | --- |
| Galhos nascem do chão ou muito baixo no tronco | O **Início** está perto demais de 0 | Aumente: 0 é a base, 1 é a ponta |
| **Quantidade** não faz nada | A **Densidade** está acima de 0 e toma o lugar dela | Ponha a **Densidade** em 0 |
| Galhos atravessam uns aos outros | Nada os mantém afastados | Aumente **Espaço em volta**; 0.1 deixa 10 cm entre as cascas |
| O topo parece largo demais | Os galhos perto da ponta são longos | Ligue **Menor perto da ponta**, ou use uma curva descendente |

## Relacionados

- [Tronco](../nodes/trunk.md)
- [Galhos](../nodes/branches.md)
- [Regra do raio](../nodes/radius-rule.md)
- [Copas que preenchem uma forma](crown-shapes.md)
- [Editar galhos um a um](hand-editing.md)
