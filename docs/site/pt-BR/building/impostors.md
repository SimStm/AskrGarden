# Impostores

Um **impostor** é um cartão pequeno que mostra imagens da árvore tiradas de muitas direções. Conforme a câmera se move, o cartão mostra as imagens tiradas mais perto da direção da câmera. De longe, alguns triângulos e uma textura substituem milhares de triângulos. O AskrGarden gera um impostor **octaédrico** como o último LOD da mesma exportação.

## TL;DR

1. Ligue **Exportar o impostor** no node **Saída da árvore**, ou **Incluir impostor** na janela de exportação.
2. Escolha a **Qualidade do impostor**: **Padrão** para a maioria das árvores, **Alta** para as que o jogador olha.
3. Veja o resultado em **Impostor**, o último botão da linha de LODs do preview.
4. Exporte. O impostor é o último LOD: um cartão e três texturas.
5. Use o shader da sua engine: um visualizador comum mostra só uma vista da árvore.

![A malha (esquerda) e o impostor dela (direita) no editor](/images/impostor.png)

## Como a geração funciona {#bake}

1. **Vistas.** A árvore é desenhada de direções em uma grade dobrada sobre uma meia esfera (**hemi**, o padrão: árvores raramente são vistas de baixo) ou uma esfera inteira. Uma grade de 8 × 8 dá 64 vistas.
2. **Atlas.** Cada vista é uma célula de duas texturas:
   - `<name>_Impostor_BaseColor.png`: cor (sRGB) e cobertura no alpha;
   - `<name>_Impostor_NormalDepth.png`: normal em espaço do objeto no RGB e profundidade no alpha (metade do tamanho da cor por padrão);
   - `<name>_Impostor_Strips.png`: dados para os shaders de engine, uma linha por vista e um texel por faixa: a borda esquerda e a direita da árvore naquela faixa (R, G) e o raio da silhueta dela (B). Deve ser lido com filtro de ponto, sem mip maps e sem compressão (os pacotes das engines ajustam isso).
3. **Cartão.** Um cartão do tamanho da árvore, cortado em **faixas** horizontais (8 faixas = 16 triângulos) que seguem o contorno, para que menos pixels transparentes sejam desenhados. O cartão sempre mantém todas as faixas, então um shader de engine pode recortá-las de novo para cada vista. A UV0 dele aponta para a primeira célula do atlas, com o v deslocado um pouco para dentro de cada faixa: só pela UV0 o shader sabe a qual borda de faixa um vértice pertence, já que a UV0 é o único atributo que todo formato e todo importador preservam.
4. **Metadados** no manifesto de exportação: grade, tamanho do quadro, a esfera em volta da árvore, o pivô, as bordas das faixas de cada vista e o tamanho de troca sugerido.

![Atlas de cor: 8 × 8 vistas do exemplo broadleaf_textured](/images/export/Impostor_BaseColor.png)

![Atlas de normal (RGB) da mesma geração](/images/export/Impostor_NormalDepth.png)

A placa de vídeo desenha as vistas: cerca de um segundo para uma grade 8 × 8, mais alguns segundos para abrir a placa na primeira vez. Sem uma placa compatível, o processador as desenha, em cerca de 10 a 25 s com 256 px por vista ([Placa de vídeo](#card)).

## Placa de vídeo {#card}

Os impostores são desenhados pela placa de vídeo por padrão; todo o resto roda no processador. Se a placa faltar ou parar, o processador desenha aquele impostor, uma janela explica o motivo, e a opção é desligada e salva. Ligue de novo em **Preferências → Geral → Desenhar impostores com a placa de vídeo**.

![A janela mostrada quando não há placa de vídeo compatível](/images/editor/gpu-notice.png)

- Alguns pixels de borda mudam de uma placa para outra. Para ter os mesmos arquivos em todo computador, defina `TREEGEN_GPU=0`.
- Pelo código-fonte, a placa precisa de `pip install -r requirements-gpu.txt`. Os instaladores já a trazem.

## Configurações {#settings}

Em **Saída da árvore → Impostor**:

| Campo | Chave | Padrão | O que faz |
| --- | --- | --- | --- |
| **Exportar o impostor** | `enabled` | desligado | adiciona o impostor como último LOD de toda exportação |
| **Vistas por lado** | `grid` | 8 | 6 (mobile), 8, 12 ou 16; mais vistas = troca mais suave quando a câmera se move, e folhas que quebram menos. 16 é a escolha mais nítida, 12 não tem cópias menores para longe |
| **Direções cobertas** | `layout` | `hemi` | `hemi` (metade de cima) ou `full` (esfera inteira) |
| **Pixels por vista** | `frame_px` | 256 | 128 a 1024; o atlas tem grade × este tamanho |
| **Tamanho do normal + profundidade** | `normal_scale` | 0.5 | 0.25, 0.5 ou 1: tamanho do atlas de normal/profundidade em relação ao de cor |
| **Faixas do cartão** | `strips` | 8 | 8, 4, 2 ou 1 faixa no cartão |
| **LOD fotografado** | `source_lod` | 0 | qual LOD é fotografado |
| **Atlas de máscara** | `extra_maps` | desligado | grava também um atlas de máscara (AO, rugosidade, translucência) |

Os rótulos acima são os do painel Propriedades; cada campo tem a própria explicação lá.

Passo a passo na Unity, com mipmaps, streaming e sombras: [Impostores e florestas grandes na Unity](../engines/unity-impostors).

## Impostores mais nítidos {#quality}

**Qualidade do impostor**, na janela de exportação, define as vistas e o tamanho delas naquela exportação e deixa o projeto como está. Na linha de comando: `--impostor-quality high`.

| Qualidade | Vistas × pixels | Atlas | Memória na placa de vídeo | Para |
| --- | --- | --- | --- | --- |
| **Leve** | 8 × 8 de 128 px | 1024 px | cerca de 2 MB | celular, árvores sempre distantes |
| **Padrão** | 8 × 8 de 256 px | 2048 px | cerca de 7 MB | a maioria das árvores |
| **Alta** | 16 × 16 de 256 px | 4096 px | cerca de 27 MB | as árvores da cena para as quais o jogador olha |
| **Máxima** | 16 × 16 de 512 px | 8192 px | cerca de 107 MB | poucas árvores de destaque, vistas em 4K |

- **Mais vistas valem mais que vistas maiores.** Entre duas vistas o shader mistura três fotos da árvore, e as folhas que não se alinham quebram. Com 16 vistas por lado as fotos são mais próximas entre si. Com a mesma memória, 16 × 256 fica mais perto da árvore que 8 × 512, nas folhas e no contorno.
- A memória é por tipo de árvore, não por árvore na cena.
- Folhas que parecem blocos de perto quase sempre são 128 px por vista: numa árvore de 20 m, um pixel da foto tem 16 cm. Exporte de novo: a nitidez nasce na geração e nenhum ajuste na engine a traz de volta.

## Quando o impostor é exportado {#when}

Só quando uma destas condições é verdadeira:

- **Exportar o impostor** está ligado no node Saída da árvore;
- **Incluir impostor** está ligado na caixa de exportação;
- `--impostor` ou `--impostor-quality` na linha de comando.

**Incluir impostor** desligado (ou `--no-textures`, ou uma exportação só de cartões) deixa o impostor de fora mesmo quando o node o tem ligado. A exportação avisa quando o impostor ficou de fora só porque o node o tem desligado.

## O que cada formato recebe {#formats}

| Formato | Atlas | Cartão |
| --- | --- | --- |
| GLB / glTF | sim | `<name>_LOD<n>_Impostor` |
| FBX | sim | modelo `<name>_LOD<n>`, para que a Unity o coloque no LOD Group como último nível |
| OBJ | sim | `<name>_LOD<n>_Impostor.obj` |
| USD | sim | `<name>_LOD<n>_Impostor.usda` |

O cartão em FBX foi conferido na Unity (ele é importado como o último LOD e é renderizado com o pacote Unity). O cartão em OBJ e USD **ainda não foi conferido** numa engine (roadmap `impostor-other-formats`, em validação). Com `--fbx-via blender` o FBX recebe os atlas, mas não o cartão.

::: warning Um visualizador simples mostra só uma vista
Um GLB aberto em qualquer visualizador mostra o cartão com a vista 0 em um material normal. A mistura das vistas precisa de um shader de engine: o [pacote Unity](../engines/unity-package) tem um, e as versões da Unreal e da Godot estão escritas, mas ainda não rodaram ([Shaders de engine](../engines/shaders)).
:::

## No preview {#preview}

Escolha **Impostor**, o último botão da linha de LODs de um preview. O editor gera o impostor (a barra de status diz *Gerando impostor…*) e o desenha com um shader que faz o que um shader de engine faria: mistura as 3 vistas mais próximas, soma um passo de paralaxe a partir da profundidade e ilumina o resultado com as normais gravadas.

| Opção | O que mostra |
| --- | --- |
| **Misturar 3 vistas** | desligado = só a vista mais próxima, o que mostra o salto entre vistas |
| **Paralaxe** | o deslocamento de cada vista a partir da profundidade |
| **Ver vistas** | tinge cada pixel pela vista que venceu |
| **Lado a lado** | a malha e o impostor um ao lado do outro |
| **Depurar** | os painéis de depuração abaixo |

### Cache da geração {#cache}

Uma geração é guardada em disco (`<biblioteca>/.cache/impostors/`, as 24 mais novas). Depois de editar a árvore, o impostor antigo continua na tela e **Gerar impostor de novo** acende; clique nele quando quiser uma nova geração. **Impostor em dia** significa que não há nada a gerar. O preview pode gerar e mostrar o impostor mesmo com **Exportar o impostor** desligado.

### Painéis de depuração {#debug}

**Depurar** adiciona cinco painéis pequenos que acompanham a câmera ao vivo, calculados com a mesma matemática do shader a partir dos atlas gerados (nada é gerado de novo). Ele também desenha o cartão da vista mais próxima como um aramado ciano na vista 3D.

![O preview do impostor com Depurar ligado: os painéis de depuração embaixo](/images/editor/impostor-debug.png)

| Painel | Mostra |
| --- | --- |
| dome | as vistas do impostor em 3D, a câmera (amarelo) e as três vistas em volta dela |
| atlas | as células do atlas em uso, com o peso de cada uma; o ponto amarelo é a câmera |
| frame | a vista mais próxima, o ângulo até ela e o deslocamento de paralaxe de cada ponto (setas) |
| overlap | as vistas misturadas uma sobre a outra: branco onde todas cobrem o ponto, cor onde só uma cobre |
| card | as faixas do cartão: quanto da vista ele ocupa e quanto disso é árvore |

## Limites {#limits}

- Um impostor não balança: o vento deve ser apagado aos poucos antes da troca para ele.
- A iluminação no preview é ajustada para parecer com o preview da malha, sem sombras, então parece um pouco mais chapada.

## Solução de problemas

| O que você vê | Por quê | Solução |
| --- | --- | --- |
| O impostor não saiu na exportação | O node está com ele desligado, ou a exportação está sem texturas | Ligue **Incluir impostor** e **Incluir texturas** |
| As folhas parecem blocos de perto | Com 128 px por vista, um pixel vale uns 16 cm numa árvore de 20 m | Exporte de novo com uma **Qualidade do impostor** maior |
| As folhas se quebram quando a câmera gira | São poucas vistas, e as imagens misturadas ficam distantes entre si | Use 16 vistas por lado: **Alta** ou **Máxima** |
| A árvore mostra sempre o mesmo lado | O programa não tem um shader de impostor | Instale o pacote da sua engine |
| Uma janela diz que não há placa de vídeo compatível | O processador desenhou o impostor no lugar dela | Nada se perdeu. Para tentar de novo: **Preferências → Geral → Desenhar impostores com a placa de vídeo** |

## Relacionados

- [Impostores e florestas grandes na Unity](../engines/unity-impostors.md)
- [A janela de exportação](../export/dialog.md)
- [LODs e vento](lods-and-wind.md)
- [Uma floresta distante com impostores](../tutorials/2-far-forest.md)
