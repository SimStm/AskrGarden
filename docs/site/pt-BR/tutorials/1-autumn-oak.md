# Um carvalho de outono na Unity

Comece de um carvalho pronto, deixe-o no outono e veja-o em uma cena, com vento e níveis de detalhe.

Você precisa do editor e de um projeto da Unity 6 com URP.

## TL;DR

1. Abra **english_oak** em **Modelos** e salve.
2. Escolha **Outono** em **Estação**, na barra sobre a vista 3D.
3. Instale o pacote da Unity em **Arquivo > Instalar suporte para engines…**.
4. Exporte em **FBX** com as texturas e o impostor.
5. Copie a pasta para `Assets/`, arraste o prefab para a cena e adicione **GameObject > AskrGarden > Wind**.

## 1. Abra o carvalho {#open}

Aperte `Ctrl+O`, abra **Modelos** e escolha **english_oak** entre as árvores de folha larga. Salve com `Ctrl+S`: a cópia na sua biblioteca é sua para mudar.

## 2. Escolha a estação {#season}

Abra **Estação** na barra sobre a vista 3D e escolha **Outono**. As folhas mudam de cor e parte delas cai.

![O menu Estação e um carvalho no outono](/images/editor/seasons.png)

Para mudar as cores, selecione o material das folhas e abra **Folhas por estação** ([Estações](../building/seasons)).

## 3. Prepare a Unity {#unity}

**Arquivo > Instalar suporte para engines…**, escolha **Unity** e a pasta do seu projeto. Isso é feito uma vez por projeto.

## 4. Exporte {#export}

Aperte `Ctrl+E`. Escolha **FBX**, deixe **Incluir texturas** ligado, ligue **Incluir impostor** e exporte para uma pasta. Ou use a linha de comando:

```sh
askrgarden-cli export oak.askrgarden -f fbx -o out/oak_autumn --season autumn --impostor
```

## 5. Coloque na cena {#place}

Copie a pasta inteira para `Assets/`. O pacote cria os materiais, o LOD Group e um prefab ao lado do modelo. Arraste o prefab para a cena, adicione **GameObject > AskrGarden > Wind** e aperte Play.

## Solução de problemas {#wrong}

| O que você vê | Por quê | Solução |
| --- | --- | --- |
| Folhas brancas ou sem recorte | As texturas não foram copiadas com o FBX | Copie a pasta de exportação inteira |
| Sem vento | Não há um objeto Wind na cena | **GameObject > AskrGarden > Wind** |
| Não há prefab ao lado do modelo | O pacote da Unity não está instalado | Instale-o e importe a pasta de novo |

## Relacionados

- [Estações](../building/seasons.md)
- [Pacote Unity](../engines/unity-package.md)
- [Uma floresta distante com impostores](2-far-forest.md)
