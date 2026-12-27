# Godot

O AskrGarden tem um add-on para a Godot 4.3 ou mais nova: ele faz os materiais, ajusta as distâncias dos LODs e move a árvore com o vento.

## TL;DR

1. Exporte a árvore em **GLB** com o impostor ligado.
2. Instale o add-on em **Arquivo > Instalar suporte para engines…** e ative-o em **Project Settings > Plugins**.
3. Copie o GLB, o `<nome>_export.json` e as imagens do impostor para o projeto.
4. Ponha `res://addons/askrgarden/askr_import.gd` em **Import Script > Path** e clique em **Reimport**.
5. Adicione um node **AskrWind** à cena.

## Obter o add-on {#get}

[Instalação pelo GitHub e atualização por versão](https://github.com/SimStm/AskrGarden/blob/main/engine/INSTALL.md)

Nas versões com pacotes separados, baixe `AskrGarden-Godot-X.Y.Z.zip` da mesma versão do exportador. A integração usa a licença MIT.

::: tip Conferido na Godot 4.8
Executado em 2026-12-23 com o renderizador Forward+ no Windows: plugin, script de importação, shaders, troca de LOD, impostor, vento e ossos. Não conferidos: os renderizadores Mobile e Compatibility, MultiMesh e desempenho. Sob sol forte o impostor fica mais claro que a última malha. A lista está em `engine/godot/README.md`.
:::

## Qual formato {#format}

Use **GLB**. A Godot 4 importa glTF nativamente: cada LOD como malha filha, materiais PBR, folhas recortadas (`MASK`) e materiais de folha com dois lados. O glTF e a Godot são ambos +Y para cima, em metros e destros, então posições e pivôs de vento não precisam de conversão. FBX pelo importador da Godot não é recomendado.

## O add-on do AskrGarden {#addon}

`engine/godot/addons/askrgarden/` tem, para a Godot 4.3 ou mais nova:

| Arquivo | Faz |
| --- | --- |
| `askr_vegetation.gdshader` | folhas: alpha scissor, dois lados, translucidez de contraluz, vento |
| `askr_vegetation_a2c.gdshader` | o mesmo com alpha-to-coverage (precisa de MSAA) |
| `askr_bark.gdshader` | casca: opaca, o mesmo vento |
| `askr_impostor.gdshader` | o impostor octaédrico como último LOD |
| `askr_wind.gd` | o node `AskrWind`: define os valores globais de vento |
| `plugin.cfg`, `plugin.gd` | o plugin do editor: cria os Shader Globals do vento, mantém as imagens do impostor sem perdas |
| `askr_import.gd` | o script de importação: materiais, faixas de visibilidade dos LODs e o cartão do impostor, a partir do `<name>_export.json` |
| `askr_fix_scene.gd` | o mesmo como EditorScript, para uma cena que já foi importada |

## Instalar {#install}

1. Exporte a árvore como GLB com o impostor:

   ```sh
   askrgarden-cli export oak.askrgarden -f glb -o out/oak --impostor
   ```

   Deixe o `oak_export.json` e os arquivos `oak_Impostor_*.png` ao lado do `oak.glb`.
2. Instale o add-on no seu projeto Godot (a pasta com o `project.godot`): no editor, **Arquivo > Instalar suporte para engines…** e escolha Godot, ou `askrgarden-cli engine-package godot D:/Projects/MyGame`. Ele vai para `res://addons/askrgarden/`. Copiar `engine/godot/addons/askrgarden/` para lá à mão dá o mesmo resultado.
3. **Project Settings > Plugins**: ative o **AskrGarden**. Ele adiciona os Shader Globals do vento ([nomes e padrões](./shaders#wind-globals)) às configurações do projeto.
4. Copie o GLB, o arquivo auxiliar e os PNGs do impostor para o projeto. No dock Import, selecione `oak.glb`, defina **Import Script > Path** como `res://addons/askrgarden/askr_import.gd` e clique em **Reimport**. O painel Output diz `AskrGarden: processed N mesh nodes of oak.`
5. Adicione um node **AskrWind** ao nível. Defina o `fade_end` dele como a distância em que o impostor assume.

## O que o script de importação define {#import}

- Cada superfície recebe um `ShaderMaterial`: `bark`, `leaves` (corte e translucidez vindos do arquivo auxiliar) ou o material do impostor (atlas, imagem de faixas, grade, tamanho do quadro, centro, raio).
- Os nodes `_LOD<n>` recebem faixas de visibilidade calculadas a partir dos tamanhos de tela sugeridos no arquivo auxiliar (supondo campo de visão vertical de 75°). A Godot não tem transição suave de LOD por dithering: os níveis trocam com uma margem, então o vento some antes da troca.
- Os proxies de sombra viram malhas só de sombra.
- As imagens do impostor são reimportadas sem perdas e sem mipmaps: são dados, não imagens.

## Pontos de atenção {#notes}

- **Normais.** O AskrGarden grava mapas de normais OpenGL (+Y), que é a convenção da Godot: nada a inverter.
- **Escala uniforme.** O vento é calculado no espaço do mundo e trazido de volta para o objeto, então escale cada árvore de modo uniforme. Instanciar com MultiMesh funciona.
- **Cores de vértice** são dados de vento, nunca cor. Os materiais do add-on as leem como dados; um material padrão que usa a cor de vértice como albedo tingiria a árvore.
- **Volta do tempo.** O `TIME` da Godot volta a zero a cada 3600 s por padrão, então a fase do vento salta uma vez por hora. Aumente esse limite em Project Settings > Rendering > Limits > Time para sessões longas.
- **Grama e plantas pequenas.** Os [cartões de vegetação](../export/atlas-and-cards#cards) são uma alternativa leve a uma malha completa num `MultiMeshInstance3D`.

## Lacunas conhecidas {#gaps}

Sem transição suave por dithering, sem interação com personagens, sem alpha hashed, sem escrita de profundidade para o impostor, e o renderizador Compatibility não foi conferido.

## Solução de problemas

| O que você vê | Por quê | Solução |
| --- | --- | --- |
| A árvore está tingida | Um material comum usa os dados de vento como cor | Importe com o script do add-on |
| A árvore não se mexe | Não há um node **AskrWind**, ou o plugin está desligado | Adicione o node e ative **AskrGarden** nos plugins |
| O vento para quando o impostor aparece | O vento some aos poucos antes da troca | Ponha em `fade_end` a distância do impostor |
| O vento dá um salto uma vez por hora | O `TIME` recomeça a cada 3600 s | Aumente o limite em **Project Settings > Rendering > Limits > Time** |

## Relacionados

- [Shaders de engine](shaders.md)
- [Impostores](../building/impostors.md)
- [Formatos comparados](../export/index.md)
