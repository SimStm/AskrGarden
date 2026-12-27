# LODs e dados de vento

O node **Saída da árvore** guarda o que uma engine de jogo precisa além da malha: os níveis de detalhe (LODs), os dados de vento, as malhas de sombra, as cápsulas de colisão e o impostor.

## TL;DR

1. Selecione a **Saída da árvore** e liste o detalhe de cada LOD em **LODs**; o padrão é 1.0, 0.5 e 0.2.
2. Confira cada nível com os botões de LOD do preview.
3. Deixe **Dados de vento** ligado para uma engine, e desligue para um render ou um visualizador simples.
4. Ajuste quanto a árvore se mexe no ambiente **Vento**.
5. Ligue **Malhas de sombra**, **Cápsulas de colisão** e o **Impostor** quando a cena precisar.

## Ajustes da Saída da árvore {#settings}

| Campo | Chave | O que faz |
| --- | --- | --- |
| **LODs** | `lods` | fração de detalhe de cada LOD, de 1,0 (tudo) para baixo; padrão `[1.0, 0.5, 0.2]` |
| **Tamanhos de troca** | `lod_screen_sizes` | fração da altura da tela em que cada LOD termina (vazio = sugerido) |
| **Dados de vento** | `wind_data` | grava os canais de vento (ligado por padrão) |
| **Juntar por material** | `merge_by_material` | uma parte de malha por material em cada LOD |
| **Malhas de sombra** | `shadow_proxy` | grava também uma malha mais barata para projetar sombra, por LOD |
| **Cápsulas de colisão** | `collision` | grava cápsulas de tronco e galhos grossos no manifesto de exportação |
| **Espécie** | `species` | uma etiqueta livre no manifesto de exportação, para ferramentas de espalhamento |
| **Impostor** | `impostor` | o impostor octaédrico: veja [Impostores](./impostors) |

## Como os LODs são feitos {#lods}

Os LODs mais baixos **não** são feitos reduzindo triângulos. Eles são refeitos a partir do **esqueleto**:

- os caules mais finos saem primeiro (pela posição do raio; **Corte de caules no LOD** na Malha da casca ajusta a velocidade);
- menos lados em volta de cada tubo e menos anéis ao longo dele;
- as folhas são juntadas em cartões menos numerosos e maiores que mantêm a área total de folhas em cerca de 10 %, para que a copa não afine; abaixo de **Agrupar abaixo de** elas viram alguns grupos de cartões.

![A predefinição broadleaf no LOD 0 (1,0), LOD 1 (0,5) e LOD 2 (0,2)](/images/renders/lods.png)

| broadleaf | Detalhe | Triângulos | Vértices |
| --- | --- | --- | --- |
| LOD 0 | 1.0 | 11,865 | 10,803 |
| LOD 1 | 0.5 | 3,147 | 3,818 |
| LOD 2 | 0.2 | 800 | 1,230 |

(Números de uma exportação de `samples/broadleaf_textured.askrgarden`.)

Cada LOD é uma malha própria chamada `<name>_LOD<n>`, o nome que a Unity usa para montar um LOD Group. Um tamanho de troca sugerido para cada um é gravado no manifesto de exportação. Com impostor, a última malha dá lugar a ele em 12 % da altura da tela; sem impostor, a última malha fica até 2 %. Aumente o último valor para uma cena mais leve ou diminua para manter a malha até mais longe. Toda malha fica abaixo de 65.535 vértices por parte.

Projete primeiro o LOD enxuto e vá adicionando detalhe para cima, para que todo LOD mantenha a silhueta. Confira cada LOD no preview com os botões de LOD.

## Malhas de sombra {#shadow}

Com **Malhas de sombra** ligado, cada LOD ganha `<name>_LOD<n>_Shadow`: mais barata, sem dados de vento, com as folhas em grupos. Na engine, configure a malha de sombra para só projetar sombra e as malhas de LOD para não projetar nenhuma.

## Dados de vento {#wind}

Com **Dados de vento** ligado, cada vértice leva os números que um shader de vento precisa, em canais padrão que todo importador mantém. O formato se chama `treegen_wind_v1`.

| Canal | Significado | Faixa |
| --- | --- | --- |
| `COLOR_0.r` | peso da vibração: 0 na madeira perto do caule, 1 nas bordas das folhas | 0–1 |
| `COLOR_0.g` | fase: aleatória por caule (por folha nos cartões), para que vizinhos não se movam juntos | 0–1 |
| `COLOR_0.b` | peso de curvatura do galho: 0 na base do caule, crescendo até a ponta | 0–1 |
| `COLOR_0.a` | oclusão ambiente da copa (mais escuro dentro da copa) | 0–1 |
| `TEXCOORD_1.xy` | pivô do caule em torno do qual este vértice se curva: x, y (metros) | — |
| `TEXCOORD_2.x` | z do pivô | — |
| `TEXCOORD_2.y` | nível da hierarquia: 0 tronco, 1 nível mais profundo | 0–1 |

Na Unity eles são `color`, `uv1` e `uv2` (FBX: a camada de cor de vértice e os conjuntos de UV 1 e 2). O significado também é gravado no manifesto de exportação.

Um caule que sobrevive a um LOD mais baixo mantém exatamente o pivô, a fase e o nível do LOD 0, e um cartão de folha juntado recebe os valores de uma folha que ele substitui, então o vento não dá um salto na troca de LOD. Mesmo assim, os shaders devem apagar o vento aos poucos antes da última troca.

### Quanto esta árvore se mexe {#profile}

Um carvalho rígido e um salgueiro não se mexem igual. O ambiente **Vento** tem os números da árvore: quanto e com que rapidez a árvore inteira, os galhos e as folhas se mexem, com pontos de partida como **Rígida** ou **Flexível**. Eles são exportados com a árvore, e os shaders das engines os usam. **Condições** (calmaria a tempestade) e **Rajadas** só mudam o que você vê no editor: no jogo, quem decide é o vento da cena.

### Veja os canais no preview {#channels}

A linha de sombreamento do preview mostra um canal em cinza: `R` vibração, `G` fase, `B` curvatura, `A` AO da copa.

![O preview mostrando o canal R da cor de vértice](/images/editor/wind-channel.png)

Clique em **R** para ver onde as folhas vibram com o vento. Clique de novo para voltar aos materiais.

<video controls muted playsinline preload="metadata" src="/askrgarden/docs/videos/wind.mp4"></video>

::: warning Visualizadores simples tingem a árvore
Visualizadores de glTF (e a importação padrão do Blender) multiplicam a cor base por `COLOR_0`, onde ficam os dados de vento, então uma árvore com dados de vento aparece escura ou colorida ali. Para um render ou um visualizador simples, desligue **Dados de vento**. Na engine, o shader da árvore lê os canais como dados.
:::

Os [shaders para Unity, Godot e Unreal](../engines/shaders) leem este formato.

## Dados de colisão e posicionamento {#placement}

O manifesto de exportação também leva o que uma ferramenta de espalhamento precisa: a etiqueta da espécie, a altura, o raio da copa, o raio da base do tronco e **cápsulas de colisão** ao longo do tronco e dos galhos principais.

## Solução de problemas

| O que você vê | Por quê | Solução |
| --- | --- | --- |
| A árvore fica escura ou tingida no Blender ou em um visualizador | Ele multiplica a cor pelos dados de vento | Desligue **Dados de vento** nessa exportação |
| A árvore não se mexe na engine | Um material comum ignora os dados de vento | Use os [shaders da sua engine](../engines/shaders) |
| Galhos finos somem cedo demais | Os LODs menores tiram primeiro os caules mais finos | Aumente a fração em **LODs**, ou diminua **Corte de caules no LOD** na **Malha da casca** |
| A malha troca para o impostor perto demais | O último valor de **Tamanhos de troca** está alto | Diminua-o para manter a malha por mais tempo |

## Relacionados

- [Saída da árvore](../nodes/tree-output.md)
- [Impostores](impostors.md)
- [Shaders de engine](../engines/shaders.md)
- [Formatos comparados](../export/index.md)
