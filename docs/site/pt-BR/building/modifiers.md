# Modificadores

Modificadores recebem um esqueleto e o devolvem alterado. Coloque-os na cadeia no ponto em que devem agir: um Curvar
antes do próximo node Galhos curva só os caules feitos até ali.

| Node | O que faz | Uso típico |
| --- | --- | --- |
| [Curvar](../reference/nodes#bend) | curva os caules em direção à gravidade, ao alto, ao sol ou a uma direção sua | ramos pendentes, caule curvo de palmeira, pontas de galho voltadas para cima |
| [Podar](../reference/nodes#prune) | remove caules: finos demais, profundos demais, ao acaso ou fora de um volume | desbastar uma copa, topiaria |
| [Regra do raio](../reference/nodes#radius_rule) | refaz os raios das pontas até a raiz (pipe model) e adiciona alargamento da raiz | espessura natural depois de todos os níveis de galhos |
| [Ondular](../reference/nodes#wobble) | ruído com semente ao longo dos caules | galhos menos regulares |

## Curvar {#bend}

| Campo | Chave | O que faz |
| --- | --- | --- |
| **Em direção a** | `direction` | `gravity` (para baixo), `up`, `sun` (para cima e um pouco para o lado) ou `custom` |
| **Direção própria** | `custom_direction` | o vetor usado com `custom` |
| **Força** | `strength` | ângulo de curvatura na ponta, em graus; uma curva sobre `along_stem` dá a forma |
| **Caules** | `select` | quais caules se curvam |

`weeping_willow` usa uma curvatura de gravidade de 120° no último nível; `araucaria` usa uma curvatura ao longo do
caule que enrola as pontas dos galhos para cima; `coconut_palm` curva o próprio tronco.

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
