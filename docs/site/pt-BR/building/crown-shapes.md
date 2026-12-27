# Copas que preenchem uma forma

Os nodes Galhos colocam filhos por regras: tantos por pai, em tal ângulo. Às vezes você quer o oposto: dizer **onde fica a copa** e deixar os galhos crescerem para preenchê-la. É isso que **Volume** e **Colonização do espaço** fazem.

## TL;DR

1. Adicione um **Volume** e escolha a **Forma** e o **Tamanho**.
2. Ligue-o, junto com o tronco, a um node **Colonização do espaço**.
3. Aumente os **Atratores** para uma copa mais densa, e diminua o **Passo** para galhos mais finos.
4. Para uma forma aparada, ligue o mesmo volume a um node **Podar**.

## Volume {#volume}

Um node [Volume](../nodes/volume-shape.md) cria uma forma fechada. Sozinho ele não faz nada; ele alimenta um node Colonização do espaço (onde crescer) ou um node Podar (o que manter).

| Forma | `size` significa | `center` significa |
| --- | --- | --- |
| `ellipsoid` | os três raios | o centro |
| `box` | metade das dimensões | o centro |
| `cone`, `cylinder` | raio, altura, raio | o centro da **base** |
| `profile` | raio, altura, raio, com a curva **Perfil** dando o raio em cada altura | o centro da **base** |

Repare na diferença: um elipsoide é posicionado pelo centro, um cone pela base. Um cone com o mesmo `center` de um elipsoide fica flutuando acima do tronco e nada cresce.

## Colonização do espaço {#space-colonization}

[Colonização do espaço](../nodes/space-colonization.md) (Runions et al., 2007) espalha **atratores**, pontos dentro do volume. Partindo dos caules que recebe, ele cresce segmentos curtos em direção aos atratores próximos, e um atrator é consumido quando um galho chega perto. O resultado é uma copa que preenche a forma com galhos que competem por espaço.

| Campo | Chave | O que faz |
| --- | --- | --- |
| **Atratores** | `attractors` | pontos espalhados no volume; mais pontos dão copas mais densas |
| **Passo** | `step` | comprimento de cada novo segmento (D), em metros |
| **Raio de influência** | `influence_radius` | até onde um atrator puxa, em múltiplos do passo |
| **Raio de remoção** | `kill_radius` | um atrator tão perto de um galho é consumido, em múltiplos do passo |
| **Direção preferida** / **Força da direção** | `bias`, `bias_strength` | uma direção somada a cada passo (para cima por padrão) |
| **Partir de** / **Começar em** | `start_from`, `start_at` | quais caules podem brotar, e só acima desta fração de cada um |
| **Expoente do tubo** | `grow_radius_by` | raios das pontas até a raiz, como na regra do raio |

A predefinição `colonized` é um tronco curto, um volume elipsoide e um node Colonização do espaço.

### A forma do volume {#volume-shapes}

![Elipsoide, cone e um perfil com dois volumes salientes](/images/renders/colonization-volume.png)

### Atratores {#attractors}

![200, 900 e 2500 atratores](/images/renders/colonization-attractors.png)

Mais atratores geram mais galhos, mais finos, e levam mais tempo para gerar.

## Podar para uma forma: topiaria {#prune}

Ligue um volume a um node [Podar](../nodes/prune.md) para remover os caules que saem dele. Com colonização no mesmo volume, muitos atratores e folhas pequenas e densas, você obtém formas aparadas: a bola de buxo, o bloco de sebe e o cone de topiaria da [biblioteca de espécies](../guide/library#learn) são feitos assim.

## Misturando as duas {#mixing}

As duas abordagens se combinam. `mango` e `acacia_umbrella` começam com um node Galhos para alguns galhos de estrutura, e depois colonizam um volume a partir deles: galhos principais fortes vindos de regras, uma copa densa vinda do volume.

## Solução de problemas

| O que você vê | Por quê | Solução |
| --- | --- | --- |
| Nada cresce | Um cone ou cilindro é posicionado pela base, então pode ficar flutuando acima do tronco | Abaixe o **Centro** até o tronco alcançar o volume |
| A copa está rala | Há poucos pontos para onde crescer | Aumente os **Atratores** |
| A geração está lenta | Muitos atratores e um passo curto | Diminua os **Atratores** ou aumente o **Passo** enquanto trabalha |
| Galhos saem da forma | A colonização segue pontos, ela não apara | Adicione um node **Podar** com o mesmo volume |

## Relacionados

- [Colonização do espaço](../nodes/space-colonization.md)
- [Volume](../nodes/volume-shape.md)
- [Podar](../nodes/prune.md)
- [Tronco e galhos](trunk-and-branches.md)
