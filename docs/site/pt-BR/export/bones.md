# Ossos

Os ossos servem para física e animação na engine: uma árvore que cai, um galho empurrado, um movimento animado. Para o
vento você não precisa deles: os [dados de vento](../building/lods-and-wind#wind) funcionam sem ossos e custam bem menos.

## Ligar {#on}

![A aba Esqueleto com os ossos de um carvalho](/images/editor/skeleton.png)

No ambiente **Vento**, abra a aba **Esqueleto** (ou o grupo **Ossos** do node **Saída da árvore**):

| Campo | O que faz |
| --- | --- |
| **Exportar ossos** | grava o esqueleto junto com o modelo |
| **Até o nível** | 0 = só o tronco, 1 = também os galhos principais, e assim por diante |
| **Ossos por galho** | no mais comprido; os mais curtos recebem menos |
| **No máximo** | o total; os maiores galhos vêm primeiro |

A aba lista os galhos com ossos. Escolha um para vê-lo na vista 3D. Ramos e folhas sem ossos acompanham o galho em que
crescem.

## Formatos {#formats}

FBX, GLB e glTF levam o esqueleto e os pesos, iguais em todos os LODs. OBJ, USD e FBX pelo Blender não levam, e a
exportação avisa. Animações, juntas e colisores não são gravados.

Conferido na Unity 6000.6 com FBX, e na Godot 4.8 e no Blender 5.3 com GLB e FBX. Não conferido na Unreal.

Na Unity, **Assets > AskrGarden > Make Physics And Sway Prefabs** cria uma árvore que pode ser empurrada e derrubada, e outra com
um balanço em repetição.
