# Modificadores

Modificadores recebem um esqueleto e o devolvem alterado. Coloque-os na cadeia no ponto em que devem agir: um Curvar antes do próximo node Galhos curva só os caules feitos até ali.

## TL;DR

1. Ponha o modificador na cadeia logo depois dos caules que ele deve mudar.
2. Use **Curvar** para galhos caídos ou voltados para cima e **Ondular** para galhos irregulares.
3. Use **Podar** para abrir uma copa ou aparar em um volume.
4. Termine os galhos com uma **Regra do raio**, para cada pai ter a grossura que os filhos pedem.
5. Use **Idade** para versões mais novas da mesma árvore.

## De qual eu preciso? {#choose}

| Node | O que faz | Uso típico |
| --- | --- | --- |
| [Curvar](../nodes/bend.md) | curva os caules em direção à gravidade, ao alto, ao sol ou a uma direção sua | ramos pendentes, caule curvo de palmeira, pontas de galho voltadas para cima |
| [Podar](../nodes/prune.md) | remove caules: finos demais, profundos demais, ao acaso ou fora de um volume | desbastar uma copa, topiaria |
| [Regra do raio](../nodes/radius-rule.md) | refaz os raios das pontas até a raiz (pipe model) e adiciona alargamento da raiz | espessura natural depois de todos os níveis de galhos |
| [Ondular](../nodes/wobble.md) | ruído com semente ao longo dos caules | galhos menos regulares |
| [Idade](../nodes/age.md) | mostra a mesma árvore quando era mais nova | mudas, fases de crescimento |

## Curvar {#bend}

| Campo | Chave | O que faz |
| --- | --- | --- |
| **Em direção a** | `direction` | `gravity` (para baixo), `up`, `sun` (para cima e um pouco para o lado) ou `custom` |
| **Direção própria** | `custom_direction` | o vetor usado com `custom` |
| **Força** | `strength` | ângulo de curvatura na ponta, em graus; uma curva sobre `along_stem` dá a forma |
| **Caules** | `select` | quais caules se curvam |

`weeping_willow` usa uma curvatura de gravidade de 120° no último nível; `araucaria` usa uma curvatura ao longo do caule que enrola as pontas dos galhos para cima; `coconut_palm` curva o próprio tronco.

## Podar {#prune}

| Campo | Chave | O que faz |
| --- | --- | --- |
| **Raio mínimo** | `min_radius` | remove caules mais finos que isto na base, em metros |
| **Nível máximo** | `max_level` | remove caules mais profundos que este nível (0 = tronco) |
| **Remover ao acaso** | `knockout` | remove esta fração dos caules ao acaso |
| **Fração dentro** | `inside_fraction` | com um volume ligado: mantém um caule quando ao menos esta parte dos pontos dele está dentro |

Remover um caule remove também os filhos dele.

## Regra do raio {#radius-rule}

| Campo | Chave | O que faz |
| --- | --- | --- |
| **Expoente** | `exponent` | 2 = regra de da Vinci; 2 a 3 na prática; mais alto deixa os pais mais finos |
| **Raio mínimo da ponta** | `min_tip_radius` | o menor raio em qualquer ponta, em metros |
| **Afinamento** | `taper` | multiplicador ao longo de cada caule (use uma curva sobre `along_stem`) |
| **Alargamento da raiz** / **Altura do alargamento** | `flare`, `flare_height` | raio extra na base dos caules do tronco |
| **Escala** | `scale` | multiplica todos os raios no final |

![Expoente 2,0, 2,3 e 3,0, visto de lado](/images/renders/radius-exponent.png)

## Ondular {#wobble}

| Campo | Chave | O que faz |
| --- | --- | --- |
| **Quantidade** | `amount` | deslocamento lateral como fração do comprimento do caule |
| **Frequência** | `frequency` | ondas por metro |
| **Caules** | `select` | quais caules ondulam |

O node Tronco tem a própria ondulação; este node adiciona ondulação a qualquer nível.

## Idade {#age}

![A mesma árvore com idade 0,2, 0,4, 0,7 e 1](/images/renders/age.png)

Coloque depois do último node Galhos e antes das folhas. Arraste **Idade** para ver a árvore crescer.

| Campo | Chave | O que faz |
| --- | --- | --- |
| **Idade** | `age` | de 0 (acabou de brotar) a 1 (como os outros nodes a fizeram) |
| **Altura primeiro** | `height_first` | parte da vida que um caule leva até o comprimento final; depois só engrossa |
| **Grossura** | `thickness` | quão tarde os caules engrossam; acima de 1, a árvore nova é mais esguia |
| **Copa sobe** | `crown_rises` | 0: os galhos nascem onde vão ficar; 1: existem desde o começo e sobem com o tronco |

Madeira nova é fina: cada trecho engrossa a partir do momento em que nasce, e os galhos mantêm a forma de uma idade para a outra. Para fases de crescimento em um jogo, exporte a árvore uma vez por idade. As folhas são colocadas de novo nos galhos de cada idade, então não guardam o lugar.

## Solução de problemas

| O que você vê | Por quê | Solução |
| --- | --- | --- |
| Os ramos finos não curvam | Eles são criados depois do node **Curvar** | Ponha **Curvar** depois deles, ou ajuste **Caules** para o nível deles |
| Ramos sumiram junto com um galho | **Podar** remove o que cresce em um caule removido | Diminua **Remover ao acaso** ou **Raio mínimo** |
| Os galhos estão finos demais | O **Expoente** está alto | Aproxime-o de 2, ou aumente o **Raio mínimo da ponta** |
| As folhas ficam quando a árvore rejuvenesce | A **Idade** está depois delas | Ponha-a antes das **Folhas** e das malhas |

## Relacionados

- [Curvar](../nodes/bend.md)
- [Podar](../nodes/prune.md)
- [Regra do raio](../nodes/radius-rule.md)
- [Ondular](../nodes/wobble.md)
- [Idade](../nodes/age.md)
