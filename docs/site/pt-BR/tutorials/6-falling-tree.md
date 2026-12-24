# Uma árvore que dá para empurrar e derrubar na Unity

Exporte uma árvore com ossos e deixe a física da Unity movê-la.

## 1. Ligue os ossos {#bones}

Vá ao ambiente **Vento**, abra **Esqueleto** e ligue **Exportar ossos**. **Até o nível** 1 dá ossos ao tronco e aos galhos
principais: o bastante para uma árvore que cai.

![A aba Esqueleto com os ossos de um carvalho](/images/editor/skeleton.png)

## 2. Exporte FBX {#export}

Aperte `Ctrl+E`, escolha **FBX** e exporte. Copie a pasta para `Assets/` de um projeto com o
[pacote para Unity](../engines/unity-package).

## 3. Crie os prefabs {#prefabs}

Selecione o FBX na Unity e rode **Assets > AskrGarden > Make Physics And Sway Prefabs**. Você ganha uma árvore com juntas e colisores,
e outra com um balanço em repetição.

## 4. Teste {#try}

Ponha o prefab de física sobre um chão com colisor e aperte Play. Empurre-o com outro corpo.

Use ossos só nas árvores que precisam. Para vento em uma floresta inteira, os dados de vento funcionam sem ossos e custam bem menos
([Ossos](../export/bones)).
