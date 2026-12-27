# Impostores e florestas grandes na Unity

Esta página vai do arquivo da árvore até a floresta na cena: gerar um impostor que pode usar mipmaps, importar, ligar o streaming de mipmaps, conferir o resultado e desenhar muitas árvores pela GPU. Para saber o que é um impostor, veja [Impostores](../building/impostors).

Você precisa do AskrGarden 1.2.0 ou mais novo e do pacote Unity 1.1.0 ou mais novo. A floresta na GPU precisa do AskrGarden 1.4.0 e do pacote Unity 1.3.0.

## TL;DR

1. Atualize o AskrGarden e o pacote Unity juntos.
2. Em **Saída da árvore → Impostor** use 8 ou 16 **Vistas por lado** e 256 **Pixels por vista**, para o atlas poder usar mipmaps.
3. Exporte em **FBX** com **Incluir impostor**, copie a pasta para `Assets/` e use o prefab `_Tree`.
4. Ligue **Mipmap Streaming** no nível de qualidade da sua build.
5. Adicione **GameObject > AskrGarden > Askr Forest** para desenhar milhares de árvores.
6. Escolha o anti-aliasing da câmera: o MSAA é o mais nítido, o TAA e o FXAA são mais baratos.
7. Meça numa build. Numa placa de vídeo fraca, encurte primeiro a sombra das árvores.

::: info O que foi conferido
URP na Unity 6000.0, 6000.6 e 6000.7, com Direct3D 12 no Windows e Vulkan no Linux (Steam Deck). O caminho com mipmaps no HDRP, Metal e celulares não foram conferidos.
:::

## 1. Atualize os dois lados {#update}

A margem é gerada pelo programa e lida pelo pacote Unity. Por isso, atualize os dois.

1. Instale o AskrGarden novo.
2. **Arquivo > Instalar suporte para engines…**, escolha Unity e a pasta do projeto.
3. No Package Manager, confira a versão do **AskrGarden for Unity**.

Mantenha uma só cópia do pacote no projeto. Se você tinha copiado os shaders para `Assets/`, apague ou atualize essa cópia.

## 2. Configure o impostor {#configure}

Em **Saída da árvore → Impostor**, ligue **Exportar o impostor** e comece com:

| Campo | Comece com | Por quê |
| --- | --- | --- |
| **Vistas por lado** | 8 | 64 direções; 16 para as árvores que o jogador olha ([Impostores mais nítidos](../building/impostors#quality)). 6 e 12 funcionam, mas sem mipmaps |
| **Direções cobertas** | `hemi` | use `full` quando a câmera puder olhar de baixo |
| **Pixels por vista** | 256 | atlas de cor de 2048 × 2048; 512 usa quatro vezes a memória |
| **Tamanho do normal + profundidade** | 0.5 | 1 só se a vista de perto precisar de mais detalhe |
| **LOD fotografado** | 0 | a silhueta mais detalhada |

### Quando o atlas pode usar mipmaps {#eligible}

Cada vista ganha uma margem vazia, para que um nível menor de mip não misture vistas vizinhas. A margem é automática e precisa de tudo isto:

- 8 ou 16 vistas por lado;
- pixels por vista em potência de dois, 128 ou mais;
- tamanho do normal + profundidade de 0.5 ou 1;
- lado do atlas de no máximo 8192 pixels.

| Pixels por vista | Margem de cada lado | Último mip seguro |
| --- | --- | --- |
| 128 | 4 px | 2 |
| 256 | 8 px | 3 |
| 512 | 16 px | 4 |

Qualquer outra configuração continua exportando, sem margem e sem mipmaps, como antes.

## 3. Exporte e confira {#export}

Na janela de exportação escolha **FBX** com **Incluir impostor**, ou rode:

```sh
askrgarden-cli export mangrove.askrgarden -f fbx -o out/mangrove --impostor
```

Abra `mangrove_export.json` e procure o objeto `impostor`. Com os valores acima:

```json
"grid": 8, "frame_px": 256, "normal_px": 128, "padding_px": 8, "max_mip": 3
```

- `padding_px` não aparece: a exportação foi feita por um AskrGarden antigo.
- `padding_px` é 0: alguma das condições acima não foi cumprida.

Não edite os números à mão. Um atlas gerado sem a margem mostra pedaços de outras vistas quando os mipmaps estão ligados.

## 4. Importe na Unity {#import}

1. Copie a pasta inteira da exportação para `Assets/`: modelo, json e todas as texturas.
2. Espere a montagem automática, ou clique com o botão direito no modelo > **AskrGarden > Set Up Tree**.
3. Use o prefab `_Tree`. O último LOD dele é o impostor.

O pacote configura as texturas assim:

| Textura | Espaço de cor | Mipmaps | Filtro | Detalhe |
| --- | --- | --- | --- | --- |
| `_Impostor_BaseColor` | sRGB | sim, com streaming | Trilinear | mantém a cobertura do alpha no cutoff do material |
| `_Impostor_NormalDepth` | linear | sim, com streaming | Trilinear | sem cobertura de alpha: o alpha é profundidade |
| `_Impostor_Strips` | linear | não | Point | limites da geometria; nunca pode ser filtrada |

No material do impostor, **Safe Atlas Mip** deve ser igual ao `max_mip` da exportação. 0 é o comportamento antigo, sem mipmaps.

::: warning Depois de mudar o cutoff ou o tamanho
Rode **Set Up Tree** de novo depois de mudar o **Alpha Cutoff**. Um **Max Size** menor no importador, em todas as plataformas ou em uma só, também encolhe a margem.
:::

### Copas mais suaves de longe {#crown}

De longe, uma folha é menor que um pixel, e iluminar cada uma sozinha cria manchas duras, claras e escuras. **Soft Crown Shading**, no material do impostor, ilumina parte da copa como uma forma redonda só. Não faz nenhuma leitura de textura a mais.

- 0 ilumina cada folha sozinha, como nas versões antigas.
- 0.3 é o padrão.
- Acima de 0.5 o tronco e os galhos ficam claros demais.

Só o shader URP escrito à mão tem esse controle. Para manter a aparência antiga, use 0 nos seus materiais.

### Árvores que você já tem {#migrate}

Exportações antigas continuam funcionando como antes. Para ter os mipmaps, exporte a árvore de novo com o programa novo, troque a pasta inteira e rode **Set Up Tree**. Se um componente seu guarda referências aos materiais ou malhas antigos, atualize-as.

## 5. Ligue o streaming de mipmaps {#streaming}

1. **Edit > Project Settings > Quality**, escolha o nível de qualidade que a sua build usa.
2. Ligue **Mipmap Streaming** e defina o **Memory Budget**.
3. Compare o mesmo percurso de câmera com o streaming desligado e ligado, numa build.

A cadeia completa de mipmaps ocupa cerca de um terço a mais de memória que o nível base sozinho. O streaming só economiza quando os níveis pequenos bastam, então o ganho depende da cena. No nosso teste do MangroveMarina a diferença foi de só 3 a 4 MiB, de cerca de 880 MiB (1080p) e 1260 MiB (4K).

A Unity não sabe a distância das árvores desenhadas por chamadas indiretas. Se os atlas ficarem borrados perto da câmera, desligue **Mip Streaming** nos dois atlas, ou defina `requestedMipmapLevel` pelo seu código. Leia `loadedMipmapLevel` para ver o que está na memória.

## 6. Confira a aparência e as sombras {#validate}

1. Force o último LOD e olhe a árvore a 15, 25, 50, 100 e 200 m. Dê a volta nela. Procure franjas contra o céu claro e buracos contra um fundo escuro.
2. Volte aos LODs automáticos e ajuste a troca até não perceber. **LOD Bias** e o campo de visão também mudam a troca.
3. Use um sol baixo e um chão claro. Atravesse cada LOD e compare a copa com a sombra.
4. Se as sombras sempre param na mesma distância, veja **Shadow Distance** e as cascatas no asset do URP.

## 7. Desenhe uma floresta grande {#forest}

Um LOD Group por árvore basta para algumas centenas de árvores. Para milhares, deixe o **Askr Forest** desenhar: uma chamada desenha até 1023 árvores, e um nível se dissolve no outro em vez de trocar de repente.

1. **GameObject > AskrGarden > Askr Forest**. O componente encontra os Terrains com árvores pintadas.
2. Em **Groups**, adicione os objetos pais que guardam árvores feitas com os prefabs `_Tree`.
3. Ajuste as distâncias:

   | Campo | O que vai nele |
   | --- | --- |
   | **Lod Distances** | onde terminam o LOD0, o LOD1 e o LOD2, em metros; depois da última, o impostor desenha |
   | **Reference Size** | a altura da árvore para a qual essas distâncias valem; modelos menores trocam mais perto |
   | **Cross Fade Band** | a parte de cada distância em que dois níveis se dissolvem um no outro; 0.2 é um bom valor |
   | **Shadow Distance** | o mesmo valor do seu URP asset |

As árvores continuam sendo árvores comuns. Pinte, posicione, mova e apague como sempre, e clique numa delas na Scene view para selecionar. Desligue o componente e elas voltam a se desenhar sozinhas.

No URP com os shaders escritos à mão, a placa de vídeo escolhe o nível de cada árvore. Com os shaders em Shader Graph, ou no HDRP, o componente usa instancing comum e a imagem é a mesma; o Inspector diz qual dos dois está em uso e por quê.

Para ver os níveis, abra **Debug** no Inspector: o **Debug View** pinta cada árvore com a cor do seu nível, os gizmos desenham as distâncias na Scene view, e abaixo ficam a contagem por nível e um mapa.

![A mesma floresta e os seus níveis no modo de depuração: malhas em verde, amarelo e laranja, impostores em azul, claro onde dois níveis se dissolvem](/images/unity/forest-levels.png)

::: tip Folhas finas que cintilam
Com anti-aliasing temporal (TAA), ponha o **Base Blend Factor** da câmera em 0.95. Em 0.90, o padrão, a folhagem fina cintila.
:::

### Por código, sem objetos de árvore {#gpu-forest}

O `AskrGpuForest` (URP) guarda as posições na GPU. Um compute shader escolhe, para cada câmera, as árvores visíveis, a malha próxima ou o impostor, e quem projeta sombra. A CPU só envia os comandos.

1. Crie um GameObject vazio por espécie e região, e adicione **Askr Gpu Forest**.
2. Preencha:

   | Campo | O que vai nele |
   | --- | --- |
   | **Culling** | `AskrForest.compute`, da pasta `Shaders` do pacote |
   | **View** | a câmera principal |
   | **Reflection** | a câmera da reflexão planar, ou vazio |
   | **Near Mesh** / **Near Materials** | uma malha de LOD e os materiais dela, na ordem dos submeshes |
   | **Impostor Mesh** / **Impostor Material** | `_ImpostorCard` e o material do impostor |
   | **Details** | até duas malhas mais próximas (LOD0, depois LOD1), cada uma com seus materiais e distância |
   | **Mesh Distance** | onde a malha dá lugar ao impostor, em metros |
   | **Cross Fade Band** | a parte de cada distância em que dois níveis se dissolvem um no outro; 0 troca de uma vez |
   | **Draw Distance** | onde as árvores deixam de ser desenhadas |
   | **Shadow Distance** | até onde as árvores projetam sombra, mesmo fora da vista |
   | **Radius From Root** | cobre a árvore mais alta, com o vento |

3. Envie as posições uma vez. XYZ é a posição no mundo, W a escala, e **Turns** a rotação em volta do tronco, em graus. Sem turns, todas as árvores mostram o mesmo lado e a floresta parece repetida:

```csharp
using UnityEngine;
using AskrGarden;

public class PlantForest : MonoBehaviour
{
    public AskrGpuForest forest;

    void Start()
    {
        if (!AskrGpuForest.Supported) return; // mantenha aqui os seus renderers normais
        var trees = new Vector4[900];
        for (int i = 0; i < trees.Length; i++)
            trees[i] = new Vector4((i % 30 - 15) * 6f, 0f, i / 30 * 6f, 1f);
        var turns = new float[trees.Length];
        for (int i = 0; i < turns.Length; i++) turns[i] = Random.Range(0f, 360f);
        forest.trees = trees;
        forest.turns = turns;
        forest.Rebuild();
    }
}
```

4. Desligue os renderers antigos das mesmas árvores, senão elas são desenhadas duas vezes.
5. Chame `Rebuild()` depois de mudar posições, malhas, materiais ou câmeras. Nunca chame a cada quadro.

### Limites {#gpu-limits}

- Árvores em pé, paradas e com escala uniforme.
- Até três malhas e o impostor.
- As distâncias das malhas são multiplicadas pela escala de cada árvore: árvores pequenas trocam antes.
- Sem teste de oclusão: uma árvore atrás de um morro ainda é desenhada.
- Só os shaders URP escritos à mão. Materiais de Shader Graph não funcionam com ele.
- Um milhão de posições ocupa 20 MB, mais 12 MB por câmera, e 4 MB a mais por malha próxima extra. Isso é capacidade, não promessa de FPS.

## 8. Escolha o anti-aliasing {#anti-aliasing}

| Câmera | Contorno das folhas | Bom saber |
| --- | --- | --- |
| **MSAA** | suave: a folha cobre parte do pixel | nítido em movimento; o mais caro numa mata fechada; sem depth priming |
| **TAA** (ou STP) | suave: o pacote desenha o contorno em alguns quadros e o TAA os mistura | use **Base Blend Factor** em 0.95; movimento rápido pode ficar mais mole |
| **FXAA**, **SMAA** | duro, depois suavizado na imagem pronta | os mais baratos; folhas distantes cintilam mais; um impostor mais nítido ajuda |

- No material da vegetação, **Soft Leaf Edges** liga os dois primeiros; o **Set Up Tree** faz isso por você. O impostor sempre tem.
- **A URP desliga o TAA sem avisar** quando o MSAA está ligado no asset da URP, quando **Post Processing** está desligado na câmera ou no Universal Renderer, com resolução dinâmica ou com câmeras empilhadas. Deixe **Anti Aliasing (MSAA)** em **Disabled** no asset da URP.
- Sem MSAA, use **Depth Priming Mode** em **Forced** no Universal Renderer: folhas escondidas por outras folhas deixam de ser iluminadas. Ajuda o **Askr Forest** numa mata fechada; com um LOD Group por árvore pode custar mais do que economiza: meça.
- **Num portátil ou numa placa de vídeo fraca, encurte primeiro a sombra das árvores.** Com 40 mil árvores num Steam Deck, a sombra até 150 m tomava quase metade do quadro; **Shadow Distance** em 50 m devolveu a maior parte, e diminuir a resolução ajudou bem menos.

## 9. Meça o custo {#measure}

Meça numa build, com o mesmo percurso de câmera, resolução e qualidade. Mude uma coisa por vez e repita cada caso pelo menos três vezes. Se os resultados de dois casos se sobrepõem, a diferença é ruído.

Registre quadros por segundo, tempo de CPU, tempo de GPU e a memória do processo. Deixe a janela visível: uma janela oculta pode nem renderizar.

## Solução de problemas

| O que você vê | Por quê | Solução |
| --- | --- | --- |
| Pedaços de outra vista nas bordas | Um nível de mip mistura vistas vizinhas | Iguale **Safe Atlas Mip** ao `max_mip` e confira o **Max Size** do importador |
| A copa afina ou some de longe | Os mipmaps foram feitos para outro corte | Confira **Alpha Cutoff** e rode **Set Up Tree** de novo |
| Folhas grandes e grosseiras perto da câmera | A floresta desenha uma malha distante perto demais | Preencha **Details** com LOD0 e LOD1, ou aumente as distâncias |
| Folhas grandes ou copas ralas a média distância | A última malha parece mais vazia que o impostor, gerado do LOD0 | Diminua **Mesh Distance**: o impostor também custa menos |
| Copas mais ralas depois de trocar um renderizador com transição gradual | Uma transição de 20% começa a mostrar o nível seguinte antes | Use cerca de 90% das distâncias dele |
| Manchas duras, claras e escuras, de longe | Cada folha é iluminada sozinha, menor que um pixel | Use **Soft Crown Shading** em 0.3 |
| Todas as árvores parecem iguais | Todas têm o mesmo giro | Envie **Turns** |
| Impostor borrado perto da câmera | O streaming mantém um nível de mip pequeno | Veja `loadedMipmapLevel` e o orçamento do streaming |
| Cintilação de longe | `max_mip` é 0 | Confira as [condições para ter mipmaps](#eligible) |
| Sem sombras de longe | Uma distância de sombra está curta | Aumente **Shadow Distance** no asset da URP e na floresta |
| A floresta na GPU não aparece | Falta preencher um campo, ou a máquina ou o material não servem | Confira **Culling**, **View**, `Supported` e a layer na máscara da câmera, e use os shaders escritos à mão |
| Árvores mais escuras ou duplicadas | Os renderers antigos ainda estão ligados | Desligue-os |
| Uma árvore some na borda da tela | O raio dela está pequeno | Aumente **Radius From Root** |

## Relacionados

- [Pacote Unity](unity-package.md)
- [Impostores](../building/impostors.md)
- [LODs e dados de vento](../building/lods-and-wind.md)
- [Várias árvores e folhas como instâncias](../export/variants.md)
