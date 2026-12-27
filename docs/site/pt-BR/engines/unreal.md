# Unreal Engine

O AskrGarden traz scripts que montam os materiais, o vento e o impostor de uma árvore dentro da Unreal Engine 5. Ninguém os rodou na Unreal ainda.

## TL;DR

1. Exporte a árvore em **FBX** com o impostor ligado.
2. Ative o **Python Editor Script Plugin** na Unreal.
3. Rode `askr_build_materials.py` uma vez e reinicie o editor.
4. Importe o FBX com as cores de vértice e com **Build Nanite** desligado.
5. Rode o script de novo com `--sidecar <nome>_export.json` para esta árvore.

## Obter o pacote {#get}

[Instalação pelo GitHub e atualização por versão](https://github.com/SimStm/AskrGarden/blob/main/engine/INSTALL.md)

Nas versões com pacotes separados, baixe `AskrGarden-Unreal-X.Y.Z.zip` da mesma versão do exportador. A integração usa a licença MIT.

::: warning Não validado
Os materiais da Unreal em `engine/unreal/` são montados por um script Python de editor escrito a partir da documentação da Unreal Engine 5. **Ele nunca rodou na Unreal** (roteiro `unreal-materials`, em validação). Várias chamadas Python foram escritas de memória da API; o script avisa e continua quando uma falha. A lista do que olhar primeiro é a seção "Not validated" de `engine/unreal/README.md`.
:::

## Qual formato {#format}

Use **FBX**. Ele leva todos os LODs (`<name>_LOD0`, `_LOD1`…), os materiais de casca e de folha, os arquivos de textura ao lado, os dados de vento nas cores de vértice e nos conjuntos de UV, e o cartão do impostor como último LOD. O caminho glTF pelo importador Interchange da Unreal não foi examinado.

## O que acompanha {#ships}

Os materiais da Unreal são assets binários presos a uma versão da engine, então `engine/unreal/` traz texto:

| Arquivo | Faz |
| --- | --- |
| `AskrVegetation.ush` | vento como World Position Offset (agitar, dobra do galho, balanço principal, desvanecimento com a distância) e auxiliares das folhas |
| `AskrImpostor.ush` | o impostor: posicionamento do cartão (vértice) e a mistura de 3 vistas com paralaxe (pixel) |
| `askr_build_materials.py` | monta `MPC_AskrWind`, `M_AskrBark`, `M_AskrLeaves`, `M_AskrImpostor` e as instâncias de uma árvore |
| `askr_wind_controller.py` | define a coleção de vento pelo console Python do editor |

## Instalar {#install}

1. Exporte a árvore como FBX com o impostor:

   ```sh
   askrgarden-cli export oak.askrgarden -f fbx -o out/oak --impostor
   ```

   Mantenha o `oak_export.json`, as texturas e os arquivos `oak_Impostor_*.png` juntos.
2. Ative o **Python Editor Script Plugin** (Edit > Plugins). Se quiser, copie os arquivos para o projeto (a pasta com o `.uproject`) com **Arquivo > Instalar suporte para engines…** no editor ou `askrgarden-cli engine-package unreal D:/Projects/MyGame`: eles vão para `Plugins/AskrGarden`.
3. No Output Log (Cmd), rode `py "<repo>/engine/unreal/askr_build_materials.py"`. Ele copia os dois arquivos `.ush` para `<Project>/Shaders/` e cria os materiais base em `/Game/AskrGarden/`. **Reinicie o editor uma vez**: a Unreal só mapeia a pasta `Shaders` do projeto na inicialização, e os materiais mostram erros de compilação até lá.
4. Importe o `oak.fbx` para `/Game/AskrGarden/Trees/oak/` com **Import Mesh LODs** ligado, **Vertex Color Import Option: Replace**, **Normal Import Method: Import Normals**, **Build Nanite** desligado, e **Convert Scene** e **Convert Scene Unit** ligados. Depois, nas Build Settings do editor de Static Mesh, ligue **Use Full Precision UVs**: os pivôs do vento são metros guardados em canais de UV e UVs de meia precisão os perdem.
5. Rode o script de novo para esta árvore:

   ```sh
   py "<repo>/engine/unreal/askr_build_materials.py" --sidecar "D:/out/oak/oak_export.json" --source fbx
   ```

   Ele importa as texturas, cria `MI_oak_bark`, `MI_oak_leaves` e `MI_oak_Impostor` com os valores do arquivo auxiliar, e define os slots de material da malha e os tamanhos de tela dos LODs.

## Vento {#wind}

Os materiais leem a Material Parameter Collection `MPC_AskrWind`, com os mesmos nomes e padrões das outras engines ([valores de vento](./shaders#wind-globals)). Defina `FadeEnd` como a distância em que o impostor assume. Para mudar o vento:

- no editor: `import askr_wind_controller as w; w.set_wind(direction_deg=20, strength=0.6)` no console Python;
- num jogo: um actor Blueprint que chama **Set Scalar Parameter Value** e **Set Vector Parameter Value** em `MPC_AskrWind` a cada tick (a receita está em `engine/unreal/README.md`).

## Pontos de atenção {#notes}

- **Eixos e unidades.** A árvore é gravada com Y para cima, em metros; a Unreal é Z para cima, em centímetros. O importador de FBX converte posições e normais, mas não os canais de UV que guardam os pivôs do vento, então cada instância de material leva `AxisX/Y/Z` e `UnitScale`. Os valores são um palpite até serem conferidos: se os galhos balançarem em torno do ponto errado, mude esses quatro parâmetros na instância.
- **Normais.** O AskrGarden grava mapas de normais na convenção OpenGL (+Y, verde para cima). A Unreal espera DirectX (−Y). Inverta o canal verde na importação (**Flip Green Channel**) ou no material.
- **Folhas** usam o shading model **Two Sided Foliage**, Masked, com transição de LOD por dithering.
- **Nanite.** O AskrGarden põe a oclusão de ambiente da copa no alfa da cor de vértice, e a folhagem Nanite sobrescreve o alfa do vértice. Mantenha o Nanite desligado para essas malhas.
- **Só escala uniforme**, e longe da origem do mundo o vento pode tremer (mundos grandes não são tratados).
- **Tamanhos de tela dos LODs.** O tamanho de tela da Unity é onde um LOD termina; o da Unreal é onde cada um começa. Os números que o script define são um ponto de partida.

## Lacunas conhecidas {#gaps}

Sem dados de Pivot Painter, sem perfil de folhagem Nanite, sem rotação das normais no vento, sem interação com personagens, e o impostor não tem translucidez e projeta a sombra de um cartão simples.

## Solução de problemas

| O que você vê | Por quê | Solução |
| --- | --- | --- |
| Os materiais mostram erros de compilação | A Unreal só mapeia a pasta `Shaders` ao abrir | Reinicie o editor uma vez |
| Os galhos balançam em volta do ponto errado | O eixo e a unidade dos pivôs são um palpite | Mude `AxisX/Y/Z` e `UnitScale` na instância do material, e ligue **Use Full Precision UVs** |
| O relevo parece do avesso | Os mapas de normais são OpenGL | Ligue **Flip Green Channel** |
| O sombreado da copa está errado | A folhagem Nanite sobrescreve o alpha do vértice | Desligue o Nanite nessa malha |

## Relacionados

- [Shaders de engine](shaders.md)
- [Formatos comparados](../export/index.md)
- [LODs e dados de vento](../building/lods-and-wind.md)
