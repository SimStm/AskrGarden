# Ossos

Os ossos servem para física e animação na engine: uma árvore que cai, um galho empurrado, um movimento animado. Para o vento você não precisa deles: os [dados de vento](../building/lods-and-wind#wind) funcionam sem ossos e custam bem menos.

## TL;DR

1. Vá ao ambiente **Vento** e abra **Esqueleto**.
2. Ligue **Exportar ossos** e ajuste **Até o nível**: 0 para o tronco, 1 também para os galhos principais.
3. Exporte em **FBX**, **GLB** ou **glTF**.
4. Na Unity, rode **Assets > AskrGarden > Make Physics And Sway Prefabs** para as juntas.

## Ligar {#on}

![A aba Esqueleto com os ossos de um carvalho](/images/editor/skeleton.png)

No ambiente **Vento**, abra a aba **Esqueleto** (ou o grupo **Ossos** do node **Saída da árvore**):

| Campo | O que faz |
| --- | --- |
| **Exportar ossos** | grava o esqueleto junto com o modelo |
| **Até o nível** | 0 = só o tronco, 1 = também os galhos principais, e assim por diante |
| **Ossos por galho** | no mais comprido; os mais curtos recebem menos |
| **No máximo** | o total; os maiores galhos vêm primeiro |

A aba lista os galhos com ossos. Escolha um para vê-lo na vista 3D. Ramos e folhas sem ossos acompanham o galho em que crescem.

## Formatos {#formats}

FBX, GLB e glTF levam o esqueleto e os pesos, iguais em todos os LODs. OBJ, USD e FBX pelo Blender não levam, e a exportação avisa. Animações, juntas e colisores não são gravados.

Conferido na Unity 6000.6 com FBX, e na Godot 4.8 e no Blender 5.3 com GLB e FBX. Não conferido na Unreal.

Na Unity, **Assets > AskrGarden > Make Physics And Sway Prefabs** cria uma árvore que pode ser empurrada e derrubada, e outra com um balanço em repetição.

## Solução de problemas

| O que você vê | Por quê | Solução |
| --- | --- | --- |
| O modelo está sem ossos | OBJ, USD e FBX pelo Blender não os levam | Exporte em FBX, GLB ou glTF |
| Um galho está sem osso | Ele está além de **Até o nível**, ou passou do total | Aumente **Até o nível** ou **No máximo** |
| A árvore não cai | O arquivo não tem juntas nem colisores | Crie-os na engine; na Unity, com o comando dos prefabs |

## Relacionados

- [Uma árvore que dá para empurrar e derrubar na Unity](../tutorials/6-falling-tree.md)
- [LODs e dados de vento](../building/lods-and-wind.md)
- [Pacote Unity](../engines/unity-package.md)
