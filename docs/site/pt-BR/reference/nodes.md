---
title: Referência dos nodes
---

# Referência dos nodes

::: info
Esta página é gerada a partir do registro de nodes por `scripts/docs_nodes.py`. O editor mostra os mesmos nomes e explicações no painel Propriedades (o botão de informação ao lado de cada campo) e na dica de cada node no painel Nodes. Na linha de comando: `askrgarden-cli nodes -v --lang pt` ou `askrgarden-cli nodes --json`.
:::

Cada node abaixo lista as suas portas (o que recebe e o que entrega) e os seus parâmetros. O nome do parâmetro em negrito é o que o editor mostra; a chave em código é o que o arquivo `.askrgarden` guarda.

## Tipos de valor nas ligações {#value-types}

Uma ligação leva um tipo de valor. O editor pinta cada porta pela cor do seu tipo e recusa ligar tipos diferentes.

| Tipo | Cor da porta | O que leva |
| --- | --- | --- |
| `skeleton` | <span style="display:inline-block;width:.9em;height:.9em;border-radius:50%;background:#c9915a"></span> `#c9915a` | Todos os caules até aqui: linhas com um raio por ponto, o caule pai, o nível e onde cada caule começa no pai. |
| `foliage` | <span style="display:inline-block;width:.9em;height:.9em;border-radius:50%;background:#6fbf4a"></span> `#6fbf4a` | Posições das folhas: posição, orientação, tamanho, variante do atlas e caule pai. |
| `volume` | <span style="display:inline-block;width:.9em;height:.9em;border-radius:50%;background:#8f7fd6"></span> `#8f7fd6` | Uma forma fechada (elipsoide, cone, cilindro, caixa, perfil) onde a copa cresce ou contra a qual é podada. |
| `mesh` | <span style="display:inline-block;width:.9em;height:.9em;border-radius:50%;background:#4fa3d9"></span> `#4fa3d9` | Triângulos com normais, tangentes, UVs, dados de vento e um material. |
| `material` | <span style="display:inline-block;width:.9em;height:.9em;border-radius:50%;background:#d9c24f"></span> `#d9c24f` | Um material PBR: texturas, fatores, modo de transparência e regras de UV. |

## Geradores {#generators}

### Tronco {#trunk}

`trunk` · Categoria: Geradores

Cria os caules que saem do chão (um tronco ou vários).

**Portas**

| Porta | Sentido | Tipo | O que faz |
| --- | --- | --- | --- |
| `skeleton` | saída | `skeleton` | Os caules do tronco. |

**Parâmetros**

| Parâmetro | Tipo | Padrão | Faixa / opções | Grupo | O que faz |
| --- | --- | --- | --- | --- | --- |
| **Disposição** `placement` | `enum` | `"ring"` | `ring`, `saved` | Principal | ring = em volta do centro; saved = onde estavam no arquivo importado. |
| **Caules** `count` | `int` | `1` | `1 … 12` | Principal | Quantos caules saem do chão. |
| **Altura** `length` | `float` (aceita ± variação ou curva) | `8` | `0.1 … 80` | Principal | Comprimento de cada caule em metros. |
| **Raio da base** `base_radius` | `float` (aceita ± variação ou curva) | `0.25` | `0.005 … 4` | Principal | Raio junto ao chão, em metros. |
| **Raio da ponta** `tip_radius_ratio` | `float` | `0.15` | `0 … 1` | Principal | Raio no topo como fração do raio da base. |
| **Perfil do raio** `radius_profile` | `list` | `[]` | — | Principal | Pontos [posição 0-1, multiplicador] que moldam o raio da base ao longo do caule; vazio = afina reto até o raio da ponta. |
| **Curtos não afinam** `stubby` | `float` | `0` | `0 … 10` | Avançado | Acima de 0, caules curtos para o próprio raio perdem menos dele até a ponta; 1 = efeito completo. Precisa de um perfil do raio. |
| **Segmentos** `segments` | `int` | `16` | `2 … 200` | Principal | Pontos ao longo do caule; mais pontos seguem melhor as curvas. |
| **Inclinação** `lean_angle` | `float` (aceita ± variação ou curva) | `0` | `0 … 80` | Principal | Inclinação em relação à vertical, em graus. |
| **Direção da inclinação** `lean_direction` | `float` | `0` | `-360 … 360` | Principal | Direção da inclinação na bússola, em graus. |
| **Ondulação** `wobble` | `float` | `0.08` | `0 … 1` | Principal | Quanto o caule ondula para os lados. |
| **Frequência da ondulação** `wobble_frequency` | `float` | `0.25` | `0 … 5` | Principal | Ondas de ondulação por metro. |
| **Alargamento da raiz** `flare` | `float` | `0.6` | `0 … 4` | Principal | Raio extra bem na base (0,6 = 60% mais largo). |
| **Altura do alargamento** `flare_height` | `float` | `0.6` | `0.01 … 10` | Principal | Altura em metros em que o alargamento some. |
| **Afastamento** `spread` | `float` | `0.3` | `0 … 10` | Vários troncos | Com vários caules: distância de cada base até o centro, em metros. |
| **Ângulo de abertura** `spread_angle` | `float` | `12` | `0 … 80` | Vários troncos | Com vários caules: inclinação extra para fora, em graus. |
| **Posições salvas** `saved` | `list` | `[]` | — | Avançado | Pontos de encaixe guardados de um arquivo importado, usados quando a disposição é saved: pai, depois x, y, z em metros. |
| **Sorteios salvos** `saved_draws` | `list` | `[]` | — | Avançado | Números sorteados pelo programa de onde veio o arquivo, usados quando a disposição é saved: o nome de um parâmetro, depois um número de 0 a 1 por linha salva, no lugar dos sorteios do próprio nó. |
| **Edições à mão** `edits` | `list` | `[]` | — | Avançado | Galhos movidos, escondidos ou desenhados à mão na vista 3D, um por linha; as regras fazem o resto. |
| **Sortear de novo** `seed_offset` | `int` | `0` | `0 … 1000000` | Avançado | Muda só o sorteio deste node; os outros nodes mantêm o resultado. |

### Galhos {#branches}

`branches` · Categoria: Geradores

Cria caules filhos nos caules escolhidos: posição, ângulo, comprimento e raio podem variar ao longo do pai.

**Portas**

| Porta | Sentido | Tipo | O que faz |
| --- | --- | --- | --- |
| `parent` | entrada | `skeleton` | Caules onde os galhos nascem. |
| `skeleton` | saída | `skeleton` | A entrada mais os caules novos. |

**Parâmetros**

| Parâmetro | Tipo | Padrão | Faixa / opções | Grupo | O que faz |
| --- | --- | --- | --- | --- | --- |
| **Nascer em** `select` | `enum` | `"newest_level"` | `newest_level`, `all`, `not_trunk`, `level_0`, `level_1`, `level_2`, `level_3`, `level_4` | Principal | Quais caules recebem filhos (padrão: o nível mais novo). |
| **Nó de origem** `source_node` | `string` | `""` | — | Principal | Nasce só em caules criados por este nó; vazio = qualquer um. |
| **Disposição** `placement` | `enum` | `"spiral"` | `spiral`, `alternate`, `opposite`, `whorled`, `random`, `saved` | Principal | spiral = ângulo áureo; alternate = alternado; opposite = pares; whorled = anéis; random = aleatório; saved = como no arquivo importado. |
| **Quantidade** `count` | `float` (aceita ± variação ou curva) | `12` | `0 … 500` | Principal | Filhos por caule pai (usado quando a densidade é 0). |
| **Densidade** `density` | `float` | `0` | `0 … 200` | Principal | Filhos por metro do pai; substitui a quantidade quando maior que 0. |
| **Por anel** `per_whorl` | `int` | `3` | `2 … 12` | Principal | Filhos por anel quando a disposição é whorled. |
| **Início** `range_start` | `float` | `0.3` | `0 … 1` | Principal | Onde os filhos começam no pai (0 base, 1 ponta). |
| **Fim** `range_end` | `float` | `0.95` | `0 … 1` | Principal | Onde os filhos terminam no pai. |
| **Variação da posição** `position_jitter` | `float` | `0.3` | `0 … 1` | Principal | Deslocamento aleatório de cada filho ao longo do pai. |
| **Ângulo** `angle` | `float` (aceita ± variação ou curva) | `50` | `0 … 180` | Principal | Ângulo entre filho e pai, em graus. |
| **Variação do giro** `roll_jitter` | `float` | `15` | `0 … 180` | Principal | Giro aleatório em volta do pai, em graus. |
| **Comprimento** `length` | `float` (aceita ± variação ou curva) | `0` | `0 … 60` | Principal | Parte absoluta do comprimento do filho, em metros. |
| **Comprimento do pai** `length_of_parent` | `float` (aceita ± variação ou curva) | `0.4` | `0 … 3` | Principal | Parte do comprimento do filho como fração do comprimento do pai. |
| **Menor perto da ponta** `limit_to_parent_rest` | `bool` | `true` | — | Principal | Limita os filhos perto da ponta ao comprimento do pai que sobra acima deles. |
| **Raio da esfera** `ball_radius` | `float` | `0` | `0 … 3` | shape | Acima de 0, os filhos param numa esfera em volta do pai em vez de ter comprimento próprio; fração do comprimento do pai. |
| **Posição da esfera** `ball_position` | `float` | `0.75` | `0 … 1` | shape | Onde fica o centro da esfera no pai (0 base, 1 ponta). |
| **Preenchimento** `ball_fill` | `float` | `1` | `0.05 … 1.5` | shape | Parte do caminho até a esfera que os filhos ocupam; deixe espaço para o que cresce neles. |
| **Proporção do raio** `radius_ratio` | `float` (aceita ± variação ou curva) | `0.55` | `0 … 2` | Principal | Raio da base do filho como fração do raio do pai onde ele nasce. |
| **Raio** `radius` | `float` (aceita ± variação ou curva) | `0` | `0 … 4` | Principal | Parte fixa do raio da base do filho, em metros, somada à proporção. |
| **Raio da ponta** `tip_radius_ratio` | `float` | `0.15` | `0 … 1` | Principal | Raio da ponta do filho como fração do raio da base. |
| **Perfil do raio** `radius_profile` | `list` | `[]` | — | Principal | Pontos [posição 0-1, multiplicador] que moldam o raio da base ao longo do caule; vazio = afina reto até o raio da ponta. |
| **Curtos não afinam** `stubby` | `float` | `0` | `0 … 10` | Avançado | Acima de 0, caules curtos para o próprio raio perdem menos dele até a ponta; 1 = efeito completo. Precisa de um perfil do raio. |
| **Curvar para cima** `up_bend` | `float` (aceita ± variação ou curva) | `15` | `-180 … 180` | Principal | Curvatura total em direção ao céu ao longo do filho, em graus. |
| **Gravidade** `gravity` | `float` (aceita ± variação ou curva) | `10` | `0 … 180` | Principal | Curvatura total em direção ao chão ao longo do filho, em graus. |
| **Ondulação** `wobble` | `float` | `0.12` | `0 … 1` | Principal | Quanto os filhos ondulam para os lados. |
| **Frequência da ondulação** `wobble_frequency` | `float` | `0.8` | `0 … 10` | Principal | Ondas de ondulação por metro. |
| **Segmentos** `segments` | `int` | `8` | `1 … 100` | Principal | Pontos ao longo de cada filho. |
| **Raio mínimo** `min_radius` | `float` | `0` | `0 … 1` | Principal | Filhos mais finos que isso na base não são criados. |
| **Espaço em volta** `clearance` | `float` | `0` | `0 … 2` | Principal | Acima de 0, um galho que chega mais perto que isso de outro fica de fora: fica o mais velho, depois o mais grosso. 0 deixa os galhos se cruzarem. |
| **Bifurcar pontas** `split_tip` | `float` | `0` | `0 … 1` | Principal | Chance de um filho se bifurcar em dois caules curtos na ponta. |
| **Posições salvas** `saved` | `list` | `[]` | — | Avançado | Pontos de encaixe guardados de um arquivo importado, usados quando a disposição é saved: pai, depois x, y, z em metros. |
| **Sorteios salvos** `saved_draws` | `list` | `[]` | — | Avançado | Números sorteados pelo programa de onde veio o arquivo, usados quando a disposição é saved: o nome de um parâmetro, depois um número de 0 a 1 por linha salva, no lugar dos sorteios do próprio nó. |
| **Edições à mão** `edits` | `list` | `[]` | — | Avançado | Galhos movidos, escondidos ou desenhados à mão na vista 3D, um por linha; as regras fazem o resto. |
| **Sortear de novo** `seed_offset` | `int` | `0` | `0 … 1000000` | Avançado | Muda só o sorteio deste node; os outros nodes mantêm o resultado. |

### Colonização do espaço {#space_colonization}

`space_colonization` · Categoria: Geradores

Faz galhos crescerem em direção a pontos espalhados num volume, disputando espaço (Runions et al. 2007).

**Portas**

| Porta | Sentido | Tipo | O que faz |
| --- | --- | --- | --- |
| `skeleton` | entrada | `skeleton` | Caules de onde partir. |
| `volume` | entrada | `volume` | Onde a copa pode crescer. |
| `skeleton` | saída | `skeleton` | A entrada mais os galhos crescidos. |

**Parâmetros**

| Parâmetro | Tipo | Padrão | Faixa / opções | Grupo | O que faz |
| --- | --- | --- | --- | --- | --- |
| **Atratores** `attractors` | `int` | `800` | `10 … 20000` | Principal | Pontos espalhados no volume; mais pontos dão copas mais densas. |
| **Passo** `step` | `float` | `0.3` | `0.02 … 5` | Principal | Comprimento de cada segmento novo (D), em metros. |
| **Raio de influência** `influence_radius` | `float` | `6` | `1 … 50` | Principal | Até onde um atrator puxa, em múltiplos do passo. |
| **Raio de remoção** `kill_radius` | `float` | `1.5` | `0.5 … 20` | Principal | Um atrator tão perto de um galho é consumido, em múltiplos do passo. |
| **Direção preferida** `bias` | `vec3` | `[0.0, 1.0, 0.0]` | — | Principal | Direção somada a cada passo de crescimento. |
| **Força da direção** `bias_strength` | `float` | `0.2` | `0 … 5` | Principal | Peso da direção preferida. |
| **Iterações máximas** `max_iterations` | `int` | `200` | `1 … 5000` | Principal | Limite de passos de crescimento. |
| **Partir de** `start_from` | `enum` | `"newest_level"` | `newest_level`, `all`, `not_trunk`, `level_0`, `level_1`, `level_2`, `level_3`, `level_4` | Principal | Caules cujos pontos podem brotar galhos. |
| **Começar em** `start_at` | `float` | `0.5` | `0 … 1` | Principal | Só pontos acima dessa fração de cada caule de partida podem brotar. |
| **Expoente do tubo** `grow_radius_by` | `float` | `2.3` | `1.5 … 3.5` | Principal | Expoente do modelo de tubos: raio do pai^e = soma dos raios dos filhos^e (2 a 3). |
| **Raio da ponta** `tip_radius` | `float` | `0.008` | `0.0005 … 0.2` | Principal | Raio dos galhos mais finos, em metros. |
| **Edições à mão** `edits` | `list` | `[]` | — | Avançado | Galhos movidos, escondidos ou desenhados à mão na vista 3D, um por linha; as regras fazem o resto. |
| **Sortear de novo** `seed_offset` | `int` | `0` | `0 … 1000000` | Avançado | Muda só o sorteio deste node; os outros nodes mantêm o resultado. |

### Sistema-L {#lsystem}

`lsystem` · Categoria: Geradores

Cresce uma planta ramificada a partir de um sistema de Lindenmayer (L-system) com tartaruga: samambaias, arbustos e árvores ramificadas. Símbolos: F/G desenham um passo, f anda sem desenhar, + - giram, & ^ inclinam, / \ rolam, | vira 180°, [ ] iniciam e terminam um ramo; outras letras são ignoradas. Baseado em Prusinkiewicz & Lindenmayer, The Algorithmic Beauty of Plants (1990).

**Portas**

| Porta | Sentido | Tipo | O que faz |
| --- | --- | --- | --- |
| `skeleton` | saída | `skeleton` | Os caules desenhados pela tartaruga. |

**Parâmetros**

| Parâmetro | Tipo | Padrão | Faixa / opções | Grupo | O que faz |
| --- | --- | --- | --- | --- | --- |
| **Gramática** `grammar` | `enum` | `"binary_tree"` | `binary_tree`, `fern`, `bush`, `custom` | Principal | Gramática pronta (binary_tree, fern, bush) ou custom (usa axioma e regras). |
| **Axioma** `axiom` | `string` | `"F"` | — | Principal | Texto inicial, usado quando a gramática é custom. |
| **Regras** `rules` | `string` | `"F=FF+[+F-F-F]-[-F+F+F]"` | — | Principal | Usado quando a gramática é custom: regras SÍMBOLO=SUBSTITUIÇÃO separadas por quebras de linha ou ponto e vírgula; uma regra posterior para o mesmo símbolo vence. |
| **Iterações** `iterations` | `int` | `3` | `1 … 7` | Principal | Passos de reescrita (vale para gramáticas prontas e custom). |
| **Ângulo** `angle` | `float` | `25` | `5 … 90` | Principal | Ângulo de giro em graus para + - & ^ / \(vale para gramáticas prontas e custom). |
| **Comprimento do passo** `length` | `float` | `0.5` | `0.01 … 5` | Principal | Comprimento de um passo F na profundidade 0, em metros. |
| **Decaimento do comprimento** `length_decay` | `float` | `0.85` | `0.3 … 1` | Principal | Multiplicador do comprimento por profundidade de colchete: comprimento * decaimento^profundidade. |
| **Raio da base** `base_radius` | `float` | `0.03` | `0.001 … 1` | Principal | Raio da base dos caules de nível 0, em metros. |
| **Escala do raio** `radius_scale` | `float` | `0.65` | `0.2 … 1` | Principal | O raio da base de um caule de nível L é base_radius * radius_scale^L (fração do raio da base do nível anterior). |
| **Raio da ponta** `tip_radius_ratio` | `float` | `0.15` | `0 … 1` | Principal | Raio na ponta como fração da base do caule. |
| **Variação do ângulo** `angle_jitter` | `float` | `0` | `0 … 45` | Principal | Graus extras aleatórios de giro por + -, com semente; 0 = L-system puro. |
| **Curvar para cima** `up_bend` | `float` | `0` | `-60 … 60` | Principal | Curvatura total em direção ao céu ao longo de cada caule, em graus; 0 = tartaruga crua. |
| **Ondulação** `wobble` | `float` | `0` | `0 … 1` | Principal | Quanto os caules ondulam para os lados. |
| **Frequência da ondulação** `wobble_frequency` | `float` | `0.8` | `0 … 10` | Principal | Ondas de ondulação por metro. |
| **Edições à mão** `edits` | `list` | `[]` | — | Avançado | Galhos movidos, escondidos ou desenhados à mão na vista 3D, um por linha; as regras fazem o resto. |
| **Sortear de novo** `seed_offset` | `int` | `0` | `0 … 1000000` | Avançado | Muda só o sorteio deste node; os outros nodes mantêm o resultado. |

### Volume {#volume_shape}

`volume_shape` · Categoria: Geradores

Uma forma fechada usada pela colonização do espaço (onde galhos podem crescer) e pela poda.

**Portas**

| Porta | Sentido | Tipo | O que faz |
| --- | --- | --- | --- |
| `volume` | saída | `volume` | A forma. |

**Parâmetros**

| Parâmetro | Tipo | Padrão | Faixa / opções | Grupo | O que faz |
| --- | --- | --- | --- | --- | --- |
| **Forma** `shape` | `enum` | `"ellipsoid"` | `ellipsoid`, `cone`, `cylinder`, `box`, `profile` | Principal | elipsoide, cone, cilindro, caixa, ou perfil (raio por altura). |
| **Tamanho** `size` | `vec3` | `[3.0, 3.0, 3.0]` | — | Principal | Raios (elipsoide), meias medidas (caixa), ou raio, altura, raio (cone, cilindro, perfil). |
| **Centro** `center` | `vec3` | `[0.0, 7.0, 0.0]` | — | Principal | Centro (elipsoide, caixa) ou centro da base (cone, cilindro, perfil), em metros. |
| **Perfil** `profile` | `list` | `[[0, 0.3], [0.4, 1.0], [1, 0.1]]` | — | Principal | Para a forma perfil: pontos [altura 0-1, raio 0-1]. |
| **Sortear de novo** `seed_offset` | `int` | `0` | `0 … 1000000` | Avançado | Muda só o sorteio deste node; os outros nodes mantêm o resultado. |

## Modificadores {#modifiers}

### Curvar {#bend}

`bend` · Categoria: Modificadores

Curva os caules escolhidos em direção a uma direção, mais nas pontas.

**Portas**

| Porta | Sentido | Tipo | O que faz |
| --- | --- | --- | --- |
| `skeleton` | entrada | `skeleton` | Caules a curvar. |
| `skeleton` | saída | `skeleton` | Caules curvados. |

**Parâmetros**

| Parâmetro | Tipo | Padrão | Faixa / opções | Grupo | O que faz |
| --- | --- | --- | --- | --- | --- |
| **Em direção a** `direction` | `enum` | `"gravity"` | `gravity`, `up`, `sun`, `custom` | Principal | gravity (para baixo), up (para cima), sun (para cima e um pouco de lado) ou um vetor próprio. |
| **Direção própria** `custom_direction` | `vec3` | `[1.0, 0.0, 0.0]` | — | Principal | Usado quando a direção é custom. |
| **Força** `strength` | `float` (aceita ± variação ou curva) | `20` | `-180 … 180` | Principal | Ângulo de curvatura na ponta, em graus; uma curva ao longo do caule dá a forma. |
| **Caules** `select` | `enum` | `"newest_level"` | `newest_level`, `all`, `not_trunk`, `level_0`, `level_1`, `level_2`, `level_3`, `level_4` | Principal | Quais caules curvam. |
| **Sortear de novo** `seed_offset` | `int` | `0` | `0 … 1000000` | Avançado | Muda só o sorteio deste node; os outros nodes mantêm o resultado. |

### Podar {#prune}

`prune` · Categoria: Modificadores

Remove caules (e tudo que cresce neles) por nível, espessura, sorte ou volume.

**Portas**

| Porta | Sentido | Tipo | O que faz |
| --- | --- | --- | --- |
| `skeleton` | entrada | `skeleton` | Caules a podar. |
| `keep_inside` | entrada (opcional) | `volume` | Opcional: caules quase todos fora dele são removidos. |
| `skeleton` | saída | `skeleton` | O que sobrou. |

**Parâmetros**

| Parâmetro | Tipo | Padrão | Faixa / opções | Grupo | O que faz |
| --- | --- | --- | --- | --- | --- |
| **Caules** `select` | `enum` | `"all"` | `newest_level`, `all`, `not_trunk`, `level_0`, `level_1`, `level_2`, `level_3`, `level_4` | Principal | Quais caules podem ser removidos. |
| **Raio mínimo** `min_radius` | `float` | `0` | `0 … 1` | Principal | Remove caules mais finos que isso na base, em metros. |
| **Nível máximo** `max_level` | `int` | `10` | `0 … 10` | Principal | Remove caules mais profundos que esse nível (0 = tronco). |
| **Remover ao acaso** `knockout` | `float` | `0` | `0 … 1` | Principal | Fração de caules removidos ao acaso. |
| **Fração dentro** `inside_fraction` | `float` | `0.5` | `0 … 1` | Principal | Com volume: mantém o caule quando pelo menos essa fração dos pontos está dentro. |
| **Sortear de novo** `seed_offset` | `int` | `0` | `0 … 1000000` | Avançado | Muda só o sorteio deste node; os outros nodes mantêm o resultado. |

### Regra do raio {#radius_rule}

`radius_rule` · Categoria: Modificadores

Recalcula todos os raios das pontas para a base com o modelo de tubos, para o pai ter a grossura que os filhos pedem.

**Portas**

| Porta | Sentido | Tipo | O que faz |
| --- | --- | --- | --- |
| `skeleton` | entrada | `skeleton` | Caules. |
| `skeleton` | saída | `skeleton` | Caules com raios novos. |

**Parâmetros**

| Parâmetro | Tipo | Padrão | Faixa / opções | Grupo | O que faz |
| --- | --- | --- | --- | --- | --- |
| **Método** `method` | `enum` | `"pipe"` | `pipe`, `keep` | Principal | pipe = grossura pelos filhos; keep = a grossura que cada gerador deu. |
| **Expoente** `exponent` | `float` | `2.3` | `1.5 … 3.5` | Principal | 2 = regra de da Vinci; 2-3 na prática. Maior deixa os pais mais finos. |
| **Raio mínimo da ponta** `min_tip_radius` | `float` | `0.004` | `0.0005 … 0.2` | Principal | Menor raio em qualquer ponta, em metros. |
| **Afinamento** `taper` | `float` (aceita ± variação ou curva) | `1` | `0.05 … 4` | Principal | Multiplicador ao longo de cada caule (use uma curva em along_stem). |
| **Alargamento da raiz** `flare` | `float` | `0` | `0 … 4` | Principal | Raio extra na base dos troncos. |
| **Altura do alargamento** `flare_height` | `float` | `0.6` | `0.01 … 10` | Principal | Altura em que o alargamento some, em metros. |
| **Escala** `scale` | `float` | `1` | `0.05 … 10` | Principal | Multiplica todos os raios no fim. |
| **Sortear de novo** `seed_offset` | `int` | `0` | `0 … 1000000` | Avançado | Muda só o sorteio deste node; os outros nodes mantêm o resultado. |

### Ondular {#wobble}

`wobble` · Categoria: Modificadores

Adiciona ondas suaves e aleatórias aos caules escolhidos.

**Portas**

| Porta | Sentido | Tipo | O que faz |
| --- | --- | --- | --- |
| `skeleton` | entrada | `skeleton` | Caules. |
| `skeleton` | saída | `skeleton` | Caules ondulados. |

**Parâmetros**

| Parâmetro | Tipo | Padrão | Faixa / opções | Grupo | O que faz |
| --- | --- | --- | --- | --- | --- |
| **Quantidade** `amount` | `float` | `0.03` | `0 … 0.5` | Principal | Deslocamento lateral como fração do comprimento. |
| **Frequência** `frequency` | `float` | `0.5` | `0 … 10` | Principal | Ondas por metro. |
| **Caules** `select` | `enum` | `"all"` | `newest_level`, `all`, `not_trunk`, `level_0`, `level_1`, `level_2`, `level_3`, `level_4` | Principal | Quais caules ondulam. |
| **Sortear de novo** `seed_offset` | `int` | `0` | `0 … 1000000` | Avançado | Muda só o sorteio deste node; os outros nodes mantêm o resultado. |

### Bifurcação do caule {#stem_fork}

`stem_fork` · Categoria: Modificadores

Corta os caules escolhidos e divide cada um em vários ramos principais de mesma força, que começam com grossura contínua (carvalhos, figueiras, acácias, mangueira).

**Portas**

| Porta | Sentido | Tipo | O que faz |
| --- | --- | --- | --- |
| `skeleton` | entrada | `skeleton` | Caules a bifurcar. |
| `skeleton` | saída | `skeleton` | Caules cortados mais os ramos novos. |

**Parâmetros**

| Parâmetro | Tipo | Padrão | Faixa / opções | Grupo | O que faz |
| --- | --- | --- | --- | --- | --- |
| **Bifurcar** `select` | `enum` | `"newest_level"` | `newest_level`, `all`, `not_trunk`, `level_0`, `level_1`, `level_2`, `level_3`, `level_4` | Principal | Quais caules são cortados e divididos. |
| **Altura da bifurcação** `at` | `float` | `0.65` | `0.05 … 0.99` | Principal | Onde cada caule escolhido bifurca (0 base, 1 ponta). |
| **Ramos** `count` | `int` | `3` | `2 … 8` | Principal | Ramos principais por bifurcação. |
| **Ângulo de abertura** `angle` | `float` | `32` | `0 … 85` | Principal | Graus que cada ramo se abre a partir da direção do pai. |
| **Proporção do comprimento** `length_ratio` | `float` | `0.9` | `0.1 … 1.5` | Principal | Comprimento do ramo como fração da parte de cima removida. |
| **Decaimento da repetição** `decay` | `float` | `0.75` | `0.2 … 1` | Principal | Multiplicador de comprimento para cada nível de bifurcação repetida. |
| **Repetir bifurcações** `repeat` | `int` | `0` | `0 … 3` | Principal | Níveis extras de bifurcação nos ramos novos. |
| **Expoente do tubo** `radius_exponent` | `float` | `2.3` | `1.5 … 3.5` | Principal | Expoente do modelo de tubos: cada ramo começa com raio = raio do pai no corte vezes count^(-1/expoente), então pai^e = soma dos ramos^e. |
| **Raio da ponta** `tip_radius_ratio` | `float` | `0.15` | `0 … 1` | Principal | Raio da ponta do ramo como fração do raio da base. |
| **Curvar para cima** `up_bend` | `float` | `12` | `-90 … 90` | Principal | Curvatura total em direção ao céu ao longo de cada ramo, em graus. |
| **Gravidade** `gravity` | `float` | `8` | `0 … 180` | Principal | Curvatura total em direção ao chão ao longo de cada ramo, em graus. |
| **Torção** `twist` | `float` | `30` | `0 … 360` | Principal | Graus de rotação do anel de ramos em cada bifurcação repetida. |
| **Ondulação** `wobble` | `float` | `0.08` | `0 … 1` | Principal | Quanto os ramos ondulam para os lados. |
| **Frequência da ondulação** `wobble_frequency` | `float` | `0.8` | `0 … 10` | Principal | Ondas de ondulação por metro. |
| **Segmentos** `segments` | `int` | `6` | `1 … 60` | Principal | Pontos ao longo de cada ramo. |
| **Sortear de novo** `seed_offset` | `int` | `0` | `0 … 1000000` | Avançado | Muda só o sorteio deste node; os outros nodes mantêm o resultado. |

### Idade {#age}

`age` · Categoria: Modificadores

A mesma árvore quando era mais nova: mais baixa e fina, sem os galhos que ainda não nasceram. Coloque depois dos últimos galhos e antes das folhas.

**Portas**

| Porta | Sentido | Tipo | O que faz |
| --- | --- | --- | --- |
| `skeleton` | entrada | `skeleton` | A árvore adulta. |
| `skeleton` | saída | `skeleton` | A árvore nessa idade. |

**Parâmetros**

| Parâmetro | Tipo | Padrão | Faixa / opções | Grupo | O que faz |
| --- | --- | --- | --- | --- | --- |
| **Idade** `age` | `float` | `0.5` | `0.02 … 1` | Principal | 0 = acabou de brotar, 1 = como os outros nodes a fizeram. |
| **Altura primeiro** `height_first` | `float` | `0.6` | `0.1 … 1` | Principal | Parte da vida que um caule leva para ter o comprimento final; depois disso só engrossa. |
| **Grossura** `thickness` | `float` | `1` | `0.2 … 3` | Principal | Quão tarde os caules engrossam: acima de 1, a árvore nova é mais esguia. |
| **Copa sobe** `crown_rises` | `float` | `0.8` | `0 … 1` | Principal | 0 = os galhos nascem onde vão ficar, 1 = existem desde o começo e sobem com o tronco. |
| **Sortear de novo** `seed_offset` | `int` | `0` | `0 … 1000000` | Avançado | Muda só o sorteio deste node; os outros nodes mantêm o resultado. |

### Força {#force}

`force` · Categoria: Modificadores

Algo fora da árvore que puxa os caules escolhidos enquanto crescem, passo a passo. Encadeie vários para uma forma mais complexa.

**Portas**

| Porta | Sentido | Tipo | O que faz |
| --- | --- | --- | --- |
| `skeleton` | entrada | `skeleton` | Caules a puxar. |
| `skeleton` | saída | `skeleton` | Os caules depois da força. |

**Parâmetros**

| Parâmetro | Tipo | Padrão | Faixa / opções | Grupo | O que faz |
| --- | --- | --- | --- | --- | --- |
| **Tipo** `kind` | `enum` | `"direction"` | `direction`, `magnet`, `planar`, `gnarl`, `curl` | Principal | direction = ao longo da seta; magnet = até um ponto; planar = achata, perpendicular à seta; gnarl = em volta da seta; curl = enrola cada caule sobre a própria face de cima. |
| **Força** `strength` | `float` (aceita ± variação ou curva) | `1` | `-20 … 20` | Principal | Puxão no caule inteiro; 1 já curva bem, negativo empurra. Uma curva ao longo do caule ou do pai dá a forma. |
| **Direção** `direction` | `vec3` | `[0.0, 1.0, 0.0]` | — | Principal | A seta usada por direction, planar e gnarl. |
| **Posição** `position` | `vec3` | `[0.0, 5.0, 0.0]` | — | Principal | O ponto usado por magnet, em metros. |
| **Caules** `select` | `enum` | `"newest_level"` | `newest_level`, `all`, `not_trunk`, `level_0`, `level_1`, `level_2`, `level_3`, `level_4` | Principal | Quais caules são puxados; o que cresce neles acompanha. |
| **Nó de origem** `source_node` | `string` | `""` | — | Principal | Só caules criados por este nó; vazio = qualquer um. |
| **Sortear de novo** `seed_offset` | `int` | `0` | `0 … 1000000` | Avançado | Muda só o sorteio deste node; os outros nodes mantêm o resultado. |

## Folhagem {#foliage}

### Folhas {#leaves}

`leaves` · Categoria: Folhagem

Coloca cartões de folha nos caules escolhidos.

**Portas**

| Porta | Sentido | Tipo | O que faz |
| --- | --- | --- | --- |
| `skeleton` | entrada | `skeleton` | Caules que levam folhas. |
| `parents` | entrada (opcional) | `foliage` | Folhas que levam estas folhas, quando a disposição é on_leaves. |
| `foliage` | saída | `foliage` | Posições das folhas. |

**Parâmetros**

| Parâmetro | Tipo | Padrão | Faixa / opções | Grupo | O que faz |
| --- | --- | --- | --- | --- | --- |
| **Nascer em** `select` | `enum` | `"newest_level"` | `newest_level`, `all`, `not_trunk`, `level_0`, `level_1`, `level_2`, `level_3`, `level_4` | Principal | Quais caules levam folhas. |
| **Nó de origem** `source_node` | `string` | `""` | — | Principal | Usa só caules crescidos por este nó; vazio = qualquer um. |
| **Disposição** `placement` | `enum` | `"random"` | `spiral`, `alternate`, `opposite`, `whorled`, `random`, `saved`, `on_leaves` | Principal | Como as folhas se espalham no caule; random usa uma sequência de baixa discrepância; saved = como no arquivo importado; on_leaves = nos encaixes de outras folhas. |
| **Quantidade** `count` | `float` (aceita ± variação ou curva) | `10` | `0 … 500` | Principal | Folhas por caule (usado quando a densidade é 0). |
| **Densidade** `density` | `float` | `0` | `0 … 500` | Principal | Folhas por metro de caule; substitui a quantidade quando maior que 0. |
| **Início** `range_start` | `float` | `0.2` | `0 … 1` | Principal | Onde as folhas começam no caule. |
| **Fim** `range_end` | `float` | `1` | `0 … 1` | Principal | Onde as folhas terminam no caule. |
| **Tamanho** `size` | `float` (aceita ± variação ou curva) | `{"value": 0.35, "variance": 0.08}` | `0.005 … 10` | Principal | Altura do cartão, em metros. |
| **Ângulo** `angle` | `float` (aceita ± variação ou curva) | `55` | `0 … 180` | Principal | Ângulo entre a folha e o caule, em graus. |
| **Orientação** `orientation` | `enum` | `"face_up"` | `follow_stem`, `face_up`, `face_out`, `posed` | Principal | follow_stem mantém o caule no plano do cartão; face_up vira para o céu; face_out para fora do caule; posed começa em esquadro com o caule e aplica os valores de Pose. |
| **Variação da inclinação** `tilt` | `float` | `25` | `0 … 90` | Principal | Giro aleatório de cada cartão em torno do próprio eixo, em graus. |
| **Variantes do atlas** `atlas_variants` | `list` | `[1.0]` | — | Principal | Peso de cada região do atlas (um número por região do material da folha). |
| **Tufo na ponta** `tip_cluster` | `int` | `2` | `0 … 30` | Principal | Folhas extras na ponta de cada caule. |
| **Espaço entre folhas** `spacing` | `float` | `0` | `0 … 2` | Principal | Acima de 0, folhas mais próximas entre si que esta parte do tamanho são retiradas: menos cartões um dentro do outro, mesma copa. 0 mantém todas. |
| **Fora da casca** `clear_of_bark` | `bool` | `false` | — | Principal | Folhas cujo meio fica dentro de outro galho ou do tronco ficam de fora. |
| **Virar para o céu** `to_sky` | `float` (aceita ± variação ou curva) | `0` | `-2 … 2` | pose | Quanto a face do cartão vira para o céu antes dos outros giros: 0 = nada, 1 = por completo. Usado quando a orientação é posed. |
| **Dobrar para o céu** `sky_fold` | `float` (aceita ± variação ou curva) | `0` | `-2 … 2` | pose | Levanta cada lado do caule para o céu, como um galho dobrado em V. Usado quando a orientação é posed. |
| **Encarar a ponta** `face` | `float` (aceita ± variação ou curva) | `0` | `-720 … 720` | pose | Gira o cartão em volta do próprio comprimento, espelhado nos dois lados do caule, em graus. Usado quando a orientação é posed. |
| **Virar para o caule** `to_stem` | `float` (aceita ± variação ou curva) | `0` | `-2 … 2` | pose | Quanto a face do cartão vira para onde o caule aponta. Usado quando a orientação é posed. |
| **Nivelar** `level` | `float` (aceita ± variação ou curva) | `0` | `-2 … 2` | pose | Rola o cartão em volta do próprio comprimento até ficar plano para o céu: 1 = por completo. Usado quando a orientação é posed. |
| **Inclinação** `pitch` | `float` (aceita ± variação ou curva) | `0` | `-720 … 720` | pose | Levanta a ponta do cartão, em graus. Usado quando a orientação é posed. |
| **Guinada** `yaw` | `float` (aceita ± variação ou curva) | `0` | `-720 … 720` | pose | Gira o cartão no próprio plano, para longe da ponta do caule, em graus. Usado quando a orientação é posed. |
| **Rotação** `spin` | `float` (aceita ± variação ou curva) | `0` | `-720 … 720` | pose | Gira o cartão em volta do próprio comprimento no fim, espelhado nos dois lados, em graus. Usado quando a orientação é posed. |
| **Afundar** `sink` | `float` (aceita ± variação ou curva) | `0` | `-10 … 10` | pose | Move o cartão para dentro do caule, em metros; negativo move para fora. Usado quando a orientação é posed. |
| **Dobra** `fold` | `float` (aceita ± variação ou curva) | `0` | `-3 … 3` | shape | Curva o cartão na largura como um arco; 1 é um círculo completo por altura do cartão. |
| **Curvatura** `curl` | `float` (aceita ± variação ou curva) | `0` | `-3 … 3` | shape | Curva o cartão no comprimento como um arco; 1 é um círculo completo. |
| **Torção** `twist` | `float` (aceita ± variação ou curva) | `0` | `-8 … 8` | shape | Torce o cartão da base à ponta, em quartos de volta. |
| **Largura do cartão** `card_width` | `float` (aceita ± variação ou curva) | `1` | `0.01 … 10` | shape | Fator na largura do cartão. |
| **Comprimento do cartão** `card_length` | `float` (aceita ± variação ou curva) | `1` | `0.01 … 10` | shape | Fator no comprimento do cartão. |
| **Encaixes** `anchors` | `list` | `[]` | — | Avançado | Lugares da folha mãe onde estas folhas nascem (disposição on_leaves): x, y no cartão e a direção x, y. O cartão tem altura 1 e começa em y = 0. |
| **Posições salvas** `saved` | `list` | `[]` | — | Avançado | Pontos de encaixe guardados de um arquivo importado, usados quando a disposição é saved: pai, depois x, y, z em metros. |
| **Sorteios salvos** `saved_draws` | `list` | `[]` | — | Avançado | Números sorteados pelo programa de onde veio o arquivo, usados quando a disposição é saved: o nome de um parâmetro, depois um número de 0 a 1 por linha salva, no lugar dos sorteios do próprio nó. |
| **Sortear de novo** `seed_offset` | `int` | `0` | `0 … 1000000` | Avançado | Muda só o sorteio deste node; os outros nodes mantêm o resultado. |

### Frondes {#fronds}

`fronds` · Categoria: Folhagem

Coloca cartões de folíolos em pares ao longo dos caules escolhidos (pairs) ou um cartão inteiro por caule esticado e curvado ao longo dele (spine), como uma folha de palmeira, samambaia ou grama.

**Portas**

| Porta | Sentido | Tipo | O que faz |
| --- | --- | --- | --- |
| `skeleton` | entrada | `skeleton` | Caules que levam as frondes. |
| `foliage` | entrada (opcional) | `foliage` | Posições de folhas existentes para manter e combinar. |
| `foliage` | saída | `foliage` | Posições dos folíolos. |

**Parâmetros**

| Parâmetro | Tipo | Padrão | Faixa / opções | Grupo | O que faz |
| --- | --- | --- | --- | --- | --- |
| **Nascer em** `select` | `enum` | `"newest_level"` | `newest_level`, `all`, `not_trunk`, `level_0`, `level_1`, `level_2`, `level_3`, `level_4` | Principal | Quais caules levam frondes. |
| **Estilo** `style` | `enum` | `"pairs"` | `pairs`, `spine` | Principal | pairs = cartões de folíolos em pares; spine = um cartão inteiro por caule escolhido, esticado ao longo dele e curvado com ele (uma fronde de palmeira ou samambaia). |
| **Nó de origem** `source_node` | `string` | `""` | — | Principal | Usa só caules crescidos por este nó; vazio = qualquer um. |
| **Pares** `pairs` | `float` (aceita ± variação ou curva) | `12` | `0 … 200` | Principal | Pares de folíolos por caule escolhido (0 = sem folíolos); só no estilo pairs. |
| **Início** `range_start` | `float` | `0.08` | `0 … 0.99` | Principal | Onde os folíolos começam no caule (0 base, 1 ponta). |
| **Fim** `range_end` | `float` | `1` | `0.01 … 1` | Principal | Onde os folíolos terminam no caule (estilo pairs; spine sempre cobre o caule inteiro). |
| **Tamanho** `size` | `float` (aceita ± variação ou curva) | `{"value": 0.5, "variance": 0.08}` | `0.005 … 10` | Principal | Estilo pairs: comprimento do folíolo (altura do cartão) em metros; estilo spine: múltiplo do comprimento do caule (1 = o cartão cobre o caule inteiro). Uma curva ao longo do caule dá a forma da fronde. |
| **Ângulo** `angle` | `float` (aceita ± variação ou curva) | `60` | `0 … 120` | Principal | Graus entre cada folíolo e a direção do caule. |
| **Variação do ângulo** `angle_jitter` | `float` | `8` | `0 … 45` | Principal | Graus extras aleatórios por folíolo. |
| **Queda** `droop` | `float` | `0.25` | `0 … 1` | Principal | Curva cada folíolo em direção ao chão. |
| **Folíolo na ponta** `tip_leaf` | `bool` | `false` | — | Principal | Adiciona um folíolo na ponta do caule continuando para frente. |
| **Variantes do atlas** `atlas_variants` | `list` | `[1.0]` | — | Principal | Peso de cada região do atlas (um número por região do material da folha). |
| **Dobra** `fold` | `float` (aceita ± variação ou curva) | `0` | `-2 … 2` | shape | Levanta as duas metades da fronde em volta do caule, como um V: 1 fecha as duas. Uma curva vai da base à ponta. Só no estilo spine. |
| **Giro** `roll` | `float` (aceita ± variação ou curva) | `0` | `-8 … 8` | shape | Gira a fronde em volta do caule, em meias voltas. Uma curva de 0 até um valor torce da base à ponta. Só no estilo spine. |
| **Giro inteiro** `turn` | `float` (aceita ± variação ou curva) | `0` | `-720 … 720` | shape | Gira a fronde inteira em volta do caule, em graus. Só no estilo spine. |
| **Largura** `width` | `float` (aceita ± variação ou curva) | `1` | `0.01 … 10` | shape | Fator na largura da fronde. Uma curva vai da base à ponta. Só no estilo spine. |
| **Curvatura** `curl` | `float` (aceita ± variação ou curva) | `0` | `-8 … 8` | shape | Enrola as duas metades para a face de cima, em voltas. Uma curva vai do meio à borda. Só no estilo spine. |
| **Peso** `hang` | `float` (aceita ± variação ou curva) | `0` | `-40 … 40` | shape | Puxa as duas metades para o chão conforme saem do caule; negativo levanta. Uma curva vai do meio à borda. Só no estilo spine. |
| **Cobre desde** `cover_start` | `float` | `0` | `-1 … 1` | shape | Onde a fronde começa no caule; abaixo de 0, antes dele. Só no estilo spine. |
| **Cobre até** `cover_end` | `float` | `1` | `0 … 1` | shape | Onde a fronde termina no caule. Só no estilo spine. |
| **Espelhadas** `mirror` | `float` | `0` | `0 … 1` | shape | Parte das frondes desenhadas espelhadas, para variar. Só no estilo spine. |
| **Passos** `steps` | `int` | `19` | `1 … 60` | Avançado | Pedaços retos do meio da fronde à borda que a curvatura e o peso viram. Só no estilo spine. |
| **Alcance** `reach` | `float` | `0` | `0 … 10` | Avançado | Distância do meio em que a curvatura e o peso crescem, em comprimentos da fronde; 0 = metade da largura do cartão. Só no estilo spine. |
| **Só estes caules** `saved` | `list` | `[]` | — | Avançado | Quais dos caules escolhidos levam uma fronde, contados de 0; vazio = todos. Só no estilo spine. |
| **Sorteios salvos** `saved_draws` | `list` | `[]` | — | Avançado | Números sorteados pelo programa de onde veio o arquivo, usados quando a disposição é saved: o nome de um parâmetro, depois um número de 0 a 1 por linha salva, no lugar dos sorteios do próprio nó. |
| **Sortear de novo** `seed_offset` | `int` | `0` | `0 … 1000000` | Avançado | Muda só o sorteio deste node; os outros nodes mantêm o resultado. |

### Decalques {#decals}

`decals` · Categoria: Folhagem

Coloca cartões de mancha na casca dos caules escolhidos (musgo, líquen, casca quebrada), tangentes à superfície e com a normal apontando para fora.

**Portas**

| Porta | Sentido | Tipo | O que faz |
| --- | --- | --- | --- |
| `skeleton` | entrada | `skeleton` | Caules que levam os decalques. |
| `foliage` | entrada (opcional) | `foliage` | Posições de folhas existentes para manter e combinar. |
| `foliage` | saída | `foliage` | Posições dos decalques. |

**Parâmetros**

| Parâmetro | Tipo | Padrão | Faixa / opções | Grupo | O que faz |
| --- | --- | --- | --- | --- | --- |
| **Nascer em** `select` | `enum` | `"level_0"` | `newest_level`, `all`, `not_trunk`, `level_0`, `level_1`, `level_2`, `level_3`, `level_4` | Principal | Quais caules levam decalques. |
| **Quantidade** `count` | `int` | `6` | `0 … 500` | Principal | Cartões de decalque por caule escolhido. |
| **Início** `range_start` | `float` | `0.05` | `0 … 1` | Principal | Onde os decalques começam no caule (0 base, 1 ponta). |
| **Fim** `range_end` | `float` | `0.95` | `0 … 1` | Principal | Onde os decalques terminam no caule. |
| **Tamanho** `size` | `float` (aceita ± variação ou curva) | `0.3` | `0.005 … 10` | Principal | Comprimento do cartão em metros; uma curva ao longo do caule dá a forma. |
| **Inclinação** `tilt` | `float` | `0` | `-45 … 45` | Principal | Gira cada cartão de decalque no plano tangente ao caule, em graus. |
| **Variantes do atlas** `atlas_variants` | `list` | `[1.0]` | — | Principal | Peso de cada região do atlas (um número por região do material da folha). |
| **Sortear de novo** `seed_offset` | `int` | `0` | `0 … 1000000` | Avançado | Muda só o sorteio deste node; os outros nodes mantêm o resultado. |

### Barbatanas {#fins}

`fins` · Categoria: Folhagem

Coloca cartões planos em forma de barbatana ao longo dos caules escolhidos, abraçando e saindo em volta deles (troncos de palmeira, franjas).

**Portas**

| Porta | Sentido | Tipo | O que faz |
| --- | --- | --- | --- |
| `skeleton` | entrada | `skeleton` | Caules que levam as barbatanas. |
| `foliage` | entrada (opcional) | `foliage` | Posições de folhas existentes para manter e combinar. |
| `foliage` | saída | `foliage` | Posições das barbatanas. |

**Parâmetros**

| Parâmetro | Tipo | Padrão | Faixa / opções | Grupo | O que faz |
| --- | --- | --- | --- | --- | --- |
| **Nascer em** `select` | `enum` | `"level_0"` | `newest_level`, `all`, `not_trunk`, `level_0`, `level_1`, `level_2`, `level_3`, `level_4` | Principal | Quais caules levam barbatanas. |
| **Quantidade** `count` | `int` | `12` | `1 … 500` | Principal | Cartões de barbatana por caule escolhido. |
| **Início** `range_start` | `float` | `0.05` | `0 … 1` | Principal | Onde as barbatanas começam no caule (0 base, 1 ponta). |
| **Fim** `range_end` | `float` | `0.95` | `0 … 1` | Principal | Onde as barbatanas terminam no caule. |
| **Tamanho** `size` | `float` (aceita ± variação ou curva) | `0.25` | `0.005 … 10` | Principal | Comprimento do cartão (ao longo do caule) em metros; uma curva ao longo do caule dá a forma. |
| **Ângulo de saída** `angle` | `float` | `45` | `0 … 180` | Principal | Inclinação de cada barbatana para fora da superfície do caule, em graus (0 = rente ao caule, 90 = saindo reto para fora). |
| **Variantes do atlas** `atlas_variants` | `list` | `[1.0]` | — | Principal | Peso de cada região do atlas (um número por região do material da folha). |
| **Sortear de novo** `seed_offset` | `int` | `0` | `0 … 1000000` | Avançado | Muda só o sorteio deste node; os outros nodes mantêm o resultado. |

## Malhas {#meshers}

### Malha da casca {#bark_mesher}

`bark_mesher` · Categoria: Malhas

Transforma caules em tubos de casca com UV repetida (ladrilhos inteiros em volta, comprimento real ao longo).

**Portas**

| Porta | Sentido | Tipo | O que faz |
| --- | --- | --- | --- |
| `skeleton` | entrada | `skeleton` | Caules a transformar em malha. |
| `material` | entrada (opcional) | `material` | Material da casca. |
| `mesh` | saída | `mesh` | Malha da casca. |

**Parâmetros**

| Parâmetro | Tipo | Padrão | Faixa / opções | Grupo | O que faz |
| --- | --- | --- | --- | --- | --- |
| **Nome da malha** `mesh_name` | `string` | `"bark"` | — | Principal | Nome da malha nos arquivos exportados. |
| **Lados (fino)** `radial_segments_min` | `int` | `4` | `3 … 64` | Principal | Lados em volta dos caules mais finos. |
| **Lados (grosso)** `radial_segments_max` | `int` | `12` | `3 … 64` | Principal | Lados em volta do tronco. |
| **Queda dos lados** `radial_falloff` | `float` | `0.5` | `0.1 … 3` | Principal | Com que rapidez caules mais finos perdem lados: 0.5 = devagar; 1 = junto com o raio. |
| **Anéis por metro** `length_resolution` | `float` | `3` | `0.2 … 50` | Principal | Anéis ao longo de cada caule por metro (os pontos originais sempre ficam). |
| **Ladrilhos em volta** `uv_tiles_around` | `int` | `0` | `0 … 32` | Principal | Ladrilhos da textura em volta de cada caule; 0 = automático pelo raio e pelo ladrilho do material. |
| **Variação de UV** `uv_offset_jitter` | `float` | `1` | `0 … 1` | Principal | Deslocamento aleatório de UV por caule para esconder repetições. |
| **Fechar pontas** `caps` | `bool` | `true` | — | Principal | Fecha a ponta de cada tubo. |
| **Níveis** `levels` | `string` | `""` | — | Principal | Níveis do esqueleto para gerar malha, separados por vírgula (0,1,2); vazio = todos. |
| **Nós de origem** `source_nodes` | `string` | `""` | — | Principal | Só gera malha dos caules criados por estes nós, separados por vírgula; vazio = todos. |
| **Corte de caules no LOD** `lod_stem_power` | `float` | `1` | `0.2 … 4` | LODs | LODs menores mantêm detalhe^potência dos caules, os mais grossos primeiro. |
| **Relevo do tronco** `trunk_relief` | `float` (aceita ± variação ou curva) | `0` | `0 … 3` | shape | Saliências no tronco, como parte do raio; uma curva define onde ao longo do tronco. |
| **Saliências em volta** `trunk_relief_lumps` | `float` | `3` | `1 … 16` | shape | Quantas saliências dão a volta no tronco. |
| **Alargamento da raiz** `root_flare` | `float` | `0` | `0 … 12` | shape | Quanto o tronco alarga no chão, como parte do raio. |
| **Altura do alargamento** `root_flare_height` | `float` | `0.25` | `0 … 1` | shape | Parte do tronco em que o alargamento some. |
| **Aperto do alargamento** `root_flare_pinch` | `float` | `0.5` | `0 … 1` | shape | 0 = largo em toda a volta; 1 = só cristas estreitas aparecem. |
| **Cristas do alargamento** `root_flare_ridges` | `float` | `3` | `1 … 16` | shape | Quantas cristas dão a volta no pé do tronco. |
| **Emenda dos galhos** `weld` | `float` | `0` | `0 … 2` | shape | Abre o pé de cada galho sobre a casca de onde ele sai, este tanto de raios do galho além dele; 0 = desligado. |
| **Emendar acima de** `weld_above` | `float` | `0.1` | `0 … 1` | shape | Galhos mais finos que esta parte do tronco não são emendados. |
| **Sortear de novo** `seed_offset` | `int` | `0` | `0 … 1000000` | Avançado | Muda só o sorteio deste node; os outros nodes mantêm o resultado. |

### Malha das folhas {#leaf_mesher}

`leaf_mesher` · Categoria: Malhas

Transforma as posições de folha em cartões (quads, quads cruzados ou um cartão próprio).

**Portas**

| Porta | Sentido | Tipo | O que faz |
| --- | --- | --- | --- |
| `foliage` | entrada | `foliage` | Posições das folhas. |
| `material` | entrada (opcional) | `material` | Material das folhas. |
| `custom_card` | entrada (opcional) | `mesh` | Cartão opcional: x de lado, y para cima a partir da base, z normal; altura 1. |
| `mesh` | saída | `mesh` | Malha das folhas. |

**Parâmetros**

| Parâmetro | Tipo | Padrão | Faixa / opções | Grupo | O que faz |
| --- | --- | --- | --- | --- | --- |
| **Nome da malha** `mesh_name` | `string` | `"leaves"` | — | Principal | Nome da malha nos arquivos exportados. |
| **Cartão** `card` | `enum` | `"quad"` | `quad`, `cross`, `custom` | Principal | quad = um plano; cross = dois planos cruzados; custom = a malha conectada. |
| **Pivô** `pivot` | `enum` | `"base"` | `base`, `center` | Principal | Onde o cartão se prende: na base ou no centro. |
| **Normais** `normals` | `enum` | `"crown"` | `flat`, `crown` | Principal | flat = normal do cartão; crown = misturada para fora da copa para sombreamento suave. |
| **Mistura da copa** `crown_amount` | `float` | `0.6` | `0 … 1` | Principal | Quanto as normais da copa substituem as do cartão. |
| **Colunas** `subdiv_x` | `int` | `1` | `1 … 8` | Principal | Quads na largura de cada cartão (cartões quad e cross; malhas custom ficam como são). Sobe para 2 se houver dobra e para 4 se houver concavidade. |
| **Linhas** `subdiv_y` | `int` | `1` | `1 … 8` | Principal | Quads no comprimento de cada cartão. Sobe para pelo menos 3 se houver curvatura, torção ou variação de forma. |
| **Dobra** `fold` | `float` | `0` | `-1 … 1` | Principal | Dobra em V ao longo da nervura central: as laterais sobem para a normal do cartão (cerca de 60 graus por lado em 1; negativo dobra ao contrário). Precisa de 2 colunas; 1 coluna vira 2. |
| **Curvatura** `curl` | `float` | `0` | `-1 … 1` | Principal | Curva o cartão no comprimento como um arco, ponta para a normal (até 90 graus em 1). As linhas sobem para pelo menos 3. |
| **Concavidade** `cup` | `float` | `0` | `-1 … 1` | Principal | Curva o cartão na largura como um arco suave (uma dobra mais redonda, até 120 graus no total). As colunas sobem para pelo menos 4. |
| **Torção** `twist` | `float` | `0` | `-1 … 1` | Principal | Torce o cartão em volta da nervura central da base à ponta (até 90 graus na ponta). As linhas sobem para pelo menos 3. |
| **Variação de forma** `shape_jitter` | `float` | `0` | `0 … 1` | Principal | Variação aleatória por folha de dobra, curvatura, concavidade e torção (com semente, então a malha é repetível). LODs menores usam menos subdivisões e os agrupamentos ficam planos. |
| **Agrupar abaixo de** `cluster_below` | `float` | `0.15` | `0 … 1` | LODs | LODs com detalhe abaixo disso juntam as folhas em poucos cartões grandes. |
| **Curvar ao longo do caule** `bend_along_stem` | `bool` | `false` | — | Principal | Curva cartões personalizados ao longo do caule em que crescem, da base à ponta (como uma fronde de palmeira). |
| **Sortear de novo** `seed_offset` | `int` | `0` | `0 … 1000000` | Avançado | Muda só o sorteio deste node; os outros nodes mantêm o resultado. |

### Malha importada {#mesh_input}

`mesh_input` · Categoria: Malhas

Lê uma malha GLB, glTF, OBJ ou FBX: um cartão de folha próprio, um fruto ou uma referência.

**Portas**

| Porta | Sentido | Tipo | O que faz |
| --- | --- | --- | --- |
| `material` | entrada (opcional) | `material` | Material a usar. |
| `mesh` | saída | `mesh` | A malha (todas as partes juntas). |

**Parâmetros**

| Parâmetro | Tipo | Padrão | Faixa / opções | Grupo | O que faz |
| --- | --- | --- | --- | --- | --- |
| **Arquivo** `path` | `path` | — | — | Principal | Arquivo da malha relativo ao projeto. |
| **Escala** `scale` | `float` | `1` | `0.0001 … 1000` | Principal | Multiplica as posições. |
| **Nome da malha** `mesh_name` | `string` | `""` | — | Principal | Nome nos arquivos exportados (vazio = nome do arquivo). |
| **Sortear de novo** `seed_offset` | `int` | `0` | `0 … 1000000` | Avançado | Muda só o sorteio deste node; os outros nodes mantêm o resultado. |

### Topo {#cap}

`cap` · Categoria: Malhas

Fecha e alarga as pontas dos caules escolhidos com uma pequena cúpula (colar opcional abaixo da borda).

**Portas**

| Porta | Sentido | Tipo | O que faz |
| --- | --- | --- | --- |
| `skeleton` | entrada | `skeleton` | Caules cujas pontas recebem um topo. |
| `material` | entrada (opcional) | `material` | Material da casca. |
| `mesh` | saída | `mesh` | Malha dos topos. |

**Parâmetros**

| Parâmetro | Tipo | Padrão | Faixa / opções | Grupo | O que faz |
| --- | --- | --- | --- | --- | --- |
| **Caules** `select` | `enum` | `"level_0"` | `newest_level`, `all`, `not_trunk`, `level_0`, `level_1`, `level_2`, `level_3`, `level_4` | Principal | Quais caules recebem um topo. |
| **Tamanho** `size` | `float` | `1` | `0.05 … 5` | Principal | Raio do topo como múltiplo do raio da ponta do caule (raio da base se a ponta for um ponto). |
| **Altura** `height` | `float` | `0.8` | `0 … 4` | Principal | Altura da cúpula como múltiplo do raio do topo. |
| **Altura do lábio** `lip_height` | `float` | `0` | `0 … 2` | Principal | Altura do colar abaixo da borda, como múltiplo do raio do topo (0 = nenhum). |
| **Espessura do lábio** `lip_thickness` | `float` | `0` | `0 … 2` | Principal | Alargamento do colar como fração do raio do topo. |
| **Achatamento** `slope` | `float` | `0` | `0 … 1` | Principal | Achata a cúpula: 0 = como uma semiesfera, 1 = mais chata, como um cone. |
| **Lados** `segments` | `int` | `8` | `3 … 24` | Principal | Lados em volta de cada topo. |
| **Anéis** `rings` | `int` | `4` | `1 … 8` | Principal | Faixas da borda ao topo; 1 = um cone simples. |
| **Fundo fechado** `bottom` | `bool` | `true` | — | Principal | Fecha a parte de baixo. Desligue na ponta de caules, onde ninguém a vê. |
| **Nó de origem** `source_node` | `string` | `""` | — | Principal | Só tampa caules crescidos por este nó; vazio = qualquer um. |
| **Só estes caules** `saved` | `list` | `[]` | — | Avançado | Quais dos caules escolhidos recebem um topo, contados de 0; vazio = todos. |
| **Sortear de novo** `seed_offset` | `int` | `0` | `0 … 1000000` | Avançado | Muda só o sorteio deste node; os outros nodes mantêm o resultado. |

### Nós {#knots}

`knots` · Categoria: Malhas

Adiciona protuberâncias e nós aos caules escolhidos.

**Portas**

| Porta | Sentido | Tipo | O que faz |
| --- | --- | --- | --- |
| `skeleton` | entrada | `skeleton` | Caules que levam os nós. |
| `material` | entrada (opcional) | `material` | Material da casca. |
| `mesh` | saída | `mesh` | Malha dos nós. |

**Parâmetros**

| Parâmetro | Tipo | Padrão | Faixa / opções | Grupo | O que faz |
| --- | --- | --- | --- | --- | --- |
| **Caules** `select` | `enum` | `"level_0"` | `newest_level`, `all`, `not_trunk`, `level_0`, `level_1`, `level_2`, `level_3`, `level_4` | Principal | Quais caules levam nós. |
| **Quantidade** `count` | `int` | `4` | `0 … 64` | Principal | Protuberâncias por caule escolhido. |
| **Início** `range_start` | `float` | `0.15` | `0 … 1` | Principal | Onde os nós começam no caule (0 base, 1 ponta). |
| **Fim** `range_end` | `float` | `0.85` | `0 … 1` | Principal | Onde os nós terminam no caule. |
| **Tamanho** `size` | `float` | `1` | `0.1 … 3` | Principal | Raio da protuberância como múltiplo do raio local do caule. |
| **Altura** `height` | `float` | `0.7` | `0.1 … 3` | Principal | Quanto cada protuberância sai para fora, como múltiplo do seu raio. |
| **Lados** `segments` | `int` | `8` | `3 … 24` | Principal | Lados em volta de cada protuberância. |
| **Nó de origem** `source_node` | `string` | `""` | — | Principal | Só caules crescidos por este nó levam nós; vazio = qualquer um. |
| **Posições salvas** `saved` | `list` | `[]` | — | Avançado | Lugares guardados de um arquivo importado: caule, depois x, y, z em metros. Substituem a quantidade e o trecho. |
| **Sortear de novo** `seed_offset` | `int` | `0` | `0 … 1000000` | Avançado | Muda só o sorteio deste node; os outros nodes mantêm o resultado. |

## Materiais {#materials}

### Material PBR {#pbr_material}

`pbr_material` · Categoria: Materiais

Texturas e fatores de um material (casca ou folhas). Pode ser preenchido por um manifesto do PBRGenerator.

**Portas**

| Porta | Sentido | Tipo | O que faz |
| --- | --- | --- | --- |
| `material` | saída | `material` | O material. |

**Parâmetros**

| Parâmetro | Tipo | Padrão | Faixa / opções | Grupo | O que faz |
| --- | --- | --- | --- | --- | --- |
| **Nome** `name` | `string` | `""` | — | Principal | Nome do material nos arquivos exportados (vazio = id do node). |
| **Manifesto do PBRGenerator** `pbrgen_manifest` | `path` | — | — | Principal | Um &lt;prefixo&gt;_manifest.json do PBRGenerator; preenche todos os slots com espaço de cor e convenção do normal. |
| **Mapa de cor** `base_color` | `texture` | — | — | Texturas | Cor base (sRGB); o alpha recorta as folhas. |
| **Mapa de opacidade** `opacity` | `texture` | — | — | Texturas | Cobertura quando o alpha não está na cor base (branco = sólido). |
| **Mapa normal** `normal` | `texture` | — | — | Texturas | Mapa de normal em espaço tangente; informe a convenção (opengl ou directx). |
| **Mapa de rugosidade** `roughness` | `texture` | — | — | Texturas | Rugosidade, 1 = áspero (um mapa de smoothness com invert: true). |
| **Mapa metálico** `metallic` | `texture` | — | — | Texturas | Metálico, quase sempre vazio em árvores. |
| **Mapa de oclusão** `occlusion` | `texture` | — | — | Texturas | Oclusão de ambiente, branco = aberto. |
| **Mapa de altura** `height` | `texture` | — | — | Texturas | Altura, branco = alto (16 bits mantidos). |
| **Mapa de translucidez** `translucency` | `texture` | — | — | Texturas | Luz que atravessa a folha (cor x quantidade). |
| **Máscara de cor** `tint_mask` | `texture` | — | — | Texturas | Onde a variação de cor por instância age (branco = total). |
| **Mapa de emissão** `emissive` | `texture` | — | — | Texturas | Luz emitida (sRGB), raramente usada. |
| **Cor** `base_color_factor` | `list` | `[1.0, 1.0, 1.0, 1.0]` | — | Principal | Multiplicador RGBA (linear); a cor quando não há textura. |
| **Rugosidade** `roughness_factor` | `float` | `1` | `0 … 1` | Principal | Multiplicador da rugosidade. |
| **Metálico** `metallic_factor` | `float` | `0` | `0 … 1` | Principal | Multiplicador do metálico. |
| **Força do normal** `normal_scale` | `float` | `1` | `0 … 4` | Principal | Força do mapa de normal. |
| **Força da oclusão** `occlusion_strength` | `float` | `1` | `0 … 1` | Principal | Quanto o mapa de oclusão escurece. |
| **Alpha** `alpha_mode` | `enum` | `"opaque"` | `opaque`, `mask` | Principal | opaque para casca; mask recorta as folhas no limite. |
| **Limite do alpha** `alpha_cutoff` | `float` | `0.5` | `0 … 1` | Principal | Alpha abaixo disso é recortado. |
| **Dois lados** `double_sided` | `bool` | `false` | — | Principal | Desenha as duas faces (folhas). |
| **Tamanho do ladrilho** `tile_size_m` | `float` | `1` | `0.01 … 100` | Principal | Tamanho real de um ladrilho da textura em metros (casca: define a densidade de UV). |
| **Ladrilho do manifesto** `tile_size_from_manifest` | `bool` | `true` | — | Principal | Usa o tamanho físico do ladrilho do manifesto quando houver. |
| **Regiões do atlas** `atlas` | `list` | `[[0.0, 0.0, 1.0, 1.0]]` | — | Principal | Regiões de folha [u0, v0, u1, v1] na textura (v para baixo, glTF); a base da folha fica em v1. |
| **Recortes das folhas** `cutouts` | `list` | `[]` | — | Principal | A malha do cartão de cada região do atlas: um contorno justo na folha, para desenhar menos espaço vazio. Desenhado no painel Recorte e malha do espaço Materiais. Vale para cartões quad e cross. |
| **Folhas por estação** `seasons` | `object` | `{}` | — | season | Como estas folhas ficam em cada estação: outra cor ou imagem, e quantas folhas sobram. A estação gerada é escolhida na vista 3D ou na saída da árvore. |
| **Translucência** `translucency_factor` | `float` | `0` | `0 … 1` | Principal | Quanta luz atravessa (folhas). |
| **Sortear de novo** `seed_offset` | `int` | `0` | `0 … 1000000` | Avançado | Muda só o sorteio deste node; os outros nodes mantêm o resultado. |

## Saída {#output}

### Saída da árvore {#tree_output}

`tree_output` · Categoria: Saída

O que é gerado e exportado: as malhas, a cadeia de LODs, os dados de vento e o impostor.

*Só um por grafo.*

**Portas**

| Porta | Sentido | Tipo | O que faz |
| --- | --- | --- | --- |
| `meshes` | entrada (aceita várias ligações) | `mesh` | Malhas da árvore. |

**Parâmetros**

| Parâmetro | Tipo | Padrão | Faixa / opções | Grupo | O que faz |
| --- | --- | --- | --- | --- | --- |
| **Nome** `name` | `string` | `"tree"` | — | Principal | Nome base dos arquivos e malhas exportados. |
| **Espécie** `species` | `string` | `""` | — | Principal | Etiqueta livre gravada nos metadados de exportação (para ferramentas de espalhamento). |
| **Estação** `season` | `enum` | `"none"` | `none`, `spring`, `summer`, `autumn`, `winter` | Principal | Estação em que a árvore é gerada e exportada. Cada material de folha diz como fica nela. |
| **LODs** `lods` | `list` | `[1.0, 0.5, 0.2]` | — | LODs | Fração de detalhe de cada LOD, de 1,0 (tudo) para baixo. |
| **Tamanhos de troca** `lod_screen_sizes` | `list` | `[]` | — | LODs | Fração da altura da tela onde cada LOD termina (vazio = sugerido). |
| **Dados de vento** `wind_data` | `bool` | `true` | — | Engine | Grava dados de vento na cor de vértice e em UV2/UV3 (layout treegen_wind_v1). |
| **Juntar por material** `merge_by_material` | `bool` | `true` | — | Engine | Uma parte de malha por material em cada LOD. |
| **Folhas como instâncias** `leaf_instances` | `bool` | `false` | — | Engine | Os arquivos GLB, glTF e USD guardam cada forma de folha uma vez, com a lista de lugares onde ela aparece, em vez de todas as folhas em triângulos. Para folhas com muitos triângulos, em engines que desenham instâncias. O programa que abre o arquivo precisa conhecer a extensão EXT_mesh_gpu_instancing (glTF) ou o PointInstancer (USD). |
| **Malhas de sombra** `shadow_proxy` | `bool` | `false` | — | Engine | Grava também uma malha de sombra mais barata por LOD. |
| **Cápsulas de colisão** `collision` | `bool` | `true` | — | Engine | Grava cápsulas do tronco e dos galhos principais nos metadados de exportação. |
| **Cápsulas salvas** `collision_saved` | `list` | `[]` | — | Engine | Cápsulas gravadas no lugar das medidas, uma linha cada: x, y, z das duas pontas e o raio, em metros. Um arquivo importado preenche. Vazio = medidas do tronco e dos galhos. |
| **Exportar ossos** `bones` | `bool` | `false` | — | bones | Exporta também um esqueleto e o peso de cada vértice (GLB, glTF e FBX), para engines que movem a árvore com física ou animação. O shader de vento não precisa disto. |
| **Até o nível** `bone_levels` | `int` | `1` | `0 … 4` | bones | Último nível de galhos com ossos próprios: 0 = só o tronco. O resto acompanha o lugar onde nasce. |
| **Ossos por galho** `bones_per_stem` | `int` | `3` | `1 … 12` | bones | Ossos no caule mais comprido; os mais curtos recebem menos. |
| **No máximo** `bones_max` | `int` | `64` | `2 … 256` | bones | Ossos na árvore inteira; os galhos maiores recebem primeiro. |
| **Árvore inteira: distância** `wind_sway` | `float` | `3` | `0 … 30` | wind | Quanto o topo da árvore se inclina no vento máximo, em graus. |
| **Árvore inteira: frequência** `wind_sway_speed` | `float` | `0.25` | `0.02 … 3` | wind | Balanços da árvore inteira por segundo. Árvores altas balançam devagar, plantas pequenas depressa. |
| **Galhos: distância** `wind_branch` | `float` | `12` | `0 … 60` | wind | Quanto a ponta de um galho dobra em torno da base no vento máximo, em graus. |
| **Galhos: frequência** `wind_branch_speed` | `float` | `0.6` | `0.02 … 5` | wind | Balanços de um galho por segundo; níveis mais finos vão um pouco mais rápido. |
| **Galhos: independência** `wind_independence` | `float` | `0.35` | `0 … 1` | wind | 0 = todos os galhos dobram na direção do vento; 1 = cada um vai para um lado. |
| **Folhas: tremor** `wind_flutter` | `float` | `0.03` | `0 … 0.3` | wind | Quanto a borda das folhas sobe e desce no vento máximo, em metros. |
| **Folhas: frequência** `wind_flutter_speed` | `float` | `2.5` | `0.1 … 12` | wind | Movimentos das folhas por segundo. |
| **Folhas: giro** `wind_twist` | `float` | `0` | `0 … 0.3` | wind | Quanto a borda das folhas balança para os lados, no próprio plano da folha, em metros. |
| **Impostor** `impostor` | `object` | `{"enabled": false, "grid": 8, "layout": "hemi", "frame_px…` | — | Impostor | Impostor octaédrico: a árvore fotografada de muitas direções num único atlas, desenhada de longe como um só cartão que escolhe e mistura as vistas mais próximas. Troca milhares de triângulos por poucos. Cada campo abaixo tem a sua explicação. |
| **Sortear de novo** `seed_offset` | `int` | `0` | `0 … 1000000` | Avançado | Muda só o sorteio deste node; os outros nodes mantêm o resultado. |

**Campos de Impostor** (`impostor`)

| Parâmetro | Tipo | Padrão | Faixa / opções | O que faz |
| --- | --- | --- | --- | --- |
| **Exportar o impostor** `enabled` | `bool` | `false` | — | Inclui o impostor como último LOD em toda exportação (atlas, e o cartão em GLB/glTF). O preview consegue gerar e mostrar o impostor mesmo com isto desligado. |
| **Vistas por lado** `grid` | `enum` | `8` | `6`, `8`, `12`, `16` | A árvore é fotografada de grid x grid direções: 8 = 64 vistas. Mais vistas = troca mais suave quando a câmera se move e folhas que quebram menos; o atlas cresce junto. 16 com 256 px fica melhor que 8 com 512 px, na mesma memória. 12 não tem cópias menores para a distância (mip maps), então pode cintilar. |
| **Direções cobertas** `layout` | `enum` | `"hemi"` | `hemi`, `full` | hemi: só do horizonte para cima, o certo para tudo que fica no chão (todas as vistas são úteis). full: a esfera inteira, também por baixo, para objetos vistos de qualquer lado (metade das vistas olha de baixo). |
| **Pixels por vista** `frame_px` | `enum` | `256` | `128`, `256`, `384`, `512`, `1024` | Lado de cada vista no atlas. O atlas tem grid x este valor: 8 x 256 = 2048 px. 512 fica bem mais nítido de perto, mas leva cerca de quatro vezes mais tempo para gerar e quatro vezes a memória. |
| **Tamanho do normal + profundidade** `normal_scale` | `enum` | `0.5` | `0.25`, `0.5`, `1` | Tamanho do atlas de normal e profundidade em relação ao de cor: 0.5 = metade do lado (um quarto da memória). A luz e a paralaxe vêm dele; 1 fica mais nítido. |
| **Faixas do cartão** `strips` | `enum` | `8` | `1`, `2`, `4`, `8` | O cartão é cortado nesse número de faixas horizontais, cada uma com a largura da árvore naquela altura, para a engine desenhar menos pixels vazios. 8 faixas = 16 triângulos; 1 = um quadrado simples de 2 triângulos. |
| **LOD fotografado** `source_lod` | `int` | `0` | `0 … 8` | Qual LOD da árvore é desenhado nas vistas. 0 = o mais detalhado. |
| **Atlas de máscara** `extra_maps` | `bool` | `false` | — | Grava também um atlas de máscara (R oclusão, G rugosidade, B translucência) para shaders de engine que usam. |
